# AI-First CRM · HCP Interaction Module

An AI-first "Log HCP Interaction" screen for pharma field reps. The left panel is a
structured interaction form; the right panel is a conversational AI assistant. Per
the assignment spec, **the form is never filled manually** — every field is written
by a [LangGraph](https://langchain-ai.github.io/langgraph/) agent backed by Groq LLMs,
driven entirely through the chat panel.

## Tech stack

| Layer            | Choice                                                             |
|-------------------|--------------------------------------------------------------------|
| Frontend          | React 18 + Redux Toolkit (Vite), Google Inter font                 |
| Backend           | Python, FastAPI                                                     |
| Agent framework   | LangGraph (custom `StateGraph`, not just the prebuilt ReAct agent)  |
| LLMs              | Groq — `gemma2-9b-it` (routing/tool-calling), `llama-3.3-70b-versatile` (heavier extraction & follow-up generation) |
| Database          | PostgreSQL via SQLAlchemy                                           |

## Architecture

```
┌────────────────────┐        POST /chat        ┌─────────────────────────────┐
│  React + Redux UI   │ ───────────────────────▶ │        FastAPI app          │
│  (form is read-only,│                          │  ┌───────────────────────┐ │
│   AI panel sends     │ ◀─────────────────────  │  │   LangGraph graph     │ │
│   free-text msgs)    │   { reply, interaction, │  │  agent ⇄ tools ⇄ agent │ │
└────────────────────┘     tool_calls }          │  └───────────┬───────────┘ │
                                                  │              │             │
                                                  │        Postgres (SQLAlchemy)│
                                                  └─────────────────────────────┘
```

Each chat message becomes one **turn** of the graph:

1. `agent` node — `gemma2-9b-it` (tool-bound) reads the conversation + system
   prompt and decides whether to call a tool, and which one.
2. `tools` node — a LangGraph `ToolNode` executes the chosen tool(s) against
   the current interaction row in Postgres.
3. `track_tools` node — records which tool names fired, so the frontend can
   show "⚙ log_interaction" style tags under the AI's reply.
4. Back to `agent` — the LLM sees the tool result and either calls another
   tool or produces a final natural-language reply. Loop ends when the LLM
   replies with no further tool calls.

The FastAPI layer then returns `{ reply, interaction, tool_calls }` to the
frontend, and a single Redux action (`setInteractionFromAI`) merges the new
interaction state into the store — this is the **only** way the left-hand
form ever changes.

## The LangGraph agent & its 5 tools

**Role of the agent:** the LangGraph agent is the sole mechanism through
which the HCP interaction form is populated, corrected, and enriched. It
sits between the rep's free-text chat input and the structured CRM record,
translating unstructured field notes into validated form state, keeping a
running interaction "draft" per session, and proactively suggesting the
rep's next best action. It never lets raw, unvalidated text hit the
database — everything is parsed by the LLM into the interaction schema
first.

1. **`log_interaction(free_text)`** *(required)* — Used the first time a rep
   describes a new interaction in plain English (e.g. *"Today I met with Dr.
   Smith and discussed product X efficacy, sentiment was positive, shared
   the brochure"*). Calls `llama-3.3-70b-versatile` with a strict JSON
   extraction prompt to pull out `hcp_name`, `date`, `time`, `attendees`,
   `topics_discussed`, `materials_shared`, `samples_distributed`,
   `sentiment`, `outcomes`, and `follow_up_actions`, then writes all
   extracted fields onto the draft interaction row.

2. **`edit_interaction(free_text)`** *(required)* — Used when the rep
   corrects something already logged (e.g. *"Sorry, the name was actually
   Dr. John, and the sentiment was negative"*). The tool feeds the LLM both
   the **current** form state and the correction, and asks it to return only
   the changed keys, which are then patched onto the row — every other field
   is left untouched.

3. **`search_hcp(query)`** — Looks the named HCP up against a master HCP
   table (name, specialty, hospital, tier). If there's a single confident
   match, it auto-fills `hcp_name`; otherwise it returns candidates so the
   agent can ask a clarifying question.

4. **`manage_material_or_sample(item_type, query, action)`** — Adds (or
   removes) an entry in "Materials Shared" or "Samples Distributed" by
   matching the rep's free text against a materials/samples catalog table,
   mirroring the "Search/Add" buttons in the mock-up.

5. **`suggest_follow_ups(context)`** — Looks at the topics, sentiment, and
   outcomes already on the draft and asks `gemma2-9b-it` to propose 2–4
   concrete next steps (e.g. *"Schedule follow-up meeting in 2 weeks"*,
   *"Send OncoBrief Phase III PDF"*, *"Add Dr. Sharma to advisory board
   invite list"*), populating the "AI Suggested Follow-ups" section shown in
   the mock-up.

## Project structure

```
backend/
  app/
    main.py            # FastAPI routes (/chat, /interactions/*, /hcps/search)
    models.py           # SQLAlchemy models: Interaction, HCP, Material, Sample, ChatMessage
    schemas.py           # Pydantic request/response models
    crud.py              # DB helper functions
    seed_data.py         # Mock HCPs / materials / samples for demoing the tools
    agent/
      state.py            # LangGraph AgentState (messages, interaction_id, tool_calls_made)
      llm.py              # ChatGroq client wrapper (gemma2-9b-it / llama-3.3-70b-versatile)
      tools.py            # The 5 tools described above
      graph.py            # StateGraph wiring: agent ⇄ tools ⇄ track_tools
  requirements.txt
  Dockerfile
frontend/
  src/
    components/
      InteractionForm.jsx   # Read-only left panel, highlights fields the AI just changed
      AIAssistantPanel.jsx  # Right panel chat UI
    store/
      interactionSlice.js   # Redux slice for form state (only mutated via AI responses)
      chatSlice.js           # Redux slice for chat messages + async thunk calling /chat
    api/client.js            # fetch() wrapper for the FastAPI backend
docker-compose.yml            # Postgres + backend + frontend, one command to run everything
```

## Running it

### Option A — Docker Compose (recommended)

```bash
cp backend/.env.example backend/.env   # then add your real GROQ_API_KEY
docker compose up --build
```

- Frontend: http://localhost:5173
- Backend docs: http://localhost:8000/docs

### Option B — Run locally

**Backend**
```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # add your GROQ_API_KEY; point DATABASE_URL at your Postgres
python -m app.seed_data   # creates tables + inserts mock HCPs/materials/samples
uvicorn app.main:app --reload
```

**Frontend**
```bash
cd frontend
npm install
cp .env.example .env   # VITE_API_BASE=http://localhost:8000
npm run dev
```

Get a free Groq API key at https://console.groq.com/keys.

## Demoing the 5 tools

Try these in the AI Assistant chat box, in order:

1. `Today I met with Dr. Smith and discussed product X efficacy, sentiment was positive, and I shared the brochure.` → **log_interaction**
2. `Sorry, the name was actually Dr. John, and the sentiment was negative.` → **edit_interaction**
3. `Who is Dr. Sharma? She's an endocrinologist.` → **search_hcp**
4. `Also add a sample of Product X that I handed out.` → **manage_material_or_sample**
5. `What should I do next with this HCP?` → **suggest_follow_ups**

Each AI reply shows small "⚙ tool_name" tags under it so you can see exactly
which LangGraph tool(s) fired for that turn.

## Notes / assumptions

- The task doc's screenshot form is reproduced field-for-field (HCP Name,
  Interaction Type, Date/Time, Attendees, Topics Discussed, Materials
  Shared/Samples Distributed with search-style catalog matching, sentiment
  radio buttons, Outcomes, Follow-up Actions, and an AI Suggested
  Follow-ups list).
- HCP/material/sample data is mocked via `seed_data.py` since no real CRM
  data source was provided.
- **Model routing**: `llama-3.3-70b-versatile` drives *tool routing* (the
  `agent` node's `bind_tools()` call, in `app/agent/graph.py`) because it's
  Groq's most reliable model for native function/tool-calling, and the task
  explicitly permits using it "for context." `gemma2-9b-it` — the mandated
  primary model — does the actual field-extraction and text-generation work
  inside the tools themselves: `log_interaction`, `edit_interaction`, and
  `suggest_follow_ups` (see `get_llm(large=...)` calls in `app/agent/tools.py`).
  If you confirm `gemma2-9b-it` handles tool-calling reliably on your Groq
  key, you can flip `large=True` → `large=False` in `_get_routing_llm()`
  (`app/agent/graph.py`) to route with it instead.

## Testing

This was built and tested in a sandboxed environment with **no network
access to Groq's API and no real API key**, so the actual Groq round-trip
has not been exercised. What *was* verified, against the real FastAPI app,
real SQLAlchemy models, and the real compiled LangGraph `StateGraph` (only
the LLM calls themselves are stubbed out):

- `backend/test_mechanical.py` — calls each of the 5 tools directly,
  including the transcript's exact two examples (Dr. Smith / positive /
  brochure, then the Dr. John / negative correction), and asserts the
  right DB fields change and the right ones don't.
- `backend/test_integration.py` — drives the whole thing through a real
  `POST /chat` request with FastAPI's `TestClient`, exercising the actual
  `agent → tools → track_tools → agent → END` graph loop, `ToolNode`,
  the `contextvar`-based DB session handoff, and the JSON shape returned
  to the frontend.

Run either with:
```bash
cd backend
pip install -r requirements.txt
python test_mechanical.py
python test_integration.py
```
Both currently pass all checks. **Before recording your demo video**,
run a real turn against your Groq key first (e.g. via `/docs` Swagger UI)
to confirm `llama-3.3-70b-versatile`'s tool-calling behaves as expected in
practice — the simulated LLM in these tests proves the surrounding system
is wired correctly, not that Groq's real output will always parse perfectly
(the JSON-parsing fallbacks in `tools.py` degrade gracefully if it doesn't).
