"""
Memory layer for UpDown.

For the hackathon build this stores everything in local JSON files so you
can build and test the agent logic with zero cloud setup. Swap the _load/
_save helpers for Firestore later (see README) without changing tool
signatures — the agent only ever calls these functions, never touches
storage directly.

Two kinds of memory live here:
  1. Strategy outcomes (blocker type -> strategy -> did it work), same as
     the original MVP.
  2. Motivational-category performance — a layer on top that tracks WHY a
     strategy worked (tiny steps? social pressure? reward framing?) so the
     agent can rotate away from psychological approaches that stop working
     for this specific user, not just specific phrasings.
"""

import json
import os
from datetime import datetime, timezone

_DATA_DIR = os.path.join(os.path.dirname(__file__), "..", "data")
_DATA_PATH = os.path.join(_DATA_DIR, "outcomes.json")
_PREFS_PATH = os.path.join(_DATA_DIR, "reminder_prefs.json")

MOTIVATION_CATEGORIES = [
    "tiny_step",            # break it into a tiny, concrete first action
    "accountability_pressure",  # agent checks in / user reports back
    "reward_framing",       # do X, then treat yourself to Y
    "reframe_stakes",       # lower the bar / "worst draft on purpose"
    "social_commitment",    # tell someone else you're doing it
    "gamification",         # streaks, points, visible progress
    "general",               # fallback when none of the above clearly applies
]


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


def save_strategy_outcome(
    blocker_type: str,
    strategy: str,
    worked: bool,
    motivational_category: str = "general",
    feeling: str = "",
) -> dict:
    """Records whether a coping strategy worked for a given blocker type.

    Call this AFTER the user reports back on whether a suggested strategy
    helped them get unstuck. This is what lets future sessions get smarter
    — both about which specific strategies work, and about which
    PSYCHOLOGICAL APPROACH (motivational_category) works for this user.

    Args:
        blocker_type: one of "ambiguity", "fear", "overwhelm", "low_energy"
        strategy: short description of the strategy that was tried
        worked: whether the user reported the strategy helped
        motivational_category: one of tiny_step, accountability_pressure,
            reward_framing, reframe_stakes, social_commitment, gamification,
            or general. Tag this honestly based on what kind of psychological
            lever the strategy actually used.
        feeling: optional short capture of how the user said they felt
            afterward (their own words, lightly paraphrased is fine)

    Returns:
        A confirmation dict.
    """
    records = _load()
    records.append({
        "blocker_type": blocker_type,
        "strategy": strategy,
        "worked": worked,
        "motivational_category": motivational_category,
        "feeling": feeling,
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


def get_motivation_stats(blocker_type: str = "") -> dict:
    """Looks up which motivational categories have worked best for this user.

    ALWAYS call this before proposing a strategy for a returning user (i.e.
    once get_strategy_history shows prior data). Use it to decide which
    PSYCHOLOGICAL APPROACH to lean on. If a category shows 2+ failures in
    its last 3 uses, treat it as currently not working and prefer a
    different category instead — do not keep proposing an approach that has
    recently stopped landing for this user.

    Args:
        blocker_type: optionally restrict to one blocker type; leave empty
            to see overall category performance across all blockers

    Returns:
        A dict mapping each motivational category to its win rate and
        recent trend, sorted best-performing first. Categories never tried
        are included with null stats so you know what's still untested.
    """
    records = _load()
    if blocker_type:
        records = [r for r in records if r["blocker_type"] == blocker_type]

    by_category: dict[str, list[bool]] = {c: [] for c in MOTIVATION_CATEGORIES}
    for r in records:
        cat = r.get("motivational_category", "general")
        if cat not in by_category:
            by_category[cat] = []
        by_category[cat].append(bool(r["worked"]))

    stats = {}
    for cat, outcomes in by_category.items():
        if not outcomes:
            stats[cat] = {"tried": 0, "win_rate": None, "recent_failing": False}
            continue
        wins = sum(outcomes)
        recent = outcomes[-3:]
        recent_failing = len(recent) >= 2 and sum(recent) <= len(recent) - 2
        stats[cat] = {
            "tried": len(outcomes),
            "win_rate": round(wins / len(outcomes), 2),
            "recent_failing": recent_failing,
        }

    # sort: tried categories by win_rate desc, untried categories last
    sorted_stats = dict(
        sorted(
            stats.items(),
            key=lambda kv: (kv[1]["win_rate"] is None, -(kv[1]["win_rate"] or 0)),
        )
    )
    return {"blocker_type": blocker_type or "all", "categories": sorted_stats}


def _load_prefs() -> dict:
    if not os.path.exists(_PREFS_PATH):
        return {}
    with open(_PREFS_PATH, "r") as f:
        return json.load(f)


def set_reminder_preference(channel: str, timing: str, tone: str) -> dict:
    """Saves how and when the user wants to be reminded to work on things.

    Call this once the user has told you their reminder preferences,
    typically during initial planning setup.

    Args:
        channel: how they want to be reminded, e.g. "push_notification",
            "text_style_message", "email"
        timing: when, e.g. "morning_of", "hour_before", "night_before"
        tone: how direct/gentle the reminder should feel, e.g. "gentle",
            "direct", "playful"

    Returns:
        A confirmation dict echoing what was saved.
    """
    os.makedirs(_DATA_DIR, exist_ok=True)
    prefs = {"channel": channel, "timing": timing, "tone": tone}
    with open(_PREFS_PATH, "w") as f:
        json.dump(prefs, f, indent=2)
    return {"status": "saved", **prefs}


def get_reminder_preference() -> dict:
    """Looks up the user's saved reminder preferences, if any exist.

    Call this before scheduling or describing a reminder, so it matches
    what the user actually asked for instead of a generic default.

    Returns:
        The saved preference dict, or a dict noting none has been set yet.
    """
    prefs = _load_prefs()
    if not prefs:
        return {"status": "not_set"}
    return prefs
