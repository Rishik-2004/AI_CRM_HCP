"""
The 5 LangGraph tools that the agent can call. Because LangChain tool
functions are invoked by the graph with only the arguments the LLM decided
on, we pass the current request's DB session / interaction id in via a
contextvar (`request_ctx`) that graph.py sets before invoking the graph for
that turn. This keeps tool signatures clean (LLM only ever sees the
business-relevant arguments) while still letting each tool read/write the
interaction row.

Tools:
1. log_interaction        (required)  - parses free text -> creates/fills the interaction
2. edit_interaction        (required)  - parses free text -> patches only the changed fields
3. search_hcp               (custom)   - looks up an HCP in master data, auto-fills context
4. manage_material_or_sample(custom)   - adds a material/sample to the interaction
5. suggest_follow_ups       (custom)   - LLM-generated next-step recommendations
"""
import contextvars
import json
from typing import Literal, Optional

from langchain_core.tools import tool
from sqlalchemy.orm import Session

from app import crud, models
from app.agent.llm import get_llm

request_ctx: contextvars.ContextVar[dict] = contextvars.ContextVar("request_ctx")


from app.database import SessionLocal


def _get_ctx():
    """Gets a fresh, thread-safe database session and queries the interaction.
    Caller MUST close the returned DB session (e.g. in a try/finally block).
    """
    ctx = request_ctx.get()
    interaction_id = ctx["interaction"].id
    db = SessionLocal()
    interaction = db.query(models.Interaction).filter(models.Interaction.id == interaction_id).first()
    return db, interaction


def _interaction_to_dict(interaction: models.Interaction) -> dict:
    return {
        "id": interaction.id,
        "hcp_name": interaction.hcp_name,
        "interaction_type": interaction.interaction_type,
        "date": interaction.date,
        "time": interaction.time,
        "attendees": interaction.attendees or [],
        "topics_discussed": interaction.topics_discussed,
        "materials_shared": interaction.materials_shared or [],
        "samples_distributed": interaction.samples_distributed or [],
        "sentiment": interaction.sentiment,
        "outcomes": interaction.outcomes,
        "follow_up_actions": interaction.follow_up_actions or [],
        "suggested_follow_ups": interaction.suggested_follow_ups or [],
        "status": interaction.status,
    }


EXTRACTION_SCHEMA_HINT = """
Return ONLY a JSON object (no markdown, no commentary) with any of these keys
that are actually mentioned or implied in the text. Omit keys you cannot infer.
{
  "hcp_name": "string, e.g. Dr. Smith",
  "interaction_type": "one of Meeting|Call|Email|Conference",
  "date": "YYYY-MM-DD if mentioned, else omit (assume today if the user says 'today')",
  "time": "HH:MM 24h if mentioned",
  "attendees": ["list of attendee names"],
  "topics_discussed": "short summary of what was discussed",
  "materials_shared": ["list of materials/brochures mentioned as shared"],
  "samples_distributed": ["list of drug/product samples mentioned as distributed"],
  "sentiment": "one of Positive|Neutral|Negative, inferred from tone",
  "outcomes": "short summary of agreed outcomes, if any",
  "follow_up_actions": ["list of next steps/tasks mentioned"]
}
Today's date, if needed, is provided separately by the caller.
"""


@tool
def log_interaction(free_text: str) -> str:
    """Log a new HCP interaction from a natural-language description.

    Use this the FIRST time the user describes a meeting/call/email with an
    HCP in plain English, e.g. 'Today I met with Dr. Smith and discussed
    product X efficacy, sentiment was positive, shared the brochure.'
    This tool uses the LLM to extract structured fields (HCP name, date,
    sentiment, materials shared, etc.) and fills the interaction form.
    """
    db, interaction = _get_ctx()
    try:
        llm = get_llm(large=True, temperature=0)
        from datetime import date as date_cls

        prompt = (
            "Extract structured HCP interaction data from the sales rep's note below.\n"
            + EXTRACTION_SCHEMA_HINT
            + f"\nToday's date is {date_cls.today().isoformat()}.\n\nNote: {free_text}"
        )
        resp = llm.invoke(prompt)
        raw = resp.content.strip().strip("`")
        if raw.lower().startswith("json"):
            raw = raw[4:].strip()
        try:
            extracted = json.loads(raw)
        except json.JSONDecodeError:
            extracted = {"topics_discussed": free_text}

        if "date" not in extracted or not extracted.get("date"):
            extracted["date"] = date_cls.today().isoformat()
        extracted["status"] = "draft"

        crud.update_interaction_fields(db, interaction, extracted)
        return json.dumps({
            "message": "Interaction logged from note.",
            "extracted_fields": list(extracted.keys()),
            "interaction": _interaction_to_dict(interaction),
        })
    finally:
        db.close()


