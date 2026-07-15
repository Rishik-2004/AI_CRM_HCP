"""
Mechanical verification of the LangGraph agent WITHOUT calling the real Groq
API (sandbox has no network access to api.groq.com and no real key).

We monkeypatch the two places an LLM is constructed:
  - app.agent.tools.get_llm      -> used inside log_interaction / edit_interaction
                                     / suggest_follow_ups for extraction & generation
  - app.agent.graph's bound router -> decides which tool to call each turn

Everything else (FastAPI routes, SQLAlchemy models, LangGraph StateGraph,
ToolNode, contextvar plumbing, JSON parsing, Redux-facing response shape)
runs for real against a throwaway SQLite DB.
"""
import os
import sys
import json

os.environ["DATABASE_URL"] = "sqlite:///./test_mechanical.db"
os.environ["GROQ_API_KEY"] = "fake_test_key_not_used"

if os.path.exists("test_mechanical.db"):
    os.remove("test_mechanical.db")

sys.path.insert(0, ".")

from langchain_core.messages import AIMessage, HumanMessage  # noqa: E402

import app.agent.tools as tools_mod  # noqa: E402
import app.agent.graph as graph_mod  # noqa: E402

FAILURES = []


def check(name, condition, detail=""):
    status = "PASS" if condition else "FAIL"
    print(f"[{status}] {name} {detail if not condition else ''}")
    if not condition:
        FAILURES.append(name)


# ---------------------------------------------------------------------------
# 1. Direct tool-level tests (fake the extraction LLM inside tools.py)
# ---------------------------------------------------------------------------
class FakeExtractionLLM:
    def __init__(self, response_json):
        self.response_json = response_json

    def invoke(self, prompt):
        class R:
            content = json.dumps(self.response_json)
        return R()


from app.database import SessionLocal, Base, engine  # noqa: E402
from app import models, crud  # noqa: E402

Base.metadata.create_all(bind=engine)
db = SessionLocal()

# seed a couple of HCPs/materials/samples like seed_data.py does
db.add(models.HCP(name="Dr. Ayesha Sharma", specialty="Endocrinology", hospital="Apollo Clinic", tier="KOL"))
db.add(models.Material(name="Product X Efficacy Brochure", category="brochure"))
db.add(models.Sample(name="Product X 10mg Sample Pack", product_line="Product X"))
db.commit()

interaction = crud.get_or_create_interaction(db, None)
token = tools_mod.request_ctx.set({"db": db, "interaction": interaction})

# --- Test: log_interaction (transcript's exact example) ---
tools_mod.get_llm = lambda large=False, temperature=0.2: FakeExtractionLLM({
    "hcp_name": "Dr. Smith",
    "interaction_type": "Meeting",
    "sentiment": "Positive",
    "topics_discussed": "Discussed Product X efficacy",
    "materials_shared": ["Product X Efficacy Brochure"],
})
result_raw = tools_mod.log_interaction.invoke({
    "free_text": "Today I met with Dr. Smith and discussed product X efficiency. The sentiment was positive, and I shared the brochures."
})
result = json.loads(result_raw)
db.refresh(interaction)
check("log_interaction sets hcp_name", interaction.hcp_name == "Dr. Smith", f"got {interaction.hcp_name!r}")
check("log_interaction sets sentiment", interaction.sentiment == "Positive", f"got {interaction.sentiment!r}")
check("log_interaction sets materials_shared", interaction.materials_shared == ["Product X Efficacy Brochure"])
check("log_interaction sets a date automatically", bool(interaction.date))
check("log_interaction status stays draft", interaction.status == "draft")

topics_before_edit = interaction.topics_discussed

# --- Test: edit_interaction (transcript's exact correction example) ---
tools_mod.get_llm = lambda large=False, temperature=0.2: FakeExtractionLLM({
    "hcp_name": "Dr. John",
    "sentiment": "Negative",
})
edit_raw = tools_mod.edit_interaction.invoke({
    "free_text": "sorry, the name was actually Dr. John, and the sentiment was negative"
})
edit_result = json.loads(edit_raw)
db.refresh(interaction)
check("edit_interaction changes hcp_name", interaction.hcp_name == "Dr. John", f"got {interaction.hcp_name!r}")
check("edit_interaction changes sentiment", interaction.sentiment == "Negative", f"got {interaction.sentiment!r}")
check(
    "edit_interaction leaves topics_discussed untouched",
    interaction.topics_discussed == topics_before_edit,
    f"before={topics_before_edit!r} after={interaction.topics_discussed!r}",
)
check(
    "edit_interaction leaves materials_shared untouched",
    interaction.materials_shared == ["Product X Efficacy Brochure"],
)

# --- Test: search_hcp (no LLM involved, pure DB lookup + autofill) ---
search_raw = tools_mod.search_hcp.invoke({"query": "Sharma"})
search_result = json.loads(search_raw)
db.refresh(interaction)
check("search_hcp finds seeded HCP", len(search_result["matches"]) == 1, f"got {search_result['matches']}")
check(
    "search_hcp auto-fills hcp_name on single match",
    interaction.hcp_name == "Dr. Ayesha Sharma",
    f"got {interaction.hcp_name!r}",
)

# --- Test: manage_material_or_sample ---
add_raw = tools_mod.manage_material_or_sample.invoke({
    "item_type": "sample", "query": "Product X", "action": "add"
})
add_result = json.loads(add_raw)
db.refresh(interaction)
check(
    "manage_material_or_sample adds catalog-matched sample",
    "Product X 10mg Sample Pack" in interaction.samples_distributed,
    f"got {interaction.samples_distributed}",
)

remove_raw = tools_mod.manage_material_or_sample.invoke({
    "item_type": "sample", "query": "Product X", "action": "remove"
})
db.refresh(interaction)
check(
    "manage_material_or_sample removes it again",
    "Product X 10mg Sample Pack" not in interaction.samples_distributed,
    f"got {interaction.samples_distributed}",
)

# --- Test: suggest_follow_ups ---
tools_mod.get_llm = lambda large=False, temperature=0.4: FakeExtractionLLM([
    "Schedule follow-up meeting in 2 weeks",
    "Send OncoBrief Phase III PDF",
])
suggest_raw = tools_mod.suggest_follow_ups.invoke({"context": None})
suggest_result = json.loads(suggest_raw)
db.refresh(interaction)
check(
    "suggest_follow_ups populates suggested_follow_ups",
    interaction.suggested_follow_ups == [
        "Schedule follow-up meeting in 2 weeks",
        "Send OncoBrief Phase III PDF",
    ],
    f"got {interaction.suggested_follow_ups}",
)

tools_mod.request_ctx.reset(token)
db.close()

print("\n--- Direct tool tests complete ---\n")
