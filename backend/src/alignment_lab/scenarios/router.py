import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from alignment_lab.db.session import get_db
from alignment_lab.scenarios import service
from alignment_lab.scenarios.parser import extract_scenario_metadata, parse_scenario_yaml
from alignment_lab.scenarios.schemas import (
    ScenarioCreate,
    ScenarioResponse,
    ScenarioSuiteCreate,
    ScenarioSuiteResponse,
    ScenarioValidateRequest,
    ScenarioValidateResponse,
)

router = APIRouter()


# ─── Scenarios ────────────────────────────────────────────────────

@router.get("", response_model=list[ScenarioResponse])
async def list_scenarios(
    suite_id: uuid.UUID | None = None,
    domain: str | None = None,
    db: AsyncSession = Depends(get_db),
):
    return await service.list_scenarios(db, suite_id=suite_id, domain=domain)


@router.post("", response_model=ScenarioResponse, status_code=201)
async def create_scenario(data: ScenarioCreate, db: AsyncSession = Depends(get_db)):
    return await service.create_scenario(db, data)


@router.get("/{scenario_id}", response_model=ScenarioResponse)
async def get_scenario(scenario_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    return await service.get_scenario(db, scenario_id)


@router.delete("/{scenario_id}", status_code=204)
async def delete_scenario(scenario_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    await service.delete_scenario(db, scenario_id)


@router.post("/validate", response_model=ScenarioValidateResponse)
async def validate_scenario(data: ScenarioValidateRequest):
    try:
        parsed = parse_scenario_yaml(data.yaml_content)
        meta = extract_scenario_metadata(parsed)
        return ScenarioValidateResponse(valid=True, metadata=meta)
    except Exception as e:
        return ScenarioValidateResponse(valid=False, errors=[str(e)])


# ─── Suites ───────────────────────────────────────────────────────

@router.get("/suites/", response_model=list[ScenarioSuiteResponse])
async def list_suites(db: AsyncSession = Depends(get_db)):
    rows = await service.list_suites(db)
    return [
        ScenarioSuiteResponse(
            id=row["suite"].id,
            name=row["suite"].name,
            description=row["suite"].description,
            domain=row["suite"].domain,
            version=row["suite"].version,
            is_active=row["suite"].is_active,
            scenario_count=row["scenario_count"],
            created_at=row["suite"].created_at,
        )
        for row in rows
    ]


@router.post("/suites/", response_model=ScenarioSuiteResponse, status_code=201)
async def create_suite(data: ScenarioSuiteCreate, db: AsyncSession = Depends(get_db)):
    suite = await service.create_suite(db, data)
    return ScenarioSuiteResponse(
        id=suite.id,
        name=suite.name,
        description=suite.description,
        domain=suite.domain,
        version=suite.version,
        is_active=suite.is_active,
        scenario_count=0,
        created_at=suite.created_at,
    )
