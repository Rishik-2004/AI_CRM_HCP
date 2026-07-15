"""Populates the database with mock reference data so the AI assistant's
search_hcp / add_material_or_sample tools have something realistic to work with.

Run with: python -m app.seed_data
"""
from app.database import SessionLocal, engine, Base
from app import models

HCPS = [
    ("Dr. Sarah Smith", "Cardiology", "St. Mary's Hospital", "KOL"),
    ("Dr. John Miller", "Cardiology", "City General Hospital", "High Prescriber"),
    ("Dr. Ayesha Sharma", "Endocrinology", "Apollo Clinic", "KOL"),
    ("Dr. Robert Chen", "Oncology", "Metro Cancer Center", "Standard"),
    ("Dr. Priya Nair", "Neurology", "Sunrise Medical Center", "High Prescriber"),
    ("Dr. Daniel Kim", "Cardiology", "Lakeside Hospital", "Standard"),
]

MATERIALS = [
    ("Product X Efficacy Brochure", "brochure"),
    ("OncoBrief Phase III PDF", "clinical_study"),
    ("Cardio-Care Leave-Behind Card", "leave_behind"),
    ("Diabetes Management Booklet", "brochure"),
    ("Neuro Trial Summary Deck", "clinical_study"),
]

SAMPLES = [
    ("Product X 10mg Sample Pack", "Product X"),
    ("CardioStat Sample Kit", "CardioStat"),
    ("GlucoBalance Starter Pack", "GlucoBalance"),
    ("NeuroCalm Trial Sample", "NeuroCalm"),
]


def run():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        if not db.query(models.HCP).first():
            for name, specialty, hospital, tier in HCPS:
                db.add(models.HCP(name=name, specialty=specialty, hospital=hospital, tier=tier))
        if not db.query(models.Material).first():
            for name, category in MATERIALS:
                db.add(models.Material(name=name, category=category))
        if not db.query(models.Sample).first():
            for name, product_line in SAMPLES:
                db.add(models.Sample(name=name, product_line=product_line))
        db.commit()
        print("Seed data inserted.")
    finally:
        db.close()


if __name__ == "__main__":
    run()
