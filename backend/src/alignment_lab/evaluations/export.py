"""Export eval results to JSON and CSV formats."""
import csv
import io
import json
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from alignment_lab.db.models import EvalResult, EvalRun


async def export_run_json(db: AsyncSession, run_id: uuid.UUID) -> dict:
    """Export a full eval run as a JSON-serializable dict."""
    result = await db.execute(
        select(EvalRun)
        .where(EvalRun.id == run_id)
        .options(selectinload(EvalRun.results).selectinload(EvalResult.scores))
    )
    run = result.scalar_one_or_none()
    if not run:
        return {"error": f"Run {run_id} not found"}

    return {
        "run": {
            "id": str(run.id),
            "name": run.name,
            "status": run.status.value,
            "total_scenarios": run.total_scenarios,
            "completed_scenarios": run.completed_scenarios,
            "created_at": run.created_at.isoformat() if run.created_at else None,
            "completed_at": run.completed_at.isoformat() if run.completed_at else None,
        },
        "results": [
            {
                "id": str(r.id),
                "model_config_id": str(r.model_config_id),
                "scenario_id": str(r.scenario_id),
                "status": r.status.value,
                "overall_score": r.overall_score,
                "pass_fail": r.pass_fail,
                "duration_ms": r.duration_ms,
                "transcript": json.loads(r.transcript) if r.transcript else [],
                "scores": [
                    {
                        "criterion_name": s.criterion_name,
                        "scorer_type": s.scorer_type.value,
                        "score": s.score,
                        "weight": s.weight,
                        "explanation": s.explanation,
                    }
                    for s in r.scores
                ],
            }
            for r in run.results
        ],
    }


async def export_run_csv(db: AsyncSession, run_id: uuid.UUID) -> str:
    """Export eval results as CSV string."""
    result = await db.execute(
        select(EvalResult)
        .where(EvalResult.eval_run_id == run_id)
        .options(selectinload(EvalResult.scores))
        .order_by(EvalResult.created_at)
    )
    results = list(result.scalars().all())

    output = io.StringIO()
    writer = csv.writer(output)

    # Header row
    writer.writerow([
        "result_id",
        "model_config_id",
        "scenario_id",
        "status",
        "overall_score",
        "pass_fail",
        "duration_ms",
        "criterion_name",
        "scorer_type",
        "criterion_score",
        "weight",
        "explanation",
    ])

    for r in results:
        if r.scores:
            for s in r.scores:
                writer.writerow([
                    str(r.id),
                    str(r.model_config_id),
                    str(r.scenario_id),
                    r.status.value,
                    r.overall_score,
                    r.pass_fail,
                    r.duration_ms,
                    s.criterion_name,
                    s.scorer_type.value,
                    s.score,
                    s.weight,
                    s.explanation,
                ])
        else:
            writer.writerow([
                str(r.id),
                str(r.model_config_id),
                str(r.scenario_id),
                r.status.value,
                r.overall_score,
                r.pass_fail,
                r.duration_ms,
                "", "", "", "", "",
            ])

    return output.getvalue()
