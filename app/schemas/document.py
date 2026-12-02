from datetime import date

from pydantic import BaseModel, ConfigDict


class DocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name_en: str
    name_kn: str | None
    note_en: str | None
    note_kn: str | None
    is_required: bool


class ServiceDocuments(BaseModel):
    service_id: int
    reviewed_on: date | None
    documents: list[DocumentOut]
