import os
import sys
import json

os.environ["DATABASE_URL"] = "sqlite:///./test_integration.db"
os.environ["GROQ_API_KEY"] = "fake_test_key_not_used"

if os.path.exists("test_integration.db"):
    os.remove("test_integration.db")

sys.path.insert(0, ".")

from langchain_core.messages import AIMessage, ToolMessage  # noqa: E402

FAILURES = []


def check(name, condition, detail=""):
    status = "PASS" if condition else "FAIL"
    print(f"[{status}] {name} {detail if not condition else ''}")
    if not condition:
        FAILURES.append(name)


# --- Fake router LLM: simulates Groq's tool-bound model deciding which tool to call ---
class FakeRouterLLM:
    """Mimics a tool-bound chat model: first sees a HumanMessage with no prior
    ToolMessage -> emits a tool call. Once a ToolMessage is present in the
    history -> emits a final plain-text reply with no further tool calls.
    This exercises the REAL StateGraph loop (agent -> tools -> track_tools -> agent -> END).
    """

    def __init__(self, tool_name, tool_args):
        self.tool_name = tool_name
        self.tool_args = tool_args

    def invoke(self, messages):
        has_tool_result = any(isinstance(m, ToolMessage) for m in messages)
        if has_tool_result:
            return AIMessage(content="Got it — I've updated the form.")
        return AIMessage(
            content="",
            tool_calls=[{"name": self.tool_name, "args": self.tool_args, "id": "call_1", "type": "tool_call"}],
        )


import app.agent.tools as tools_mod  # noqa: E402
import app.agent.graph as graph_mod  # noqa: E402


class FakeExtractionLLM:
    def __init__(self, response_json):
        self.response_json = response_json

    def invoke(self, prompt):
        class R:
            content = json.dumps(self.response_json)
        return R()


# Patch the tool-internal extraction LLM (used by log_interaction/edit_interaction)
tools_mod.get_llm = lambda large=False, temperature=0.2: FakeExtractionLLM({
    "hcp_name": "Dr. Smith",
    "sentiment": "Positive",
    "topics_discussed": "Discussed Product X efficacy",
    "materials_shared": ["Product X Efficacy Brochure"],
})

# Patch the graph's tool-bound router LLM to force a log_interaction call on turn 1
graph_mod._llm_with_tools = FakeRouterLLM(
    tool_name="log_interaction",
    tool_args={"free_text": "Today I met with Dr. Smith and discussed product X efficacy, positive sentiment, shared brochure."},
)

from fastapi.testclient import TestClient  # noqa: E402
from app.main import app  # noqa: E402

client = TestClient(app)

# --- Health check ---
r = client.get("/health")
check("GET /health returns 200", r.status_code == 200, f"got {r.status_code}")

# --- Create a new interaction ---
r = client.post("/interactions/new")
check("POST /interactions/new returns 200", r.status_code == 200, f"got {r.status_code} {r.text}")
interaction_id = r.json()["id"]
check("new interaction has an id", bool(interaction_id))

# --- Turn 1: log_interaction via /chat, through the REAL StateGraph ---
r = client.post("/chat", json={
    "message": "Today I met with Dr. Smith and discussed product X efficacy, positive sentiment, shared brochure.",
    "interaction_id": interaction_id,
})
check("POST /chat returns 200", r.status_code == 200, f"got {r.status_code} {r.text}")
body = r.json()
check("chat response has a reply", bool(body.get("reply")))
check("chat response used log_interaction tool", "log_interaction" in body.get("tool_calls", []), f"got {body.get('tool_calls')}")
check("chat response reflects hcp_name=Dr. Smith", body["interaction"]["hcp_name"] == "Dr. Smith", f"got {body['interaction']['hcp_name']!r}")
check("chat response reflects sentiment=Positive", body["interaction"]["sentiment"] == "Positive")
check(
    "chat response reflects materials_shared",
    body["interaction"]["materials_shared"] == ["Product X Efficacy Brochure"],
)

# --- Turn 2: edit_interaction via /chat (swap router to force edit_interaction) ---
tools_mod.get_llm = lambda large=False, temperature=0.2: FakeExtractionLLM({
    "hcp_name": "Dr. John",
    "sentiment": "Negative",
})
graph_mod._llm_with_tools = FakeRouterLLM(
    tool_name="edit_interaction",
    tool_args={"free_text": "sorry, the name was actually Dr. John, and the sentiment was negative"},
)

r = client.post("/chat", json={
    "message": "sorry, the name was actually Dr. John, and the sentiment was negative",
    "interaction_id": interaction_id,
})
check("2nd POST /chat returns 200", r.status_code == 200, f"got {r.status_code} {r.text}")
body2 = r.json()
check("2nd chat used edit_interaction tool", "edit_interaction" in body2.get("tool_calls", []), f"got {body2.get('tool_calls')}")
check("2nd chat changed hcp_name to Dr. John", body2["interaction"]["hcp_name"] == "Dr. John")
check("2nd chat changed sentiment to Negative", body2["interaction"]["sentiment"] == "Negative")
check(
    "2nd chat left materials_shared untouched (only mentioned fields change)",
    body2["interaction"]["materials_shared"] == ["Product X Efficacy Brochure"],
    f"got {body2['interaction']['materials_shared']}",
)

# --- Finalize ---
r = client.post(f"/interactions/{interaction_id}/finalize")
check("finalize returns 200 and sets status=logged", r.status_code == 200 and r.json()["status"] == "logged")

print("\n--- Integration test complete ---")
if FAILURES:
    print(f"\n{len(FAILURES)} FAILURE(S): {FAILURES}")
    sys.exit(1)
else:
    print("\nALL CHECKS PASSED")
