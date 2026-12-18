"""Agent 5: Pitch Writer - crafts a short resume summary and 3-line elevator pitch."""

import json
from typing import Any

from agents.gemini_client import AgentError, call_json_agent

PITCH_WRITER_SYSTEM_PROMPT = """You are Agent 5 (Pitch Writer) for RePlay AI.
Write confident, clear, jargon-free positioning copy that reframes the person's past experience
as a strength for their chosen modern opportunity.

Rules:
- "headline": a crisp 6-10 word profile tagline (usable for LinkedIn, Upwork, or WhatsApp Business).
- "resume_summary": a short 3-4 sentence resume summary highlighting years of practical
  reliability, transferable skills, and readiness for the target role.
- "elevator_pitch": an array of EXACTLY 3 short spoken lines:
  - Line 1: Who I am and my proven background
  - Line 2: How those skills solve problems in the new role
  - Line 3: What I am offering or looking for right now

Return ONLY valid JSON with this exact structure:
{
  "headline": "string",
  "resume_summary": "string",
  "elevator_pitch": [
    "Line 1",
    "Line 2",
    "Line 3"
  ]
}"""


def _fallback_pitch(opportunity: dict[str, Any]) -> dict[str, Any]:
    """Safe default pitch if JSON parsing fails twice."""
    title = opportunity.get("title", "Modern Specialist")
    return {
        "headline": f"Adaptable {title} with proven hands-on experience",
        "resume_summary": (
            f"Dependable professional bringing practical real-world experience and strong problem-solving "
            f"skills to {title}. Known for patience, attention to detail, and clear communication. "
            f"Ready to deliver reliable results for remote or local clients."
        ),
        "elevator_pitch": [
            "I bring practical, hands-on experience in solving real problems and supporting people directly.",
            f"I am now applying those transferable strengths to {title} with modern digital workflows.",
            "I am looking for my next opportunity to contribute reliably from day one.",
        ],
    }


def write_pitch(
    skills_data: dict[str, Any],
    opportunity: dict[str, Any],
    gap_analysis: dict[str, Any],
) -> dict[str, Any]:
    """Generate a resume summary and 3-line elevator pitch."""
    if not skills_data or not opportunity:
        raise AgentError(
            "Skills and target opportunity are required to write a pitch.",
            status_code=400,
        )

    user_prompt = (
        f"Skills:\n{json.dumps(skills_data, indent=2)}\n\n"
        f"Target Opportunity:\n{json.dumps(opportunity, indent=2)}\n\n"
        f"Transferable Strengths:\n{json.dumps(gap_analysis.get('transferable_skills', []), indent=2)}"
    )

    result = call_json_agent(
        system_prompt=PITCH_WRITER_SYSTEM_PROMPT,
        user_prompt=user_prompt,
        temperature=0.5,
        fallback_fn=lambda: _fallback_pitch(opportunity),
    )

    pitch_lines = result.get("elevator_pitch")
    if isinstance(pitch_lines, str):
        pitch_lines = [line.strip() for line in pitch_lines.splitlines() if line.strip()]
    if not isinstance(pitch_lines, list) or not pitch_lines:
        pitch_lines = _fallback_pitch(opportunity)["elevator_pitch"]

    return {
        "headline": str(result.get("headline", "")).strip(),
        "resume_summary": str(result.get("resume_summary", "")).strip(),
        "elevator_pitch": [str(line).strip() for line in pitch_lines[:3]],
    }
