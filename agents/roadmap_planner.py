"""Agent 4: Roadmap Planner - creates a 30-day weekly action plan with free resource types."""

import json
from typing import Any

from agents.gemini_client import AgentError, call_json_agent

ROADMAP_PLANNER_SYSTEM_PROMPT = """You are Agent 4 (Roadmap Planner) for RePlay AI.
Create a practical, motivating 30-day action plan to help the person bridge their skill gaps and
start earning or applying for their chosen modern opportunity.

Rules:
- Structure the plan into 4 weeks (Week 1, Week 2, Week 3, Week 4).
- Each week must include:
  - "week": integer (1 to 4)
  - "title": short weekly theme
  - "goal": 1 clear outcome for the week
  - "actions": 3-4 concrete, beginner-friendly steps they can do in 1-2 hours/day
  - "free_resources": 2-3 descriptions of FREE learning resource types (for example:
    "YouTube tutorials on setting up Google Meet and digital whiteboards",
    "DigiSkills.pk free online freelancing course",
    "Free Canva templates for creating a simple service flyer").
    NEVER invent or include URLs/links.
- Also include "day_30_milestone": what they will have ready by Day 30.

Return ONLY valid JSON with this exact structure:
{
  "opportunity_title": "string",
  "day_30_milestone": "string",
  "weeks": [
    {
      "week": 1,
      "title": "string",
      "goal": "string",
      "actions": ["string"],
      "free_resources": ["string"]
    }
  ]
}"""


def _fallback_roadmap(opportunity: dict[str, Any]) -> dict[str, Any]:
    """Safe default 30-day roadmap if JSON parsing fails twice."""
    title = opportunity.get("title", "Target Opportunity")
    return {
        "opportunity_title": title,
        "day_30_milestone": f"Have a ready portfolio/profile for {title} and submit your first 5 applications or pitches.",
        "weeks": [
            {
                "week": 1,
                "title": "Core Tool Refresh",
                "goal": f"Learn the essential digital tools used in {title}.",
                "actions": [
                    "List your strongest past work examples.",
                    "Set up free Google Workspace or Zoom tools.",
                    "Practice a 30-minute daily workflow.",
                ],
                "free_resources": [
                    "Beginner YouTube walkthroughs for remote productivity tools",
                    "DigiSkills.pk free introductory courses",
                ],
            },
            {
                "week": 2,
                "title": "Build One Starter Sample",
                "goal": "Create a real sample demonstrating your capability.",
                "actions": [
                    "Prepare 1-2 short work samples or mock lessons.",
                    "Ask a friend or family member for feedback.",
                ],
                "free_resources": [
                    "Free Canva portfolio templates",
                    "Open community tutorials on portfolio presentation",
                ],
            },
            {
                "week": 3,
                "title": "Profile & Positioning",
                "goal": "Publish a clear profile highlighting transferable skills.",
                "actions": [
                    "Create a clean profile on LinkedIn, Upwork, or local groups.",
                    "Add your resume summary and sample work.",
                ],
                "free_resources": [
                    "Free online freelance profile writing guides",
                    "YouTube videos on pricing starter services",
                ],
            },
            {
                "week": 4,
                "title": "Outreach & First Leads",
                "goal": "Reach out consistently and land your first opportunity.",
                "actions": [
                    "Send 5 tailored pitches or applications.",
                    "Refine your pitch based on replies.",
                ],
                "free_resources": [
                    "Free proposal checklist templates",
                    "Peer feedback communities for job seekers",
                ],
            },
        ],
    }


def build_roadmap(
    skills_data: dict[str, Any],
    opportunity: dict[str, Any],
    gap_analysis: dict[str, Any],
) -> dict[str, Any]:
    """Generate a 30-day weekly roadmap with free resource types (no URLs)."""
    if not skills_data or not opportunity or not gap_analysis:
        raise AgentError(
            "Skills, opportunity, and gap analysis are required to build a roadmap.",
            status_code=400,
        )

    user_prompt = (
        f"Skills:\n{json.dumps(skills_data, indent=2)}\n\n"
        f"Target Opportunity:\n{json.dumps(opportunity, indent=2)}\n\n"
        f"Gap Analysis:\n{json.dumps(gap_analysis, indent=2)}"
    )

    result = call_json_agent(
        system_prompt=ROADMAP_PLANNER_SYSTEM_PROMPT,
        user_prompt=user_prompt,
        temperature=0.4,
        fallback_fn=lambda: _fallback_roadmap(opportunity),
    )

    weeks = result.get("weeks")
    if not isinstance(weeks, list) or not weeks:
        weeks = _fallback_roadmap(opportunity)["weeks"]

    return {
        "opportunity_title": result.get("opportunity_title") or opportunity.get("title", ""),
        "day_30_milestone": str(result.get("day_30_milestone", "")).strip(),
        "weeks": weeks[:4],
    }
