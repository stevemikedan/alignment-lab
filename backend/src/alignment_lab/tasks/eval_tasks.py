"""Celery tasks for async eval execution."""
import asyncio
import logging

from alignment_lab.tasks.worker import celery_app

logger = logging.getLogger(__name__)


def _run_async(coro):
    """Run an async function from sync Celery context."""
    loop = asyncio.new_event_loop()
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


@celery_app.task(bind=True, name="alignment_lab.run_eval")
def run_eval_task(self, run_id: str, scenario_ids: list[str], model_config_ids: list[str]):
    """Execute an eval run asynchronously via Celery."""
    import uuid
    from alignment_lab.db.session import get_session_factory
    from alignment_lab.evaluations.engine import EvalEngine
    from alignment_lab.db.models import EvalRun

    async def _execute():
        session_factory = get_session_factory()
        async with session_factory() as db:
            try:
                eval_run = await db.get(EvalRun, uuid.UUID(run_id))
                if not eval_run:
                    logger.error(f"Eval run {run_id} not found")
                    return

                engine = EvalEngine()
                await engine.run_evaluation(
                    db=db,
                    eval_run=eval_run,
                    scenario_ids=[uuid.UUID(s) for s in scenario_ids],
                    model_config_ids=[uuid.UUID(m) for m in model_config_ids],
                )
                await db.commit()
            except Exception:
                await db.rollback()
                raise

    _run_async(_execute())
    return {"run_id": run_id, "status": "completed"}
