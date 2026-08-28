# UpDown — Accountability Partner Agent (MVP)

An agent that diagnoses *why* you're stuck on a task (ambiguity, fear,
overwhelm, or low energy) and proposes one small, concrete next step —
matched to that specific blocker, and informed by what's worked for you
before.

This is the **MVP**: a single agent with memory, built and tested locally
before splitting into the full multi-agent pipeline (Intake / Coaching /
Memory / Validator / Check-back agents).

## What's in here

```
updown_agent/
  updown_agent/
    __init__.py
    agent.py          <- the agent itself (instructions + tools)
    memory_tool.py     <- local JSON "memory" the agent reads/writes
  data/
    outcomes.json       <- created automatically on first run
  requirements.txt
```

## 1. Set up

```bash
python -m venv venv
source venv/bin/activate      # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

Get a Gemini API key from [Google AI Studio](https://aistudio.google.com/apikey)
and set it:

```bash
export GOOGLE_API_KEY="your-key-here"
```

## 2. Run it

From the **parent** `updown_agent/` folder (the one containing this
README, not the inner package folder):

```bash
adk web
```

This opens a local browser chat UI. Select `updown_agent` from the
agent dropdown and start talking to it.

### Try these to test the diagnosis logic
- "I need to write a cover letter but I don't even know where to start"
  → should diagnose **ambiguity**, suggest a tiny concrete first step
- "I keep putting off my thesis draft because it needs to be really good"
  → should diagnose **fear/perfectionism**, suggest lowering the bar
- "I have so much on my plate I don't know what to even touch first"
  → should diagnose **overwhelm**, suggest time-boxing
- "I'm just exhausted and can't make myself do anything"
  → should diagnose **low energy**, suggest rest or an easier adjacent task

### Test memory
1. Have a conversation, get a suggestion, then say "yeah, that actually worked"
2. Start a **new** chat session, describe a similar blocker
3. It should call `get_strategy_history` and lean toward the strategy that
   worked last time — check the tool-call trace in the `adk web` UI to see
   this happen (click into the response to see tool calls/results)

## 3. Run the isolated tool tests (no LLM needed)

Before trusting the agent to call tools correctly, verify the tools work on
their own:

```bash
python -c "
from updown_agent.memory_tool import save_strategy_outcome, get_strategy_history
print(save_strategy_outcome('ambiguity', 'tiny first step', True))
print(get_strategy_history('ambiguity'))
"
```

## Known MVP limitations (by design — fix these next)

- **Memory is a local JSON file, not per-user.** Fine for solo testing;
  before a real demo with multiple users, swap `memory_tool.py`'s
  `_load`/`_save` for Firestore reads/writes keyed by user ID. The agent's
  tool signatures don't need to change — only the storage backend.
- **It's one agent, not five.** This validates the core interaction loop.
  Once it feels right, split it into the full pipeline:
  - `intake_agent` — just the diagnosis question
  - `coaching_agent` — just the strategy proposal (reads `intake_agent`'s
    output as input)
  - `validator_agent` — checks the proposed strategy against memory before
    it's shown, and overrides if it's known not to work
  - `checkback_agent` — runs later, asynchronously (Cloud Scheduler +
    Pub/Sub), to ask if the strategy worked
  Use ADK's `SequentialAgent` for the synchronous part of this pipeline
  (Intake → Coaching → Validator), and a separate scheduled Cloud Run job
  for the async Check-back agent.
- **No deployment yet.** Once the MVP feels right locally, deploy with:
  ```bash
  gcloud run deploy accountability-agent --source . --region us-central1
  ```

## Why this design (for your submission write-up)

The diagnosis-first approach is grounded in the 100+ user interviews run
for the Crackdown app: procrastination isn't one problem, it's several
different problems that look identical from the outside (an avoided task),
so generic reminders/nagging fail. This agent's core bet is that matching
the *type* of intervention to the *type* of blocker — and getting better at
that match over time via memory — is what makes it a genuine collaborative
partner instead of a scripted chatbot.
