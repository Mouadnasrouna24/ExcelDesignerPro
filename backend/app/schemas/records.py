from datetime import datetime

from pydantic import BaseModel, Field


class RecordCreate(BaseModel):
    nom: str = Field(min_length=1, max_length=255)
    categorie: str = Field(default="Autre", max_length=120)
    description: str = Field(default="", max_length=5000)
    date: str = Field(min_length=10, max_length=10)  # YYYY-MM-DD
    montant: float = 0.0
    statut: str = Field(default="Actif", max_length=32)


class RecordUpdate(RecordCreate):
    pass


class RecordOut(BaseModel):
    id: int
    entity_type: str
    business_id: str
    nom: str
    categorie: str
    description: str
    date: str
    montant: float
    statut: str
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}
