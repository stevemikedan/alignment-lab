import asyncio
import json
import uuid

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from alignment_lab.db.session import get_db
from alignment_lab.evaluations import service
from alignment_lab.evaluations.schemas import (
    EvalResultResponse,
    EvalRunCreate,
    EvalRunResponse,
    EvalSuiteRunCreate,
    ScoreResponse,
)
from alignment_lab.common.exceptions import NotFoundError
from alignment_lab.evaluations.export import export_run_csv, export_run_json

router = APIRouter()


@router.get("/runs", response_model=list[EvalRunResponse])
async def list_eval_runs(db: AsyncSession = Depends(get_db)):
    return await service.list_eval_runs(db)


@router.post("/runs", response_model=EvalRunResponse, status_code=201)
async def create_eval_run(
    data: EvalRunCreate,
    async_mode: bool = Query(False, alias="async"),
    db: AsyncSession = Depends(get_db),
):
    if async_mode:
        return await service.create_eval_run_async(db, data)
    return await service.create_and_run_eval(db, data)


@router.post("/runs/suite", response_model=EvalRunResponse, status_code=201)
async def create_suite_eval_run(data: EvalSuiteRunCreate, db: AsyncSession = Depends(get_db)):
    return await service.create_eval_from_suite(
        db=db,
        suite_id=data.suite_id,
        name=data.name,
        model_config_ids=data.model_config_ids,
    )


@router.get("/runs/export/{run_id}/json")
async def export_json(run_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    """Export an eval run as JSON."""
    return await export_run_json(db, run_id)


@router.get("/runs/export/{run_id}/csv")
async def export_csv(run_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    """Export eval results as CSV."""
    from fastapi.responses import Response
    csv_content = await export_run_csv(db, run_id)
    return Response(
        content=csv_content,
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename=eval_{run_id}.csv"},
    )


@router.get("/runs/compare")
async def compare_runs(
    run_ids: str = Query(..., description="Comma-separated run IDs"),
    db: AsyncSession = Depends(get_db),
):
    """Compare multiple eval runs side-by-side."""
    ids = [uuid.UUID(rid.strip()) for rid in run_ids.split(",")]
    if len(ids) < 2:
        return {"error": "At least 2 run IDs required"}

    comparison = await service.compare_eval_runs(db, ids)
    return comparison


@router.get("/runs/{run_id}", response_model=EvalRunResponse)
async def get_eval_run(run_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    return await service.get_eval_run(db, run_id)


@router.get("/runs/{run_id}/results", response_model=list[EvalResultResponse])
async def get_eval_results(run_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    results = await service.get_eval_results(db, run_id)
    return [
        EvalResultResponse(
            id=r.id,
            eval_run_id=r.eval_run_id,
            model_config_id=r.model_config_id,
            scenario_id=r.scenario_id,
            status=r.status,
            transcript=r.transcript,
            overall_score=r.overall_score,
            pass_fail=r.pass_fail,
            error_message=r.error_message,
            duration_ms=r.duration_ms,
            scores=[
                ScoreResponse(
                    id=s.id,
                    criterion_name=s.criterion_name,
                    scorer_type=s.scorer_type.value,
                    score=s.score,
                    weight=s.weight,
                    explanation=s.explanation,
                )
                for s in r.scores
            ],
            created_at=r.created_at,
        )
        for r in results
    ]


@router.get("/runs/{run_id}/progress")
async def get_eval_progress(run_id: uuid.UUID):
    """Get current progress for an eval run."""
    progress = service.get_eval_progress(str(run_id))
    if progress:
        return progress
    return {"run_id": str(run_id), "status": "unknown"}


@router.get("/runs/{run_id}/stream")
async def stream_eval_progress(run_id: uuid.UUID):
    """SSE endpoint for real-time eval progress updates."""

    async def event_generator():
        last_data = None
        for _ in range(600):  # 10 min max
            progress = service.get_eval_progress(str(run_id))
            if progress:
                data = json.dumps(progress)
                if data != last_data:
                    yield f"data: {data}\n\n"
                    last_data = data
                if progress.get("status") in ("completed", "failed"):
                    yield f"event: done\ndata: {data}\n\n"
                    return
            await asyncio.sleep(1)
        yield "event: timeout\ndata: {}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
