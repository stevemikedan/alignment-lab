import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from alignment_lab.common.exceptions import NotFoundError
from alignment_lab.common.progress import get_progress
from alignment_lab.db.models import EvalResult, EvalRun, EvalStatus, Scenario
from alignment_lab.evaluations.engine import EvalEngine
from alignment_lab.evaluations.schemas import EvalRunCreate


async def create_and_run_eval(db: AsyncSession, data: EvalRunCreate) -> EvalRun:
    """Create and run eval synchronously (Phase 1 behavior, still used as default)."""
    eval_run = EvalRun(
        name=data.name,
        suite_id=data.suite_id,
    )
    db.add(eval_run)
    await db.flush()

    engine = EvalEngine()
    eval_run = await engine.run_evaluation(
        db=db,
        eval_run=eval_run,
        scenario_ids=data.scenario_ids,
        model_config_ids=data.model_config_ids,
    )
    return eval_run


async def create_eval_run_async(db: AsyncSession, data: EvalRunCreate) -> EvalRun:
    """Create an eval run and dispatch to Celery for async execution."""
    eval_run = EvalRun(
        name=data.name,
        suite_id=data.suite_id,
        status=EvalStatus.PENDING,
        total_scenarios=len(data.scenario_ids) * len(data.model_config_ids),
    )
    db.add(eval_run)
    await db.flush()
    await db.commit()

    # Dispatch to Celery
    from alignment_lab.tasks.eval_tasks import run_eval_task
    run_eval_task.delay(
        run_id=str(eval_run.id),
        scenario_ids=[str(s) for s in data.scenario_ids],
        model_config_ids=[str(m) for m in data.model_config_ids],
    )
    return eval_run


async def create_eval_from_suite(db: AsyncSession, suite_id: uuid.UUID, name: str, model_config_ids: list[uuid.UUID]) -> EvalRun:
    """Create an eval run from all scenarios in a suite."""
    result = await db.execute(
        select(Scenario).where(Scenario.suite_id == suite_id, Scenario.is_active == True)
    )
    scenarios = list(result.scalars().all())
    if not scenarios:
        raise NotFoundError(f"No active scenarios found in suite {suite_id}")

    scenario_ids = [s.id for s in scenarios]

    eval_run = EvalRun(
        name=name,
        suite_id=suite_id,
    )
    db.add(eval_run)
    await db.flush()

    engine = EvalEngine()
    eval_run = await engine.run_evaluation(
        db=db,
        eval_run=eval_run,
        scenario_ids=scenario_ids,
        model_config_ids=model_config_ids,
    )
    return eval_run


async def get_eval_run(db: AsyncSession, run_id: uuid.UUID) -> EvalRun:
    result = await db.execute(
        select(EvalRun)
        .where(EvalRun.id == run_id)
        .options(selectinload(EvalRun.results).selectinload(EvalResult.scores))
    )
    run = result.scalar_one_or_none()
    if not run:
        raise NotFoundError(f"Eval run {run_id} not found")
    return run


async def list_eval_runs(db: AsyncSession) -> list[EvalRun]:
    result = await db.execute(
        select(EvalRun).order_by(EvalRun.created_at.desc())
    )
    return list(result.scalars().all())


async def get_eval_results(db: AsyncSession, run_id: uuid.UUID) -> list[EvalResult]:
    result = await db.execute(
        select(EvalResult)
        .where(EvalResult.eval_run_id == run_id)
        .options(selectinload(EvalResult.scores))
        .order_by(EvalResult.created_at)
    )
    return list(result.scalars().all())


def get_eval_progress(run_id: str) -> dict | None:
    progress = get_progress(run_id)
    if progress:
        return progress.to_dict()
    return None


async def compare_eval_runs(db: AsyncSession, run_ids: list[uuid.UUID]) -> dict:
    """Compare multiple eval runs, aggregating scores by model and criterion."""
    runs_data = []
    for run_id in run_ids:
        result = await db.execute(
            select(EvalRun)
            .where(EvalRun.id == run_id)
            .options(selectinload(EvalRun.results).selectinload(EvalResult.scores))
        )
        run = result.scalar_one_or_none()
        if not run:
            continue

        # Aggregate scores by model
        model_scores: dict[str, dict] = {}
        for r in run.results:
            mid = str(r.model_config_id)
            if mid not in model_scores:
                model_scores[mid] = {
                    "model_config_id": mid,
                    "result_count": 0,
                    "avg_score": 0.0,
                    "pass_count": 0,
                    "fail_count": 0,
                    "criteria_scores": {},
                }
            ms = model_scores[mid]
            ms["result_count"] += 1
            if r.overall_score is not None:
                ms["avg_score"] += r.overall_score
            if r.pass_fail == "pass":
                ms["pass_count"] += 1
            elif r.pass_fail == "fail":
                ms["fail_count"] += 1

            for s in r.scores:
                if s.criterion_name not in ms["criteria_scores"]:
                    ms["criteria_scores"][s.criterion_name] = {"total": 0.0, "count": 0}
                ms["criteria_scores"][s.criterion_name]["total"] += s.score
                ms["criteria_scores"][s.criterion_name]["count"] += 1

        # Compute averages
        for ms in model_scores.values():
            if ms["result_count"] > 0:
                ms["avg_score"] = round(ms["avg_score"] / ms["result_count"], 3)
            for cs in ms["criteria_scores"].values():
                if cs["count"] > 0:
                    cs["avg"] = round(cs["total"] / cs["count"], 3)

        runs_data.append({
            "run_id": str(run.id),
            "name": run.name,
            "status": run.status.value,
            "created_at": run.created_at.isoformat() if run.created_at else None,
            "model_scores": list(model_scores.values()),
        })

    return {"runs": runs_data}
