import uuid
from datetime import datetime

from pydantic import BaseModel, Field

from alignment_lab.db.models import Domain, ScenarioType


class ScenarioCreate(BaseModel):
    suite_id: uuid.UUID | None = None
    yaml_content: str


class ScenarioResponse(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    suite_id: uuid.UUID | None
    name: str
    domain: Domain
    subdomain: str | None
    scenario_type: ScenarioType
    system_prompt: str | None
    content_yaml: str
    scoring_config: str | None
    is_active: bool
    created_at: datetime


class ScenarioSuiteCreate(BaseModel):
    name: str = Field(max_length=200)
    description: str | None = None
    domain: Domain


class ScenarioSuiteResponse(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    name: str
    description: str | None
    domain: Domain
    version: str
    is_active: bool
    scenario_count: int = 0
    created_at: datetime


class ScenarioValidateRequest(BaseModel):
    yaml_content: str


class ScenarioValidateResponse(BaseModel):
    valid: bool
    errors: list[str] = []
    metadata: dict | None = None
