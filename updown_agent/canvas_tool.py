"""
Canvas LMS integration for UpDown — MOCKED for the hackathon demo.

Real Canvas access requires an API token from your specific school's Canvas
instance (Canvas is self-hosted per institution, so there's no universal
"Canvas API key" the way there is for Google APIs). Getting that working
reliably for a demo judges can't test themselves is high-risk on a tight
timeline, so this module returns realistic mock data with the exact same
shape the real API would — swap `_MOCK_ASSIGNMENTS` for a real HTTP call
(see bottom of this file) once you have a token, with zero changes needed
to agent.py or the tool's signature.
"""

from datetime import datetime, timedelta, timezone

_now = datetime.now(timezone.utc)

_MOCK_ASSIGNMENTS = [
    {
        "course": "CS 225 — Data Structures",
        "title": "MP6: Trees and Traversals",
        "due_at": (_now + timedelta(days=2, hours=5)).isoformat(),
        "points_possible": 100,
    },
    {
        "course": "ECON 302 — Microeconomic Theory",
        "title": "Problem Set 4",
        "due_at": (_now + timedelta(days=4)).isoformat(),
        "points_possible": 40,
    },
    {
        "course": "WRIT 101 — Business Writing",
        "title": "Draft: Persuasive Memo",
        "due_at": (_now + timedelta(days=1, hours=9)).isoformat(),
        "points_possible": 20,
    },
]


def get_canvas_assignments() -> dict:
    """Fetches the user's upcoming Canvas assignments (MOCKED for this demo).

    Call this alongside get_calendar_events and get_tasks when building a
    plan, so schoolwork deadlines are factored in alongside calendar
    commitments and manual to-dos.

    Returns:
        A dict with a list of upcoming assignments, each with course name,
        title, due date, and points possible.
    """
    return {"assignments": _MOCK_ASSIGNMENTS, "count": len(_MOCK_ASSIGNMENTS), "source": "mocked"}


# --- To swap in the REAL Canvas API later, replace the function body above with:
#
# import os
# import requests
#
# def get_canvas_assignments() -> dict:
#     domain = os.environ["CANVAS_DOMAIN"]       # e.g. "canvas.illinois.edu"
#     token = os.environ["CANVAS_API_TOKEN"]      # generate under Canvas > Account > Settings
#     resp = requests.get(
#         f"https://{domain}/api/v1/users/self/upcoming_events",
#         headers={"Authorization": f"Bearer {token}"},
#     )
#     resp.raise_for_status()
#     items = resp.json()
#     assignments = [
#         {
#             "course": item.get("context_name"),
#             "title": item.get("title"),
#             "due_at": item.get("assignment", {}).get("due_at"),
#             "points_possible": item.get("assignment", {}).get("points_possible"),
#         }
#         for item in items if "assignment" in item
#     ]
#     return {"assignments": assignments, "count": len(assignments), "source": "canvas_live"}
