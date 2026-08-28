"""
FastAPI backend for UpDown.

Wraps the real ADK agent (updown_agent.agent.root_agent) and exposes
a single /api/chat endpoint. Every response includes a structured `trail` —
built from the agent's ACTUAL tool calls during that turn, not a script —
so the frontend's Reasoning Trail panel reflects real agent behavior.

Run with:
    uvicorn server:app --reload --port 8000
"""

import asyncio
import uuid

from dotenv import load_dotenv

load_dotenv()  # reads GOOGLE_API_KEY (and anything else) from a local .env file

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from google.adk.runners import InMemoryRunner
from google.genai import types

from updown_agent.agent import root_agent

APP_NAME = "updown"

app = FastAPI(title="UpDown API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # demo only — restrict this before any real deployment
    allow_methods=["*"],
    allow_headers=["*"],
)

runner = InMemoryRunner(agent=root_agent, app_name=APP_NAME)


class ChatRequest(BaseModel):
    message: str
    user_id: str = "demo_user"
    session_id: str | None = None


class ChatResponse(BaseModel):
    session_id: str
    reply: str
    trail: list[dict]


async def _get_or_create_session(user_id: str, session_id: str | None) -> str:
    if session_id:
        existing = await runner.session_service.get_session(
            app_name=APP_NAME, user_id=user_id, session_id=session_id
        )
        if existing:
            return session_id
    session = await runner.session_service.create_session(
        app_name=APP_NAME, user_id=user_id, session_id=session_id
    )
    return session.id


def _process_event(event, trail: list[dict]) -> str:
    """Extracts trail steps from one ADK event. Returns reply text, if any."""
    for call in event.get_function_calls():
        args = dict(call.args) if call.args else {}
        if call.name == "classify_blocker":
            trail.append({
                "type": "diagnosis",
                "blocker_type": args.get("blocker_type"),
                "reasoning": args.get("reasoning"),
            })
        elif call.name == "get_strategy_history":
            trail.append({
                "type": "memory_check",
                "blocker_type": args.get("blocker_type"),
            })
        elif call.name == "save_strategy_outcome":
            trail.append({
                "type": "outcome_logged",
                "blocker_type": args.get("blocker_type"),
                "strategy": args.get("strategy"),
                "worked": args.get("worked"),
            })

    for response in event.get_function_responses():
        if response.name == "get_strategy_history":
            # attach the actual history data to the most recent memory_check step
            for step in reversed(trail):
                if step["type"] == "memory_check" and "history" not in step:
                    step["history"] = response.response.get("history")
                    break

    reply_chunk = ""
    if event.is_final_response() and event.content and event.content.parts:
        for part in event.content.parts:
            if part.text:
                reply_chunk += part.text
    return reply_chunk


@app.post("/api/chat", response_model=ChatResponse)
async def chat(req: ChatRequest) -> ChatResponse:
    session_id = await _get_or_create_session(req.user_id, req.session_id)

    msg = types.Content(role="user", parts=[types.Part(text=req.message)])

    max_attempts = 3
    last_exc: Exception | None = None

    for attempt in range(1, max_attempts + 1):
        trail: list[dict] = []
        reply_text = ""
        try:
            async for event in runner.run_async(
                user_id=req.user_id, session_id=session_id, new_message=msg
            ):
                reply_text += _process_event(event, trail)

            if reply_text:
                trail.append({"type": "reply", "text": reply_text})
            return ChatResponse(session_id=session_id, reply=reply_text, trail=trail)

        except Exception as exc:  # noqa: BLE001
            last_exc = exc
            # Only retry on transient overload/unavailability, not on real bugs
            transient = "503" in str(exc) or "UNAVAILABLE" in str(exc)
            if transient and attempt < max_attempts:
                await asyncio.sleep(1.5 * attempt)  # brief backoff: 1.5s, then 3s
                continue
            raise HTTPException(
                status_code=502,
                detail=f"Agent run failed after {attempt} attempt(s): {exc}",
            ) from exc

    # Unreachable, but keeps type checkers happy
    raise HTTPException(status_code=502, detail=f"Agent run failed: {last_exc}")


@app.get("/api/health")
async def health():
    return {"status": "ok"}
