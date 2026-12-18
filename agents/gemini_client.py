"""Shared Gemini client, JSON parsing, retries with jitter, model fallback, and event streaming."""

import contextvars
import json
import logging
import os
import random
import re
import time
from typing import Any, Callable

from dotenv import load_dotenv
from google import genai
from google.genai import errors as genai_errors
from google.genai import types

load_dotenv()

DEFAULT_MODEL = "gemini-3.5-flash-lite"
DEFAULT_FALLBACK_MODEL = "gemini-3.5-flash"
# Exponential backoff base delays (2s, 4s, 8s, 8s) for up to 4 retries on 503/429/timeouts.
RETRY_BASE_DELAYS = (2.0, 4.0, 8.0, 8.0)

logger = logging.getLogger("replay_ai")

# Optional per-request callback so streaming routes receive real-time retry/fallback notices.
_event_emitter: contextvars.ContextVar[Callable[[dict[str, Any]], None] | None] = (
    contextvars.ContextVar("replay_ai_event_emitter", default=None)
)


def set_event_emitter(
    emitter: Callable[[dict[str, Any]], None] | None,
) -> contextvars.Token:
    """Bind an event callback for the current execution context."""
    return _event_emitter.set(emitter)


def reset_event_emitter(token: contextvars.Token) -> None:
    """Restore the previous event callback."""
    _event_emitter.reset(token)


def emit_event(event: dict[str, Any]) -> None:
    """Send a progress or retry event to the active stream listener, if any."""
    emitter = _event_emitter.get()
    if emitter is not None:
        try:
            emitter(event)
        except Exception:
            pass


class AgentError(Exception):
    """Structured error raised when an agent call or validation fails."""

    def __init__(self, message: str, status_code: int = 500):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


class _InvalidJsonError(Exception):
    """Internal marker for empty or unparseable model JSON output."""


def get_client() -> genai.Client:
    """Create a Gemini client using GEMINI_API_KEY from the environment."""
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise AgentError(
            "GEMINI_API_KEY is missing. Please configure it in your .env file.",
            status_code=500,
        )
    return genai.Client(api_key=api_key)


def get_model_name() -> str:
    """Return the primary Gemini model name."""
    return os.environ.get("GEMINI_MODEL", DEFAULT_MODEL).strip() or DEFAULT_MODEL


def get_fallback_model_name() -> str:
    """Return the secondary fallback Gemini model name."""
    return (
        os.environ.get("GEMINI_FALLBACK_MODEL", DEFAULT_FALLBACK_MODEL).strip()
        or DEFAULT_FALLBACK_MODEL
    )


def parse_json_response(raw_text: str) -> dict[str, Any]:
    """Safely parse a JSON object from model output, stripping fences/extra prose if present."""
    text = (raw_text or "").strip()
    if not text:
        raise _InvalidJsonError("AI returned an empty response.")

    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text).strip()

    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        start = text.find("{")
        end = text.rfind("}")
        if start != -1 and end > start:
            try:
                data = json.loads(text[start : end + 1])
            except json.JSONDecodeError as inner_exc:
                raise _InvalidJsonError(f"Invalid JSON: {inner_exc.msg}") from inner_exc
        else:
            raise _InvalidJsonError(f"Invalid JSON: {exc.msg}") from exc

    if not isinstance(data, dict):
        raise _InvalidJsonError("Expected a JSON object from the model.")
    return data


def _is_retryable_error(exc: Exception) -> bool:
    """Return True for 503, 429, timeouts, and transient network/server errors."""
    if isinstance(exc, AgentError):
        return False
    if isinstance(exc, TimeoutError):
        return True
    if isinstance(exc, genai_errors.APIError):
        code = getattr(exc, "code", None)
        msg = str(exc).lower()
        return (
            code in (408, 429, 500, 503, 504)
            or "resource_exhausted" in msg
            or "unavailable" in msg
            or "timeout" in msg
            or "deadline" in msg
        )
    exc_name = type(exc).__name__.lower()
    exc_msg = str(exc).lower()
    return (
        "timeout" in exc_name
        or "timed out" in exc_msg
        or "connect" in exc_name
        or "remoteprotocol" in exc_name
        or "network" in exc_msg
    )


def _should_fallback_model(exc: Exception) -> bool:
    """Return True if switching to the secondary model may recover from the error."""
    if _is_retryable_error(exc):
        return True
    if isinstance(exc, genai_errors.APIError):
        return getattr(exc, "code", None) == 404
    return False


