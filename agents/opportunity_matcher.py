"""Agent 2: Opportunity Matcher - maps extracted skills to 5 modern opportunities using market demand tools."""

import json
from typing import Any

from agents.gemini_client import AgentError, call_json_agent
from agents.tools import get_market_demand as lookup_market_demand

OPPORTUNITY_MATCHER_SYSTEM_PROMPT = """You are Agent 2 (Opportunity Matcher) for RePlay AI.
Your job is to map a person's extracted skills to 5 realistic, ethical, modern opportunities spanning:
- Jobs
- Freelancing
- Small Business
- Online Income

Rules:
- ALWAYS include a mix of remote opportunities and Pakistan-relevant options (local or remote dollar-earning from Pakistan).
- Only suggest ethical, legal paths (e.g., if someone mentions hacking, map to Ethical Cybersecurity / Bug Bounty / IT Support; if someone cannot practice medicine clinically, map to Health Education, Medical Writing, or Online Science/Math Tutoring).
- TOOL EFFICIENCY: Before writing your JSON response, call `get_market_demand(role)` in ONE single parallel batch for your top 2 or 3 candidate roles (do not make one-by-one sequential calls).
- Return EXACTLY 5 opportunities, ranked from highest match_score (0-100) to lowest.
- Each opportunity must have:
  - "title": clear modern role/opportunity title
  - "type": one of "Job", "Freelancing", "Small Business", "Online Income"
  - "match_score": integer 0-100
  - "remote_or_local": e.g. "Remote (Global)" or "Pakistan-local / Hybrid" or "Online / Pakistan-friendly"
  - "demand_level": e.g. "High", "Medium-High", "Medium"
  - "estimated_income": realistic monthly or hourly estimate (include PKR and/or USD where relevant)
  - "why": 2 concise sentences explaining how their specific past skills transfer to this opportunity

Return ONLY valid JSON:
{
  "opportunities": [
    {
      "title": "string",
      "type": "Job | Freelancing | Small Business | Online Income",
      "match_score": 85,
      "remote_or_local": "string",
      "demand_level": "string",
      "estimated_income": "string",
      "why": "string"
    }
  ]
}"""


def _fallback_opportunities() -> dict[str, Any]:
    """Safe default opportunities from local market data if JSON parsing fails twice."""
    defaults = [
        ("Online Tutor / Academic Coach", "Online Income", 84),
        ("Virtual Assistant (Remote)", "Freelancing", 78),
        ("Customer Support Specialist (Remote)", "Job", 75),
        ("Freelance Content & Copywriter", "Freelancing", 72),
        ("Data Entry & Operations Coordinator", "Job", 68),
    ]
    items = []
    for title, opp_type, score in defaults:
        demand = lookup_market_demand(title)
        items.append(
            {
                "title": title,
                "type": opp_type,
                "match_score": score,
                "remote_or_local": "Remote / Pakistan-friendly" if demand.get("remote_friendly") else "Pakistan-local",
                "demand_level": demand.get("demand_level", "High"),
                "estimated_income": demand.get("typical_income", "PKR 50,000 - 150,000/month"),
                "why": "Your core problem-solving and communication skills transfer well into this flexible modern path.",
            }
        )
    return {"opportunities": items}


def match_opportunities(skills_data: dict[str, Any]) -> dict[str, Any]:
    """Map extracted skills to 5 modern opportunities, backed by batched get_market_demand calls."""
    skills = skills_data.get("skills") if isinstance(skills_data, dict) else None
    if not skills:
        raise AgentError("Skills list is required before matching opportunities.", status_code=400)

    tool_calls_used: list[str] = []

    def get_market_demand(role: str) -> dict[str, Any]:
        """Look up current job/income market demand for a role from the local JSON catalog.

        Args:
            role: Target role or opportunity title (e.g., "Online Tutor", "Virtual Assistant").
        """
        tool_calls_used.append(role)
        return lookup_market_demand(role)

    user_prompt = (
        "Here is the person's background summary and extracted skills:\n"
        f"{json.dumps(skills_data, indent=2)}\n\n"
        "Call `get_market_demand` in a single batch for 2-3 candidate roles and return 5 ranked modern opportunities."
    )

    result = call_json_agent(
        system_prompt=OPPORTUNITY_MATCHER_SYSTEM_PROMPT,
        user_prompt=user_prompt,
        tools=[get_market_demand],
        temperature=0.4,
        max_afc_calls=3,
        fallback_fn=_fallback_opportunities,
    )

    opportunities = result.get("opportunities")
    if not isinstance(opportunities, list) or not opportunities:
        opportunities = _fallback_opportunities()["opportunities"]

    return {
        "opportunities": opportunities[:5],
        "tool_calls_used": tool_calls_used,
    }