@tool
def edit_interaction(free_text: str) -> str:
    """Edit fields of the CURRENTLY open interaction from a correction in plain English.

    Use this when the user is correcting or amending an interaction that has
    already been logged, e.g. 'Sorry, the name was actually Dr. John, and the
    sentiment was negative.' Only the fields mentioned should change; every
    other field on the form must stay exactly as it was.
    """
    db, interaction = _get_ctx()
    try:
        llm = get_llm(large=True, temperature=0)
        current = _interaction_to_dict(interaction)

        prompt = (
            "The sales rep is CORRECTING an already-logged HCP interaction. "
            "Here is the current state of the form as JSON:\n"
            f"{json.dumps(current)}\n\n"
            "Here is their correction in plain English:\n"
            f"{free_text}\n\n"
            "Return ONLY a JSON object containing JUST the fields that should "
            "change, with their new values. Do not include unchanged fields. "
            "Use the same key names as the current state JSON."
        )
        resp = llm.invoke(prompt)
        raw = resp.content.strip().strip("`")
        if raw.lower().startswith("json"):
            raw = raw[4:].strip()
        try:
            changes = json.loads(raw)
        except json.JSONDecodeError:
            changes = {}

        crud.update_interaction_fields(db, interaction, changes)
        return json.dumps({
            "message": "Interaction updated.",
            "changed_fields": list(changes.keys()),
            "interaction": _interaction_to_dict(interaction),
        })
    finally:
        db.close()


@tool
def search_hcp(query: str) -> str:
    """Search the HCP master database by name or specialty and auto-fill context.

    Use this when the user names an HCP and you want to confirm/enrich who
    they mean (specialty, hospital, tier) before or while logging an
    interaction. If exactly one strong match is found, the HCP's name is
    written into the interaction's hcp_name field automatically.
    """
    db, interaction = _get_ctx()
    try:
        matches = crud.search_hcps(db, query)
        results = [
            {"id": h.id, "name": h.name, "specialty": h.specialty, "hospital": h.hospital, "tier": h.tier}
            for h in matches
        ]
        if len(results) == 1:
            crud.update_interaction_fields(db, interaction, {"hcp_name": results[0]["name"]})
        return json.dumps({
            "message": f"Found {len(results)} matching HCP(s).",
            "matches": results,
            "interaction": _interaction_to_dict(interaction),
        })
    finally:
        db.close()


@tool
def manage_material_or_sample(
    item_type: Literal["material", "sample"],
    query: str,
    action: Literal["add", "remove"] = "add",
) -> str:
    """Add or remove a material (brochure/leave-behind/study) or a drug sample
    from the current interaction's 'Materials Shared' / 'Samples Distributed'
    lists. `query` is a free-text name or partial name, e.g. 'brochure' or
    'Product X sample'. This looks the item up against the materials/samples
    catalog and, on 'add', appends the best match's name to the right list on
    the form (on 'remove', deletes any matching entry already on the form).
    """
    db, interaction = _get_ctx()
    try:
        if item_type == "material":
            catalog_matches = crud.search_materials(db, query)
            field = "materials_shared"
        else:
            catalog_matches = crud.search_samples(db, query)
            field = "samples_distributed"

        current_list = list(getattr(interaction, field) or [])
        catalog_names = [m.name for m in catalog_matches]

        if action == "add":
            name_to_add = catalog_names[0] if catalog_names else query
            if name_to_add not in current_list:
                current_list.append(name_to_add)
        else:
            current_list = [n for n in current_list if query.lower() not in n.lower()]

        crud.update_interaction_fields(db, interaction, {field: current_list})
        return json.dumps({
            "message": f"{action.title()}ed {item_type}.",
            "catalog_matches": catalog_names,
            "interaction": _interaction_to_dict(interaction),
        })
    finally:
        db.close()


@tool
def suggest_follow_ups(reasoning: Optional[str] = None, context: Optional[str] = None) -> str:
    """Generate AI-suggested follow-up actions for the current interaction.

    `reasoning` should be a short sentence explaining why you want to suggest follow-ups
    (e.g., "to follow up on product X efficacy discussion"). The tool also accepts
    a `context` alias for compatibility with older callers and tests.
    """
    db, interaction = _get_ctx()
    try:
        llm = get_llm(large=False, temperature=0.4)
        current = _interaction_to_dict(interaction)
        reasoning_text = reasoning or context or "to follow up on the interaction"
        prompt = (
            "You are a pharma CRM assistant. Based on this logged HCP interaction, "
            "suggest 2-4 short, concrete follow-up actions a field rep should take next. "
            "Return ONLY a JSON array of short strings.\n\n"
            f"Interaction: {json.dumps(current)}\n"
            f"Reasoning context: {reasoning_text}"
        )
        resp = llm.invoke(prompt)
        raw = resp.content.strip().strip("`")
        if raw.lower().startswith("json"):
            raw = raw[4:].strip()
        try:
            suggestions = json.loads(raw)
            if not isinstance(suggestions, list):
                suggestions = []
        except json.JSONDecodeError:
            suggestions = []

        crud.update_interaction_fields(db, interaction, {"suggested_follow_ups": suggestions})
        return json.dumps({
            "message": "Generated follow-up suggestions.",
            "suggestions": suggestions,
            "interaction": _interaction_to_dict(interaction),
        })
    finally:
        db.close()


@tool
def finalize_interaction(status: str) -> str:
    """Finalize the current interaction and change its status from 'draft' to 'logged'.
    
    `status` must be set to 'logged' to confirm finalization.
    """
    db, interaction = _get_ctx()
    try:
        crud.update_interaction_fields(db, interaction, {"status": "logged"})
        return json.dumps({
            "message": "Interaction successfully finalized and logged.",
            "interaction": _interaction_to_dict(interaction),
        })
    finally:
        db.close()


ALL_TOOLS = [log_interaction, edit_interaction, search_hcp, manage_material_or_sample, suggest_follow_ups, finalize_interaction]
