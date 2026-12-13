from typing import Literal
from uuid import UUID
from pydantic import BaseModel, Field, model_validator

class Reference(BaseModel):
    asset_id: UUID
    kind: Literal["character", "location", "wardrobe", "vehicle", "prop"]
    name: str = Field(min_length=1, max_length=120)
    description: str = Field(default="", max_length=4000)
    locked: bool = True

class ContinuityManifest(BaseModel):
    project_id: UUID
    references: list[Reference] = Field(default_factory=list, max_length=200)

    @model_validator(mode="after")
    def unique_assets(self):
        ids = [ref.asset_id for ref in self.references]
        if len(ids) != len(set(ids)):
            raise ValueError("Duplicate reference asset")
        return self
