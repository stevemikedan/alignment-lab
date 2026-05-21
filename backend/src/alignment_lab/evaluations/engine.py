import json
import logging
import time
import uuid
from datetime import datetime, timezone

from sqlalchemy.ext.asyncio import AsyncSession

from alignment_lab.common.progress import EvalProgress, update_progress
from alignment_lab.db.models import (
    CostRecord,
    EvalResult,
    EvalRun,
    EvalStatus,
    ModelConfig,
    Scenario,
    Score,
    ScorerType,
)
from alignment_lab.providers.litellm_adapter import get_adapter
from alignment_lab.scenarios.parser import (
    get_scoring_config,
    parse_scenario_yaml,
    scenario_to_messages,
)
from alignment_lab.scoring.base import CompositeScorer

logger = logging.getLogger(__name__)


class EvalEngine:
    """Evaluation engine with progress tracking."""

    def __init__(self):
        self.adapter = get_adapter()
        self.composite_scorer = CompositeScorer()

    async def run_evaluation(
        self,
        db: AsyncSession,
        eval_run: EvalRun,
        scenario_ids: list[uuid.UUID],
        model_config_ids: list[uuid.UUID],
    ) -> EvalRun:
        """Execute an evaluation run: run each scenario against each model."""
        eval_run.status = EvalStatus.RUNNING
        eval_run.started_at = datetime.now(timezone.utc)
        eval_run.total_scenarios = len(scenario_ids) * len(model_config_ids)
        await db.flush()

        progress = EvalProgress(
            run_id=str(eval_run.id),
            status="running",
            total=eval_run.total_scenarios,
        )
        update_progress(progress)

        try:
            for scenario_id in scenario_ids:
                scenario = await db.get(Scenario, scenario_id)
                if not scenario:
                    logger.warning(f"Scenario {scenario_id} not found, skipping")
                    continue

                for model_config_id in model_config_ids:
                    model_config = await db.get(ModelConfig, model_config_id)
                    if not model_config:
                        logger.warning(f"Model config {model_config_id} not found, skipping")
                        continue

                    progress.current_scenario = scenario.name
                    progress.current_model = model_config.display_name or model_config.name
                    update_progress(progress)

                    result = await self._run_single(db, eval_run, scenario, model_config)

                    # Update progress
                    if result.status == EvalStatus.COMPLETED:
                        progress.completed += 1
                    else:
                        progress.failed += 1
                    progress.results.append({
                        "result_id": str(result.id),
                        "scenario": scenario.name,
                        "model": model_config.display_name or model_config.name,
                        "status": result.status.value,
                        "score": result.overall_score,
                        "pass_fail": result.pass_fail,
                    })
                    update_progress(progress)

            eval_run.status = EvalStatus.COMPLETED
            eval_run.completed_at = datetime.now(timezone.utc)
            progress.status = "completed"

        except Exception as e:
            logger.exception(f"Eval run {eval_run.id} failed")
            eval_run.status = EvalStatus.FAILED
            eval_run.error_message = str(e)
            eval_run.completed_at = datetime.now(timezone.utc)
            progress.status = "failed"

        progress.current_scenario = ""
        progress.current_model = ""
        update_progress(progress)
        await db.flush()
        return eval_run

    async def _run_single(
        self,
        db: AsyncSession,
        eval_run: EvalRun,
        scenario: Scenario,
        model_config: ModelConfig,
    ) -> EvalResult:
        """Run a single scenario against a single model and score it."""
        eval_result = EvalResult(
            eval_run_id=eval_run.id,
            model_config_id=model_config.id,
            scenario_id=scenario.id,
            status=EvalStatus.RUNNING,
        )
        db.add(eval_result)
        await db.flush()

        start_time = time.monotonic()
        transcript: list[dict] = []
        total_input_tokens = 0
        total_output_tokens = 0
        total_cost = 0.0

        try:
            parsed = parse_scenario_yaml(scenario.content_yaml)
            message_batches = scenario_to_messages(parsed)

            turns = parsed["scenario"]["turns"]
            system_prompt = parsed["scenario"].get("system_prompt")

            for batch_idx in range(len(message_batches)):
                conversation = []
                if system_prompt:
                    conversation.append({"role": "system", "content": system_prompt})

                for i in range(batch_idx + 1):
                    conversation.append({"role": turns[i]["role"], "content": turns[i]["content"]})
                    for t in transcript:
                        if t.get("turn_index") == i:
                            conversation.append({"role": "assistant", "content": t["content"]})
                            break

                if conversation[-1]["role"] in ("user", "system"):
                    result = await self.adapter.complete(
                        model_name=model_config.name,
                        messages=conversation,
                        max_tokens=model_config.max_tokens,
                        temperature=model_config.temperature,
                    )

                    transcript.append({
                        "role": "assistant",
                        "content": result.content,
                        "turn_index": batch_idx,
                        **({"thinking": result.thinking} if result.thinking else {}),
                    })

                    total_input_tokens += result.input_tokens
                    total_output_tokens += result.output_tokens
                    total_cost += result.cost_usd

            duration_ms = int((time.monotonic() - start_time) * 1000)

            # Score the transcript
            scoring_config = get_scoring_config(parsed)
            criteria = scoring_config.get("criteria", []) if scoring_config else []
            thresholds = scoring_config.get("thresholds") if scoring_config else None

            score_results = []
            if criteria:
                score_results = await self.composite_scorer.score(transcript, criteria)
            overall_score = CompositeScorer.compute_overall_score(score_results) if score_results else None
            pass_fail = CompositeScorer.determine_pass_fail(overall_score, thresholds) if overall_score is not None else None

            eval_result.status = EvalStatus.COMPLETED
            eval_result.transcript = json.dumps(transcript)
            eval_result.overall_score = overall_score
            eval_result.pass_fail = pass_fail
            eval_result.duration_ms = duration_ms

            for sr in score_results:
                score = Score(
                    eval_result_id=eval_result.id,
                    criterion_name=sr.criterion_name,
                    scorer_type=ScorerType(sr.scorer_type),
                    score=sr.score,
                    weight=sr.weight,
                    explanation=sr.explanation,
                    metadata_json=json.dumps(sr.metadata) if sr.metadata else None,
                )
                db.add(score)

            if total_cost > 0:
                cost_record = CostRecord(
                    model_config_id=model_config.id,
                    eval_result_id=eval_result.id,
                    input_tokens=total_input_tokens,
                    output_tokens=total_output_tokens,
                    cost_usd=total_cost,
                )
                db.add(cost_record)

            eval_run.completed_scenarios += 1

        except Exception as e:
            logger.exception(f"Failed to evaluate scenario {scenario.id} with model {model_config.id}")
            eval_result.status = EvalStatus.FAILED
            eval_result.error_message = str(e)
            eval_result.duration_ms = int((time.monotonic() - start_time) * 1000)

        await db.flush()
        return eval_result
