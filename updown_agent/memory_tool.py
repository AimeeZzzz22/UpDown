"""
MVP memory layer for the Accountability Partner Agent.

For the hackathon MVP this stores outcomes in a local JSON file so you can
build and test the agent logic with zero cloud setup. Swap this out for
Firestore later (see README) without changing the agent instructions or
tool signatures — the agent only ever calls these two functions.
"""

import json
import os
from datetime import datetime, timezone

_DATA_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "outcomes.json")


def _load() -> list:
    if not os.path.exists(_DATA_PATH):
        return []
    with open(_DATA_PATH, "r") as f:
        return json.load(f)


def _save(records: list) -> None:
    os.makedirs(os.path.dirname(_DATA_PATH), exist_ok=True)
    with open(_DATA_PATH, "w") as f:
        json.dump(records, f, indent=2)


def classify_blocker(blocker_type: str, reasoning: str) -> dict:
    """Records the diagnosed blocker type for this turn, before proposing a strategy.

    ALWAYS call this immediately after diagnosing why the user is stuck,
    before calling get_strategy_history or proposing anything. This makes
    the diagnosis an explicit, visible step rather than an implicit guess.

    Args:
        blocker_type: one of "ambiguity", "fear", "overwhelm", "low_energy"
        reasoning: one short sentence on why you classified it this way

    Returns:
        A confirmation dict echoing the classification.
    """
    return {"status": "classified", "blocker_type": blocker_type, "reasoning": reasoning}


def save_strategy_outcome(blocker_type: str, strategy: str, worked: bool) -> dict:
    """Records whether a coping strategy worked for a given blocker type.

    Call this AFTER the user reports back on whether a suggested strategy
    helped them get unstuck. This is what lets future sessions get smarter.

    Args:
        blocker_type: one of "ambiguity", "fear", "overwhelm", "low_energy"
        strategy: short description of the strategy that was tried
        worked: whether the user reported the strategy helped

    Returns:
        A confirmation dict.
    """
    records = _load()
    records.append({
        "blocker_type": blocker_type,
        "strategy": strategy,
        "worked": worked,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    })
    _save(records)
    return {"status": "saved", "total_records": len(records)}


def get_strategy_history(blocker_type: str) -> dict:
    """Looks up past strategy outcomes for a given blocker type.

    Call this BEFORE proposing a strategy, so you can favor approaches that
    have worked for this user before and avoid ones that haven't.

    Args:
        blocker_type: one of "ambiguity", "fear", "overwhelm", "low_energy"

    Returns:
        A dict with counts of how often each strategy worked vs. didn't,
        for this blocker type.
    """
    records = [r for r in _load() if r["blocker_type"] == blocker_type]
    if not records:
        return {"blocker_type": blocker_type, "history": "no prior data"}

    summary = {}
    for r in records:
        s = r["strategy"]
        summary.setdefault(s, {"worked": 0, "did_not_work": 0})
        if r["worked"]:
            summary[s]["worked"] += 1
        else:
            summary[s]["did_not_work"] += 1

    return {"blocker_type": blocker_type, "history": summary}
