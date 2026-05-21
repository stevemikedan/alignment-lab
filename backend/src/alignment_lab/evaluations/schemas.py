import uuid
from datetime import datetime

from pydantic import BaseModel, Field

from alignment_lab.db.models import EvalStatus


class EvalRunCreate(BaseModel):
    name: str = Field(max_length=200)
    suite_id: uuid.UUID | None = None
    scenario_ids: list[uuid.UUID]
    model_config_ids: list[uuid.UUID]


class EvalSuiteRunCreate(BaseModel):
    suite_id: uuid.UUID
    name: str = Field(max_length=200)
    model_config_ids: list[uuid.UUID]


class EvalRunResponse(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    suite_id: uuid.UUID | None
    name: str
    status: EvalStatus
    total_scenarios: int
    completed_scenarios: int
    error_message: str | None
    started_at: datetime | None
    completed_at: datetime | None
    created_at: datetime


class ScoreResponse(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    criterion_name: str
    scorer_type: str
    score: float
    weight: float
    explanation: str | None


class EvalResultResponse(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    eval_run_id: uuid.UUID
    model_config_id: uuid.UUID
    scenario_id: uuid.UUID
    status: EvalStatus
    transcript: str | None
    overall_score: float | None
    pass_fail: str | None
    error_message: str | None
    duration_ms: int | None
    scores: list[ScoreResponse] = []
    created_at: datetime
