import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from alignment_lab.db.models import CostRecord, ModelConfig
from alignment_lab.db.session import get_db
from alignment_lab.models import service
from alignment_lab.models.schemas import (
    ModelConfigCreate,
    ModelConfigResponse,
    ModelConfigUpdate,
    ProviderCreate,
    ProviderResponse,
    ProviderUpdate,
    TestConnectionRequest,
    TestConnectionResponse,
)
from alignment_lab.providers.litellm_adapter import get_adapter

router = APIRouter()


# ─── Providers ────────────────────────────────────────────────────

@router.get("/providers", response_model=list[ProviderResponse])
async def list_providers(db: AsyncSession = Depends(get_db)):
    providers = await service.list_providers(db)
    return [
        ProviderResponse(
            id=p.id,
            name=p.name,
            provider_type=p.provider_type,
            has_api_key=p.api_key_encrypted is not None,
            base_url=p.base_url,
            is_active=p.is_active,
            created_at=p.created_at,
        )
        for p in providers
    ]


@router.post("/providers", response_model=ProviderResponse, status_code=201)
async def create_provider(data: ProviderCreate, db: AsyncSession = Depends(get_db)):
    p = await service.create_provider(db, data)
    return ProviderResponse(
        id=p.id,
        name=p.name,
        provider_type=p.provider_type,
        has_api_key=p.api_key_encrypted is not None,
        base_url=p.base_url,
        is_active=p.is_active,
        created_at=p.created_at,
    )


@router.get("/providers/{provider_id}", response_model=ProviderResponse)
async def get_provider(provider_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    p = await service.get_provider(db, provider_id)
    return ProviderResponse(
        id=p.id,
        name=p.name,
        provider_type=p.provider_type,
        has_api_key=p.api_key_encrypted is not None,
        base_url=p.base_url,
        is_active=p.is_active,
        created_at=p.created_at,
    )


@router.patch("/providers/{provider_id}", response_model=ProviderResponse)
async def update_provider(
    provider_id: uuid.UUID, data: ProviderUpdate, db: AsyncSession = Depends(get_db)
):
    p = await service.update_provider(db, provider_id, data)
    return ProviderResponse(
        id=p.id,
        name=p.name,
        provider_type=p.provider_type,
        has_api_key=p.api_key_encrypted is not None,
        base_url=p.base_url,
        is_active=p.is_active,
        created_at=p.created_at,
    )


@router.delete("/providers/{provider_id}", status_code=204)
async def delete_provider(provider_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    await service.delete_provider(db, provider_id)


# ─── Model Configs ────────────────────────────────────────────────

@router.get("/configs", response_model=list[ModelConfigResponse])
async def list_model_configs(
    provider_id: uuid.UUID | None = None, db: AsyncSession = Depends(get_db)
):
    return await service.list_model_configs(db, provider_id)


@router.post("/configs", response_model=ModelConfigResponse, status_code=201)
async def create_model_config(data: ModelConfigCreate, db: AsyncSession = Depends(get_db)):
    return await service.create_model_config(db, data)


@router.get("/configs/{model_id}", response_model=ModelConfigResponse)
async def get_model_config(model_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    return await service.get_model_config(db, model_id)


@router.patch("/configs/{model_id}", response_model=ModelConfigResponse)
async def update_model_config(
    model_id: uuid.UUID, data: ModelConfigUpdate, db: AsyncSession = Depends(get_db)
):
    return await service.update_model_config(db, model_id, data)


@router.delete("/configs/{model_id}", status_code=204)
async def delete_model_config(model_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    await service.delete_model_config(db, model_id)


# ─── Connection Test ──────────────────────────────────────────────

@router.post("/test-connection", response_model=TestConnectionResponse)
async def test_connection(data: TestConnectionRequest):
    adapter = get_adapter()
    success = await adapter.test_connection(
        litellm_model=data.litellm_model,
        api_key=data.api_key,
        base_url=data.base_url,
    )
    return TestConnectionResponse(
        success=success,
        message="Connection successful" if success else "Connection failed",
    )


# ─── Cost Tracking ───────────────────────────────────────────────

@router.get("/costs/summary")
async def get_cost_summary(db: AsyncSession = Depends(get_db)):
    """Get aggregated cost summary across all models."""
    result = await db.execute(
        select(
            CostRecord.model_config_id,
            ModelConfig.name,
            ModelConfig.litellm_model,
            func.sum(CostRecord.input_tokens).label("total_input_tokens"),
            func.sum(CostRecord.output_tokens).label("total_output_tokens"),
            func.sum(CostRecord.cost_usd).label("total_cost_usd"),
            func.count(CostRecord.id).label("request_count"),
        )
        .join(ModelConfig, CostRecord.model_config_id == ModelConfig.id)
        .group_by(CostRecord.model_config_id, ModelConfig.name, ModelConfig.litellm_model)
        .order_by(func.sum(CostRecord.cost_usd).desc())
    )
    rows = result.all()

    total_cost = sum(r.total_cost_usd or 0 for r in rows)
    total_requests = sum(r.request_count for r in rows)

    return {
        "total_cost_usd": round(total_cost, 6),
        "total_requests": total_requests,
        "by_model": [
            {
                "model_config_id": str(r.model_config_id),
                "model_name": r.name,
                "litellm_model": r.litellm_model,
                "total_input_tokens": r.total_input_tokens or 0,
                "total_output_tokens": r.total_output_tokens or 0,
                "total_cost_usd": round(r.total_cost_usd or 0, 6),
                "request_count": r.request_count,
            }
            for r in rows
        ],
    }
