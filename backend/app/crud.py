from datetime import date as date_cls

from sqlalchemy.orm import Session

from app import models


def get_or_create_interaction(db: Session, interaction_id: str | None) -> models.Interaction:
    if interaction_id:
        obj = db.query(models.Interaction).filter(models.Interaction.id == interaction_id).first()
        if obj:
            return obj
    obj = models.Interaction(date=date_cls.today().isoformat())
    db.add(obj)
    db.commit()
    db.refresh(obj)
    return obj


def update_interaction_fields(db: Session, interaction: models.Interaction, updates: dict) -> models.Interaction:
    for key, value in updates.items():
        if value is None:
            continue
        if hasattr(interaction, key):
            setattr(interaction, key, value)
    db.add(interaction)
    db.commit()
    db.refresh(interaction)
    return interaction


def search_hcps(db: Session, query: str):
    clean = query.lower().strip()
    for prefix in ["dr. ", "dr ", "doctor "]:
        if clean.startswith(prefix):
            clean = clean[len(prefix):].strip()
            break
    
    from sqlalchemy import or_, and_
    terms = clean.split()
    if not terms:
        return []
    
    clauses = []
    for term in terms:
        stemmed = term
        if term.endswith("ologist"):
            stemmed = term[:-7] + "ology"
        elif term.endswith("ologists"):
            stemmed = term[:-8] + "ology"
        
        clauses.append(
            or_(
                models.HCP.name.ilike(f"%{term}%"),
                models.HCP.specialty.ilike(f"%{term}%"),
                models.HCP.hospital.ilike(f"%{term}%"),
                models.HCP.name.ilike(f"%{stemmed}%"),
                models.HCP.specialty.ilike(f"%{stemmed}%"),
                models.HCP.hospital.ilike(f"%{stemmed}%")
            )
        )
    return (
        db.query(models.HCP)
        .filter(and_(*clauses))
        .limit(5)
        .all()
    )


def search_materials(db: Session, query: str):
    q = f"%{query.lower()}%"
    return db.query(models.Material).filter(models.Material.name.ilike(q)).limit(5).all()


def search_samples(db: Session, query: str):
    q = f"%{query.lower()}%"
    return db.query(models.Sample).filter(models.Sample.name.ilike(q)).limit(5).all()


def log_chat_message(db: Session, interaction_id: str, role: str, content: str):
    msg = models.ChatMessage(interaction_id=interaction_id, role=role, content=content)
    db.add(msg)
    db.commit()
