"""End-to-end RePlay AI pipeline with in-memory cache, pre-saved demo fallback, and progress events."""

from collections import OrderedDict
from copy import deepcopy
import json
from pathlib import Path
import threading
import time
from typing import Any, Callable

from agents.gap_analyzer import analyze_gaps
from agents.gemini_client import (
    AgentError,
    emit_event,
    reset_event_emitter,
    set_event_emitter,
)
from agents.opportunity_matcher import match_opportunities
from agents.pitch_writer import write_pitch
from agents.roadmap_planner import build_roadmap
from agents.skill_extractor import extract_skills

DEMO_RESULTS_PATH = Path(__file__).resolve().parent.parent / "data" / "demo_results.json"

# Small thread-safe in-memory LRU+TTL cache so identical inputs return instantly.
_CACHE_MAX_ENTRIES = 50
_CACHE_TTL_SECONDS = 3600
_cache_lock = threading.Lock()
_response_cache: OrderedDict[tuple[str, int], tuple[float, dict[str, Any]]] = OrderedDict()


def _normalize_text(text: str) -> str:
    """Normalize input spacing and case for cache and demo lookup."""
    return " ".join((text or "").strip().lower().split())


def clear_cache() -> None:
    """Clear the in-memory response cache (useful in tests)."""
    with _cache_lock:
        _response_cache.clear()


def _get_cached_result(norm_text: str, selected_index: int) -> dict[str, Any] | None:
    key = (norm_text, selected_index)
    now = time.time()
    with _cache_lock:
        entry = _response_cache.get(key)
        if not entry:
            return None
        ts, payload = entry
        if now - ts > _CACHE_TTL_SECONDS:
            _response_cache.pop(key, None)
            return None
        _response_cache.move_to_end(key)
        result = deepcopy(payload)
        result["cached"] = True
        return result


def _store_cached_result(norm_text: str, selected_index: int, payload: dict[str, Any]) -> None:
    key = (norm_text, selected_index)
    clean_copy = deepcopy(payload)
    clean_copy.pop("cached", None)
    clean_copy.pop("demo_fallback", None)
    with _cache_lock:
        _response_cache[key] = (time.time(), clean_copy)
        _response_cache.move_to_end(key)
        while len(_response_cache) > _CACHE_MAX_ENTRIES:
            _response_cache.popitem(last=False)


def _load_demo_fallback(norm_text: str) -> dict[str, Any] | None:
    """Return a pre-saved demo payload when the input matches one of the 3 demo examples."""
    if not DEMO_RESULTS_PATH.exists():
        return None
    try:
        with DEMO_RESULTS_PATH.open("r", encoding="utf-8") as fh:
            demos = json.load(fh)
    except Exception:
        return None

    matched = demos.get(norm_text)
    if not isinstance(matched, dict):
        return None
    payload = deepcopy(matched)
    payload["demo_fallback"] = True
    payload["cached"] = False
    return payload


def run_replay_pipeline(
    user_text: str,
    selected_index: int = 0,
    on_event: Callable[[dict[str, Any]], None] | None = None,
) -> dict[str, Any]:
    """Run Agents 1 -> 2 -> 3 -> 4 -> 5 with caching, live progress, and demo fallback."""
    cleaned = (user_text or "").strip()
    norm_text = _normalize_text(cleaned)

    token = set_event_emitter(on_event)
    try:
        # 1. Instant return from in-memory cache for repeated identical inputs.
        if norm_text:
            cached = _get_cached_result(norm_text, selected_index)
            if cached is not None:
                emit_event(
                    {
                        "type": "progress",
                        "step": 5,
                        "total": 5,
                        "message": "Found saved result in memory — loading instantly...",
                    }
                )
                return cached

        # 2. Run the 5-agent Gemini pipeline; fall back to pre-saved demo JSON if API fails on a demo.
        try:
            emit_event(
                {
                    "type": "progress",
                    "step": 1,
                    "total": 5,
                    "message": "Agent 1 of 5 running: Extracting your past skills...",
                }
            )
            skills_data = extract_skills(cleaned)

            emit_event(
                {
                    "type": "progress",
                    "step": 2,
                    "total": 5,
                    "message": "Agent 2 of 5 running: Checking market demand & matching 5 opportunities...",
                }
            )
            match_result = match_opportunities(skills_data)
            opportunities = match_result["opportunities"]

            idx = selected_index if 0 <= selected_index < len(opportunities) else 0
            selected_opportunity = opportunities[idx]

            emit_event(
                {
                    "type": "progress",
                    "step": 3,
                    "total": 5,
                    "message": "Agent 3 of 5 running: Analyzing transferable & missing skills...",
                }
            )
            gap_analysis = analyze_gaps(skills_data, selected_opportunity)

            emit_event(
                {
                    "type": "progress",
                    "step": 4,
                    "total": 5,
                    "message": "Agent 4 of 5 running: Building your 30-day action roadmap...",
                }
            )
            roadmap = build_roadmap(skills_data, selected_opportunity, gap_analysis)

            emit_event(
                {
                    "type": "progress",
                    "step": 5,
                    "total": 5,
                    "message": "Agent 5 of 5 running: Writing your resume summary & elevator pitch...",
                }
            )
            pitch = write_pitch(skills_data, selected_opportunity, gap_analysis)

            result = {
                "input": cleaned,
                "skills_data": skills_data,
                "opportunities": opportunities,
                "selected_opportunity": selected_opportunity,
                "gap_analysis": gap_analysis,
                "roadmap": roadmap,
                "pitch": pitch,
                "tool_calls_used": match_result["tool_calls_used"],
                "cached": False,
                "demo_fallback": False,
            }
            if norm_text:
                _store_cached_result(norm_text, selected_index, result)
            return result

        except AgentError as err:
            # Only fall back to pre-saved demos when the API itself failed (not 400/422 user input errors).
            if err.status_code >= 500 or err.status_code == 429:
                demo_payload = _load_demo_fallback(norm_text)
                if demo_payload is not None:
                    emit_event(
                        {
                            "type": "retry",
                            "message": "AI service is currently busy — loading pre-saved demo result...",
                        }
                    )
                    return demo_payload
            raise
    finally:
        reset_event_emitter(token)
