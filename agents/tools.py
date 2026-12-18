"""Local market-demand lookup tool exposed to Gemini via function calling."""

import json
from pathlib import Path
from typing import Any

DATA_PATH = Path(__file__).resolve().parent.parent / "data" / "market_demand.json"


def _load_market_data() -> list[dict[str, Any]]:
    with DATA_PATH.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def get_market_demand(role: str) -> dict[str, Any]:
    """Look up current job/income market demand for a role from the local JSON catalog.

    Args:
        role: Target role or opportunity title (e.g., "Online Tutor", "Virtual Assistant").

    Returns:
        Dictionary with demand_level, growth_trend, remote_friendly,
        pakistan_relevance, and typical_income for the closest matching role.
    """
    query = (role or "").strip().lower()
    roles = _load_market_data()

    if not query:
        return {
            "matched_role": None,
            "note": "Empty role query provided.",
            "available_roles": [item["role"] for item in roles],
        }

    query_tokens = set(query.replace("/", " ").replace("-", " ").split())
    best_item = None
    best_score = 0

    for item in roles:
        role_text = item["role"].lower()
        keywords = [kw.lower() for kw in item.get("keywords", [])]
        score = 0

        if query in role_text or role_text in query:
            score += 5
        for token in query_tokens:
            if len(token) < 3:
                continue
            if token in role_text:
                score += 2
            if any(token in kw or kw in token for kw in keywords):
                score += 2

        if score > best_score:
            best_score = score
            best_item = item

    if best_item and best_score > 0:
        return {
            "queried_role": role,
            "matched_role": best_item["role"],
            "category": best_item["category"],
            "demand_level": best_item["demand_level"],
            "growth_trend": best_item["growth_trend"],
            "remote_friendly": best_item["remote_friendly"],
            "pakistan_relevance": best_item["pakistan_relevance"],
            "typical_income": best_item["typical_income"],
        }

    return {
        "queried_role": role,
        "matched_role": None,
        "demand_level": "Moderate",
        "note": "Exact role not in local catalog; general remote/local digital demand applies.",
        "available_roles": [item["role"] for item in roles[:8]],
    }
