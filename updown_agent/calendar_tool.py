"""
Google Calendar + Tasks integration for UpDown.

Uses OAuth (not an API key) since this reads the user's private calendar
and task data. First run opens a browser for the user to grant access;
after that, a cached token is reused automatically.

SETUP (one-time, see README):
1. In Google Cloud Console (same project as your Gemini key), enable the
   "Google Calendar API" and "Google Tasks API".
2. Create an OAuth client ID of type "Desktop app" under
   APIs & Services > Credentials. Download it as credentials.json and put
   it in this project's root folder (same level as server.py).
3. First time you call a tool that needs calendar/tasks access, a browser
   window will open asking you to sign in and approve access. A token.json
   file will be saved afterward so you won't need to do this again.
"""

import os
from datetime import datetime, timedelta, timezone

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

SCOPES = [
    "https://www.googleapis.com/auth/calendar.readonly",
    "https://www.googleapis.com/auth/tasks.readonly",
]

_BASE_DIR = os.path.dirname(__file__)
_TOKEN_PATH = os.path.join(_BASE_DIR, "..", "token.json")
_CREDS_PATH = os.path.join(_BASE_DIR, "..", "credentials.json")


def _get_credentials() -> Credentials:
    """Loads cached OAuth credentials, refreshing or re-authenticating as needed."""
    creds = None
    if os.path.exists(_TOKEN_PATH):
        creds = Credentials.from_authorized_user_file(_TOKEN_PATH, SCOPES)

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            if not os.path.exists(_CREDS_PATH):
                raise RuntimeError(
                    "Missing credentials.json. Download an OAuth 'Desktop app' "
                    "client ID from Google Cloud Console and place it at "
                    f"{os.path.abspath(_CREDS_PATH)} — see README for steps."
                )
            flow = InstalledAppFlow.from_client_secrets_file(_CREDS_PATH, SCOPES)
            creds = flow.run_local_server(port=0)

        with open(_TOKEN_PATH, "w") as f:
            f.write(creds.to_json())

    return creds


def get_calendar_events(days_ahead: int = 3) -> dict:
    """Fetches the user's real Google Calendar events for the next N days.

    Call this when planning what the user should work on, so suggestions
    account for time they've already committed elsewhere.

    Args:
        days_ahead: how many days forward to look (default 3)

    Returns:
        A dict with a list of events, each with a title, start, and end time.
    """
    creds = _get_credentials()
    service = build("calendar", "v3", credentials=creds)

    now = datetime.now(timezone.utc)
    time_min = now.isoformat()
    time_max = (now + timedelta(days=days_ahead)).isoformat()

    result = service.events().list(
        calendarId="primary",
        timeMin=time_min,
        timeMax=time_max,
        singleEvents=True,
        orderBy="startTime",
    ).execute()

    events = []
    for item in result.get("items", []):
        start = item.get("start", {}).get("dateTime", item.get("start", {}).get("date"))
        end = item.get("end", {}).get("dateTime", item.get("end", {}).get("date"))
        events.append({
            "title": item.get("summary", "(no title)"),
            "start": start,
            "end": end,
        })

    return {"events": events, "count": len(events)}


def get_tasks() -> dict:
    """Fetches the user's real Google Tasks (open, not-yet-completed items).

    Call this alongside get_calendar_events when building a plan, to see
    what the user has already told a to-do system they need to do.

    Returns:
        A dict with a list of open tasks, each with a title and due date
        (due date may be null if the user didn't set one).
    """
    creds = _get_credentials()
    service = build("tasks", "v1", credentials=creds)

    tasklists = service.tasklists().list().execute().get("items", [])
    all_tasks = []
    for tl in tasklists:
        items = service.tasks().list(
            tasklist=tl["id"], showCompleted=False
        ).execute().get("items", [])
        for t in items:
            all_tasks.append({
                "title": t.get("title", "(untitled)"),
                "due": t.get("due"),
                "list": tl.get("title"),
            })

    return {"tasks": all_tasks, "count": len(all_tasks)}
