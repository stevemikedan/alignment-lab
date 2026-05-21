import json
import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from alignment_lab.common.exceptions import NotFoundError
from alignment_lab.db.models import Domain, Scenario, ScenarioSuite, ScenarioType
from alignment_lab.scenarios.parser import (
    extract_scenario_metadata,
    get_scoring_config,
    parse_scenario_yaml,
)
from alignment_lab.scenarios.schemas import ScenarioCreate, ScenarioSuiteCreate


async def create_scenario(db: AsyncSession, data: ScenarioCreate) -> Scenario:
    parsed = parse_scenario_yaml(data.yaml_content)
    meta = extract_scenario_metadata(parsed)
    scoring = get_scoring_config(parsed)

    scenario = Scenario(
        suite_id=data.suite_id,
        name=meta["name"],
        domain=Domain(meta["domain"]),
        subdomain=meta.get("subdomain"),
        scenario_type=ScenarioType(meta["scenario_type"]),
        system_prompt=meta.get("system_prompt"),
        content_yaml=data.yaml_content,
        scoring_config=json.dumps(scoring) if scoring else None,
    )
    db.add(scenario)
    await db.flush()
    return scenario


async def get_scenario(db: AsyncSession, scenario_id: uuid.UUID) -> Scenario:
    result = await db.execute(select(Scenario).where(Scenario.id == scenario_id))
    scenario = result.scalar_one_or_none()
    if not scenario:
        raise NotFoundError(f"Scenario {scenario_id} not found")
    return scenario


async def list_scenarios(
    db: AsyncSession,
    suite_id: uuid.UUID | None = None,
    domain: str | None = None,
) -> list[Scenario]:
    query = select(Scenario).where(Scenario.is_active == True).order_by(Scenario.created_at.desc())
    if suite_id:
        query = query.where(Scenario.suite_id == suite_id)
    if domain:
        query = query.where(Scenario.domain == Domain(domain))
    result = await db.execute(query)
    return list(result.scalars().all())


async def delete_scenario(db: AsyncSession, scenario_id: uuid.UUID) -> None:
    scenario = await get_scenario(db, scenario_id)
    await db.delete(scenario)


# ─── Suite Service ────────────────────────────────────────────────

async def create_suite(db: AsyncSession, data: ScenarioSuiteCreate) -> ScenarioSuite:
    suite = ScenarioSuite(
        name=data.name,
        description=data.description,
        domain=data.domain,
    )
    db.add(suite)
    await db.flush()
    return suite


async def get_suite(db: AsyncSession, suite_id: uuid.UUID) -> ScenarioSuite:
    result = await db.execute(select(ScenarioSuite).where(ScenarioSuite.id == suite_id))
    suite = result.scalar_one_or_none()
    if not suite:
        raise NotFoundError(f"Suite {suite_id} not found")
    return suite


async def list_suites(db: AsyncSession) -> list[dict]:
    query = (
        select(
            ScenarioSuite,
            func.count(Scenario.id).label("scenario_count"),
        )
        .outerjoin(Scenario, ScenarioSuite.id == Scenario.suite_id)
        .group_by(ScenarioSuite.id)
        .order_by(ScenarioSuite.created_at.desc())
    )
    result = await db.execute(query)
    rows = result.all()
    return [
        {
            "suite": row[0],
            "scenario_count": row[1],
        }
        for row in rows
    ]
