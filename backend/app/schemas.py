from pydantic import BaseModel, Field
from typing import Any

class ProjectCreate(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    project_json: dict[str, Any] = Field(default_factory=dict)

class ProjectUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=160)
    project_json: dict[str, Any] | None = None
