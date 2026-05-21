import uuid
from datetime import datetime

from pydantic import BaseModel, Field

from alignment_lab.db.models import ProviderType


# ─── Provider Schemas ─────────────────────────────────────────────

class ProviderCreate(BaseModel):
    name: str = Field(max_length=100)
    provider_type: ProviderType
    api_key: str | None = None
    base_url: str | None = None


class ProviderUpdate(BaseModel):
    name: str | None = None
    api_key: str | None = None
    base_url: str | None = None
    is_active: bool | None = None


class ProviderResponse(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    name: str
    provider_type: ProviderType
    has_api_key: bool = False
    base_url: str | None = None
    is_active: bool
    created_at: datetime


# ─── ModelConfig Schemas ──────────────────────────────────────────

class ModelConfigCreate(BaseModel):
    provider_id: uuid.UUID
    name: str = Field(max_length=200)
    litellm_model: str = Field(max_length=200)
    display_name: str | None = None
    max_tokens: int = 4096
    temperature: float = 0.0
    supports_thinking: bool = False
    supports_logprobs: bool = False


class ModelConfigUpdate(BaseModel):
    display_name: str | None = None
    max_tokens: int | None = None
    temperature: float | None = None
    is_active: bool | None = None


class ModelConfigResponse(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    provider_id: uuid.UUID
    name: str
    litellm_model: str
    display_name: str | None
    max_tokens: int
    temperature: float
    supports_thinking: bool
    supports_logprobs: bool
    is_active: bool
    created_at: datetime


class TestConnectionRequest(BaseModel):
    litellm_model: str
    api_key: str | None = None
    base_url: str | None = None


class TestConnectionResponse(BaseModel):
    success: bool
    message: str