def _map_api_error(exc: Exception) -> AgentError:
    """Translate google-genai and network errors into user-friendly AgentError messages."""
    if isinstance(exc, AgentError):
        return exc
    if isinstance(exc, genai_errors.APIError):
        code = getattr(exc, "code", None) or 502
        msg = str(exc)
        if code == 429 or "RESOURCE_EXHAUSTED" in msg or "quota" in msg.lower() or "rate" in msg.lower():
            return AgentError(
                "AI service is busy (rate limit reached). Please wait 15-30 seconds and try again.",
                status_code=429,
            )
        if code in (401, 403):
            return AgentError(
                "API authentication failed. Please check that GEMINI_API_KEY is valid in .env.",
                status_code=502,
            )
        if code == 503 or "UNAVAILABLE" in msg:
            return AgentError(
                "The AI model is temporarily overloaded (503). Please try again in a few seconds.",
                status_code=503,
            )
        return AgentError(
            "The AI service ran into a temporary issue. Please try again in a moment.",
            status_code=502,
        )
    if isinstance(exc, TimeoutError) or "timeout" in type(exc).__name__.lower():
        return AgentError(
            "The AI service timed out while responding. Please try again.",
            status_code=504,
        )
    return AgentError(
        "Unable to reach the AI service right now. Please check your internet connection and try again.",
        status_code=502,
    )


def _invoke_model_once(
    client: genai.Client,
    model_name: str,
    user_prompt: str,
    config: types.GenerateContentConfig,
    use_chat: bool,
) -> dict[str, Any]:
    """Perform one Gemini request and parse its JSON response."""
    if use_chat:
        chat = client.chats.create(model=model_name, config=config)
        response = chat.send_message(user_prompt)
    else:
        response = client.models.generate_content(
            model=model_name,
            contents=user_prompt,
            config=config,
        )
    return parse_json_response(response.text or "")


def call_json_agent(
    system_prompt: str,
    user_prompt: str,
    tools: list[Any] | None = None,
    temperature: float = 0.4,
    max_afc_calls: int = 3,
    fallback_fn: Callable[[], dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Run a Gemini JSON call with 4x exponential backoff retries, model fallback, and JSON fallback."""
    client = get_client()
    primary_model = get_model_name()
    backup_model = get_fallback_model_name()

    afc_config = (
        types.AutomaticFunctionCallingConfig(maximum_remote_calls=max_afc_calls)
        if tools
        else types.AutomaticFunctionCallingConfig(disable=True)
    )
    config = types.GenerateContentConfig(
        system_instruction=system_prompt,
        response_mime_type="application/json",
        temperature=temperature,
        tools=tools,
        automatic_function_calling=afc_config,
    )

    models_to_try = [primary_model]
    if backup_model and backup_model != primary_model:
        models_to_try.append(backup_model)

    last_exc: Exception | None = None

    for model_idx, model_name in enumerate(models_to_try):
        # Primary model retries up to 4 times on 503/429/timeouts; fallback model gets up to 2 retries.
        max_retries = len(RETRY_BASE_DELAYS) if model_idx == 0 else 2
        api_retries = 0
        json_retries = 0

        if model_idx > 0:
            logger.warning("Switching to fallback model '%s' after primary failure.", model_name)
            emit_event(
                {
                    "type": "retry",
                    "message": f"Main model busy — trying backup model ({model_name})...",
                }
            )

        while True:
            try:
                return _invoke_model_once(
                    client=client,
                    model_name=model_name,
                    user_prompt=user_prompt,
                    config=config,
                    use_chat=bool(tools),
                )
            except _InvalidJsonError as json_err:
                logger.warning("Model '%s' returned invalid JSON (%s).", model_name, json_err)
                if json_retries < 1:
                    json_retries += 1
                    emit_event({"type": "retry", "message": "Formatting AI response — retrying..."})
                    continue
                if fallback_fn is not None:
                    logger.warning("Invalid JSON persisted after retry; returning safe defaults.")
                    return fallback_fn()
                raise AgentError(
                    "Could not parse structured AI response. Please try again.",
                    status_code=502,
                ) from json_err
            except Exception as exc:
                last_exc = exc
                logger.error("Gemini error on '%s' (%s): %s", model_name, type(exc).__name__, exc)

                if _is_retryable_error(exc) and api_retries < max_retries:
                    base_delay = RETRY_BASE_DELAYS[min(api_retries, len(RETRY_BASE_DELAYS) - 1)]
                    jitter = random.uniform(0.1, 0.75)
                    delay = round(base_delay + jitter, 2)
                    api_retries += 1
                    logger.warning(
                        "Retrying '%s' in %.2fs (retry %d/%d)...",
                        model_name,
                        delay,
                        api_retries,
                        max_retries,
                    )
                    emit_event(
                        {
                            "type": "retry",
                            "message": f"Model is busy — retrying in {delay:.1f}s (attempt {api_retries}/{max_retries})...",
                        }
                    )
                    time.sleep(delay)
                    continue

                if model_idx == 0 and len(models_to_try) > 1 and _should_fallback_model(exc):
                    break  # Move on to the backup model.

                raise _map_api_error(exc) from exc

    assert last_exc is not None
    raise _map_api_error(last_exc) from last_exc
