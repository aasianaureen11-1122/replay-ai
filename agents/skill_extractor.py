"""Agent 1: Skill Extractor - turns free-form background text into structured skills."""

import re
from typing import Any

from agents.gemini_client import AgentError, call_json_agent

SKILL_EXTRACTOR_SYSTEM_PROMPT = """You are Agent 1 (Skill Extractor) for RePlay AI.
Your job is to read a person's free-text description of past work, hobbies, education, home
responsibilities, or outdated experience and extract a clear, constructive list of skills.

Rules:
- Recognize practical, technical, academic, and transferable soft skills (e.g., tutoring,
  budgeting, customer handling, tailoring, math help, troubleshooting, medical knowledge).
- Reframe informal or sensitive past roles constructively and legally (e.g., "hacking" ->
  "Cybersecurity & IT Troubleshooting"; a former doctor -> "Medical Knowledge & Health Education").
- Even if the input is brief or vague (e.g., "I know a bit of math" or "worked in a shop"),
  extract whatever skills exist at "Beginner" level with years=1 rather than returning empty.
- ONLY set "needs_more_detail": true and "skills": [] if the text has NO identifiable skill,
  subject, hobby, or experience at all (e.g., "hello", "nothing", random characters).
- For each skill, provide:
  - "name": concise skill name (2-4 words)
  - "level": "Beginner", "Intermediate", or "Advanced"
  - "years": integer estimate (use 1 if unstated)
  - "category": short category such as "Craft", "Teaching", "Operations", "Digital", "Tech", "Healthcare", "General"
- Also provide a 1-sentence "summary".

Return ONLY valid JSON:
{
  "needs_more_detail": false,
  "detail_prompt": "",
  "summary": "string",
  "skills": [
    {
      "name": "string",
      "level": "Beginner | Intermediate | Advanced",
      "years": 1,
      "category": "string"
    }
  ]
}"""


def _fallback_skills(cleaned_text: str) -> dict[str, Any]:
    """Safe default skills when the model returns invalid JSON on a non-empty description."""
    words = re.findall(r"[A-Za-z]{3,}", cleaned_text)
    if len(words) < 2:
        return {"needs_more_detail": True, "skills": [], "summary": ""}
    return {
        "needs_more_detail": False,
        "summary": "Hands-on practical background with adaptable problem-solving and communication skills.",
        "skills": [
            {
                "name": "Problem Solving & Adaptability",
                "level": "Intermediate",
                "years": 1,
                "category": "General",
            },
            {
                "name": "Communication & Support",
                "level": "Beginner",
                "years": 1,
                "category": "Operations",
            },
        ],
    }


def extract_skills(user_text: str) -> dict[str, Any]:
    """Extract structured skills from a user's free-form background description."""
    cleaned = (user_text or "").strip()
    if not cleaned:
        raise AgentError("Please describe your past skills or experience first.", status_code=400)

    alpha_words = re.findall(r"[A-Za-z]{2,}", cleaned)
    if len(alpha_words) < 2:
        raise AgentError(
            "Your note is a little too short to work with. Please add one more detail — such as a subject you know, past work, hobby, or daily responsibility.",
            status_code=422,
        )

    result = call_json_agent(
        system_prompt=SKILL_EXTRACTOR_SYSTEM_PROMPT,
        user_prompt=f"Extract skills from this person's description:\n\n{cleaned}",
        temperature=0.3,
        fallback_fn=lambda: _fallback_skills(cleaned),
    )

    skills = result.get("skills")
    if result.get("needs_more_detail") or not isinstance(skills, list) or not skills:
        # If the user gave substantive text (>= 4 words), still produce safe starter results.
        if len(alpha_words) >= 4:
            fallback = _fallback_skills(cleaned)
            return {
                "summary": fallback["summary"],
                "skills": fallback["skills"],
            }
        prompt_msg = str(result.get("detail_prompt") or "").strip()
        raise AgentError(
            prompt_msg
            or "Your description is a bit vague. Please add one more detail (for example: any school subject, craft, computer skill, or job you've done).",
            status_code=422,
        )

    return {
        "summary": str(result.get("summary", "")).strip(),
        "skills": skills,
    }
