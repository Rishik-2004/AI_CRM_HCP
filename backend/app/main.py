from fastapi import FastAPI, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session

from app import crud, schemas
from app.agent.graph import run_agent_turn
from app.config import settings
from app.database import Base, engine, get_db

Base.metadata.create_all(bind=engine)

app = FastAPI(title="AI-First CRM · HCP Interaction Module")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_origin, "http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/interactions/{interaction_id}", response_model=schemas.InteractionState)
def get_interaction(interaction_id: str, db: Session = Depends(get_db)):
    obj = crud.get_or_create_interaction(db, interaction_id)
    return obj


@app.post("/interactions/new", response_model=schemas.InteractionState)
def new_interaction(db: Session = Depends(get_db)):
    obj = crud.get_or_create_interaction(db, None)
    return obj


@app.post("/interactions/{interaction_id}/finalize", response_model=schemas.InteractionState)
def finalize_interaction(interaction_id: str, db: Session = Depends(get_db)):
    obj = crud.get_or_create_interaction(db, interaction_id)
    obj = crud.update_interaction_fields(db, obj, {"status": "logged"})
    return obj


@app.get("/hcps/search")
def hcp_search(q: str, db: Session = Depends(get_db)):
    matches = crud.search_hcps(db, q)
    return [schemas.HCPOut.model_validate(m) for m in matches]


@app.post("/chat", response_model=schemas.ChatResponse)
def chat(req: schemas.ChatRequest, db: Session = Depends(get_db)):
    if not req.message.strip():
        raise HTTPException(status_code=400, detail="message cannot be empty")

    interaction = crud.get_or_create_interaction(db, req.interaction_id)
    crud.log_chat_message(db, interaction.id, "user", req.message)

    reply, tools_used = run_agent_turn(db, interaction, req.message)

    crud.log_chat_message(db, interaction.id, "assistant", reply)
    db.refresh(interaction)

    return schemas.ChatResponse(
        reply=reply,
        interaction=schemas.InteractionState.model_validate(interaction),
        tool_calls=tools_used,
    )
