"""RePlay AI - Flask backend entry point."""

import json
import logging
import os
import queue
import threading
from dotenv import load_dotenv
from flask import Flask, Response, jsonify, render_template, request, stream_with_context

from agents import (
    AgentError,
    analyze_gaps,
    build_roadmap,
    extract_skills,
    match_opportunities,
    run_replay_pipeline,
    write_pitch,
)

# Load environment variables from .env (no-op if already set in host environment)
load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)

app = Flask(__name__)


@app.errorhandler(AgentError)
def handle_agent_error(err: AgentError):
    """Return consistent JSON error responses for agent/validation failures."""
    app.logger.warning("Request error (%s): %s", err.status_code, err.message)
    return jsonify({"error": err.message}), err.status_code


@app.errorhandler(500)
def handle_unexpected_error(err):
    """Ensure unexpected server errors return clean JSON without leaking internals."""
    app.logger.exception("Unexpected server error: %s", err)
    return jsonify({"error": "Something unexpected went wrong on the server. Please try again."}), 500


@app.get("/")
def index():
    """Serve the single-page RePlay AI web interface."""
    return render_template("index.html")


@app.get("/health")
def health():
    """Simple health-check endpoint."""
    return jsonify({"status": "ok", "app": "RePlay AI"})


@app.post("/extract")
def extract_route():
    """Step 2 endpoint: extract structured skills from free text."""
    payload = request.get_json(silent=True) or {}
    text = payload.get("text", "")
    result = extract_skills(text)
    return jsonify(result)


@app.post("/match")
def match_route():
    """Step 3 endpoint: match skills to 5 opportunities (with tool calling) and analyze gaps."""
    payload = request.get_json(silent=True) or {}
    skills_data = payload.get("skills_data") or {
        "summary": payload.get("summary", ""),
        "skills": payload.get("skills", []),
    }
    matched = match_opportunities(skills_data)
    opportunities = matched["opportunities"]

    # Analyze gaps for the caller's chosen opportunity, or default to top-ranked match.
    selected = payload.get("selected_opportunity") or opportunities[0]
    gap_analysis = analyze_gaps(skills_data, selected)

    return jsonify(
        {
            "opportunities": opportunities,
            "selected_opportunity": selected,
            "gap_analysis": gap_analysis,
            "tool_calls_used": matched["tool_calls_used"],
        }
    )


@app.post("/plan")
def plan_route():
    """Step 4 endpoint: create a 30-day roadmap and personal pitch for the chosen opportunity."""
    payload = request.get_json(silent=True) or {}
    skills_data = payload.get("skills_data") or {
        "summary": payload.get("summary", ""),
        "skills": payload.get("skills", []),
    }
    opportunity = payload.get("opportunity") or payload.get("selected_opportunity")
    gap_analysis = payload.get("gap_analysis") or {}

    roadmap = build_roadmap(skills_data, opportunity, gap_analysis)
    pitch = write_pitch(skills_data, opportunity, gap_analysis)

    return jsonify({"roadmap": roadmap, "pitch": pitch})


@app.post("/run")
def run_route():
    """Step 5 endpoint: run all 5 agents end-to-end and return one JSON response."""
    payload = request.get_json(silent=True) or {}
    text = payload.get("text", "")
    selected_index = payload.get("selected_index", 0)
    if not isinstance(selected_index, int):
        selected_index = 0
    result = run_replay_pipeline(text, selected_index=selected_index)
    return jsonify(result)


@app.post("/run-stream")
def run_stream_route():
    """Stream live agent progress, retry notices, and final JSON result as NDJSON."""
    payload = request.get_json(silent=True) or {}
    text = payload.get("text", "")
    selected_index = payload.get("selected_index", 0)
    if not isinstance(selected_index, int):
        selected_index = 0

    event_queue: queue.Queue[dict | None] = queue.Queue()

    def worker():
        try:
            result = run_replay_pipeline(
                text,
                selected_index=selected_index,
                on_event=event_queue.put,
            )
            event_queue.put({"type": "result", "data": result})
        except AgentError as err:
            app.logger.warning("Stream request error (%s): %s", err.status_code, err.message)
            event_queue.put(
                {"type": "error", "status_code": err.status_code, "error": err.message}
            )
        except Exception as err:
            app.logger.exception("Unexpected stream error: %s", err)
            event_queue.put(
                {
                    "type": "error",
                    "status_code": 500,
                    "error": "Something unexpected went wrong on the server. Please try again.",
                }
            )
        finally:
            event_queue.put(None)

    threading.Thread(target=worker, daemon=True).start()

    def generate():
        while True:
            item = event_queue.get()
            if item is None:
                break
            yield json.dumps(item) + "\n"

    return Response(
        stream_with_context(generate()),
        mimetype="application/x-ndjson",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=True)
