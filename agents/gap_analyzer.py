"""Agent 3: Gap Analyzer - identifies transferable skills and missing skills for a chosen opportunity."""

import json
from typing import Any

from agents.gemini_client import AgentError, call_json_agent

GAP_ANALYZER_SYSTEM_PROMPT = """You are Agent 3 (Gap Analyzer) for RePlay AI.
Given a person's extracted skills and one chosen modern opportunity, compare what they already have
against what the opportunity requires.

Rules:
- Be encouraging, practical, and realistic (no jargon overload).
- List 3-5 "transferable_skills" showing how their existing skills already apply.
- List 3-5 "missing_skills" they need to learn or brush up on, with priority ("High", "Medium", "Low")
  and a short reason why it matters.
- Include a 1-2 sentence "readiness_summary".

Return ONLY valid JSON with this exact structure:
{
  "opportunity_title": "string",
  "readiness_summary": "string",
  "transferable_skills": [
    {
      "old_skill": "string",
      "how_it_applies": "string"
    }
  ],
  "missing_skills": [
    {
      "skill": "string",
      "priority": "High | Medium | Low",
      "why_needed": "string"
    }
  ]
}"""


def _fallback_gaps(skills_data: dict[str, Any], opportunity: dict[str, Any]) -> dict[str, Any]:
    """Safe default gap analysis if JSON parsing fails twice."""
    skills = skills_data.get("skills", [])
    first_skill = skills[0]["name"] if skills else "Prior Experience"
    opp_title = opportunity.get("title", "Target Opportunity")
    return {
        "opportunity_title": opp_title,
        "readiness_summary": f"You already have a solid starting foundation for {opp_title}. Learning a few modern digital workflows will help you launch quickly.",
        "transferable_skills": [
            {
                "old_skill": first_skill,
                "how_it_applies": f"Provides practical domain grounding and reliability for {opp_title}.",
            }
        ],
        "missing_skills": [
            {
                "skill": "Online Profile & Portfolio Setup",
                "priority": "High",
                "why_needed": "Helps clients or employers discover and trust your skills.",
            },
            {
                "skill": "Digital Collaboration Tools",
                "priority": "Medium",
                "why_needed": "Used daily for remote communication and delivery.",
            },
        ],
    }


def analyze_gaps(skills_data: dict[str, Any], opportunity: dict[str, Any]) -> dict[str, Any]:
    """Identify transferable and missing skills for a chosen opportunity."""
    if not skills_data or not opportunity:
        raise AgentError("Both skills and a target opportunity are required for gap analysis.", status_code=400)

    user_prompt = (
        "Person's extracted skills:\n"
        f"{json.dumps(skills_data, indent=2)}\n\n"
        "Chosen target opportunity:\n"
        f"{json.dumps(opportunity, indent=2)}"
    )

    result = call_json_agent(
        system_prompt=GAP_ANALYZER_SYSTEM_PROMPT,
        user_prompt=user_prompt,
        temperature=0.3,
        fallback_fn=lambda: _fallback_gaps(skills_data, opportunity),
    )

    return {
        "opportunity_title": result.get("opportunity_title") or opportunity.get("title", ""),
        "readiness_summary": str(result.get("readiness_summary", "")).strip(),
        "transferable_skills": result.get("transferable_skills", []),
        "missing_skills": result.get("missing_skills", []),
    }
