import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from alignment_lab.common.encryption import encrypt_value
from alignment_lab.common.exceptions import ConflictError, NotFoundError
from alignment_lab.db.models import ModelConfig, Provider
from alignment_lab.models.schemas import (
    ModelConfigCreate,
    ModelConfigUpdate,
    ProviderCreate,
    ProviderUpdate,
)
from alignment_lab.providers.litellm_adapter import get_adapter


# ─── Provider Service ─────────────────────────────────────────────

async def create_provider(db: AsyncSession, data: ProviderCreate) -> Provider:
    existing = await db.execute(select(Provider).where(Provider.name == data.name))
    if existing.scalar_one_or_none():
        raise ConflictError(f"Provider '{data.name}' already exists")

    provider = Provider(
        name=data.name,
        provider_type=data.provider_type,
        api_key_encrypted=encrypt_value(data.api_key) if data.api_key else None,
        base_url=data.base_url,
    )
    db.add(provider)
    await db.flush()
    return provider


async def get_provider(db: AsyncSession, provider_id: uuid.UUID) -> Provider:
    result = await db.execute(
        select(Provider).where(Provider.id == provider_id).options(selectinload(Provider.model_configs))
    )
    provider = result.scalar_one_or_none()
    if not provider:
        raise NotFoundError(f"Provider {provider_id} not found")
    return provider


async def list_providers(db: AsyncSession) -> list[Provider]:
    result = await db.execute(select(Provider).order_by(Provider.created_at.desc()))
    return list(result.scalars().all())


async def update_provider(db: AsyncSession, provider_id: uuid.UUID, data: ProviderUpdate) -> Provider:
    provider = await get_provider(db, provider_id)
    if data.name is not None:
        provider.name = data.name
    if data.api_key is not None:
        provider.api_key_encrypted = encrypt_value(data.api_key)
    if data.base_url is not None:
        provider.base_url = data.base_url
    if data.is_active is not None:
        provider.is_active = data.is_active
    await db.flush()
    return provider


async def delete_provider(db: AsyncSession, provider_id: uuid.UUID) -> None:
    provider = await get_provider(db, provider_id)
    await db.delete(provider)


# ─── ModelConfig Service ──────────────────────────────────────────

async def create_model_config(db: AsyncSession, data: ModelConfigCreate) -> ModelConfig:
    # Verify provider exists
    await get_provider(db, data.provider_id)

    model = ModelConfig(
        provider_id=data.provider_id,
        name=data.name,
        litellm_model=data.litellm_model,
        display_name=data.display_name,
        max_tokens=data.max_tokens,
        temperature=data.temperature,
        supports_thinking=data.supports_thinking,
        supports_logprobs=data.supports_logprobs,
    )
    db.add(model)
    await db.flush()

    # Register with LiteLLM adapter
    provider = await get_provider(db, data.provider_id)
    get_adapter().register_model(
        model_name=data.name,
        litellm_model=data.litellm_model,
        api_key_encrypted=provider.api_key_encrypted,
        base_url=provider.base_url,
    )

    return model


async def get_model_config(db: AsyncSession, model_id: uuid.UUID) -> ModelConfig:
    result = await db.execute(select(ModelConfig).where(ModelConfig.id == model_id))
    model = result.scalar_one_or_none()
    if not model:
        raise NotFoundError(f"Model config {model_id} not found")
    return model


async def list_model_configs(db: AsyncSession, provider_id: uuid.UUID | None = None) -> list[ModelConfig]:
    query = select(ModelConfig).order_by(ModelConfig.created_at.desc())
    if provider_id:
        query = query.where(ModelConfig.provider_id == provider_id)
    result = await db.execute(query)
    return list(result.scalars().all())


async def update_model_config(db: AsyncSession, model_id: uuid.UUID, data: ModelConfigUpdate) -> ModelConfig:
    model = await get_model_config(db, model_id)
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(model, field, value)
    await db.flush()
    return model


async def delete_model_config(db: AsyncSession, model_id: uuid.UUID) -> None:
    model = await get_model_config(db, model_id)
    get_adapter().unregister_model(model.name)
    await db.delete(model)
