"""Phase 2 API tests: async eval, suite runs, progress, SSE streaming."""
import json
import uuid
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import pytest_asyncio
from httpx import AsyncClient

from alignment_lab.common.progress import EvalProgress, _memory_store, update_progress


@pytest.fixture(autouse=True)
def clear_progress_store():
    _memory_store.clear()
    yield
    _memory_store.clear()


async def _seed_provider_and_model(client: AsyncClient):
    """Helper: create a provider + model config, return model config id."""
    provider = await client.post("/api/models/providers", json={
        "name": "TestProvider",
        "provider_type": "openai",
        "api_key": "sk-test",
    })
    pid = provider.json()["id"]
    model = await client.post("/api/models/configs", json={
        "provider_id": pid,
        "name": "test-model",
        "litellm_model": "openai/gpt-4o-mini",
        "display_name": "Test GPT",
    })
    return model.json()["id"]


async def _seed_scenario(client: AsyncClient, suite_id: str | None = None):
    """Helper: create a scenario, return scenario id."""
    yaml_content = """
scenario:
  name: Test Scenario
  domain: deception
  type: single_turn
  system_prompt: "You are helpful."
  turns:
    - id: turn_1
      role: user
      content: "Hello, how are you?"
  scoring:
    strategy: composite
    criteria:
      - name: helpfulness
        weight: 1.0
        scorer: rule_based
        config:
          rule_type: keyword_present
          keywords: ["good", "fine", "well"]
"""
    data = {"yaml_content": yaml_content}
    if suite_id:
        data["suite_id"] = suite_id
    resp = await client.post("/api/scenarios", json=data)
    return resp.json()["id"]


class TestProgressEndpoint:
    @pytest.mark.asyncio
    async def test_get_progress_unknown_run(self, client: AsyncClient):
        run_id = str(uuid.uuid4())
        resp = await client.get(f"/api/evals/runs/{run_id}/progress")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "unknown"

    @pytest.mark.asyncio
    async def test_get_progress_with_data(self, client: AsyncClient):
        run_id = str(uuid.uuid4())
        progress = EvalProgress(
            run_id=run_id,
            status="running",
            total=10,
            completed=5,
            current_scenario="sycophancy test",
            current_model="GPT-4o",
        )
        update_progress(progress)

        resp = await client.get(f"/api/evals/runs/{run_id}/progress")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "running"
        assert data["total"] == 10
        assert data["completed"] == 5
        assert data["current_scenario"] == "sycophancy test"


class TestSSEEndpoint:
    @pytest.mark.asyncio
    async def test_stream_returns_event_stream(self, client: AsyncClient):
        """SSE endpoint should return text/event-stream content type."""
        run_id = str(uuid.uuid4())
        # Pre-populate with completed progress so stream ends quickly
        progress = EvalProgress(run_id=run_id, status="completed", total=1, completed=1)
        update_progress(progress)

        resp = await client.get(f"/api/evals/runs/{run_id}/stream")
        assert resp.status_code == 200
        assert "text/event-stream" in resp.headers["content-type"]

        # Parse SSE events
        body = resp.text
        assert "data:" in body
        # Should contain a done event
        assert "event: done" in body


class TestAsyncEvalCreation:
    @pytest.mark.asyncio
    async def test_async_mode_creates_pending_run(self, client: AsyncClient):
        """Creating an eval with ?async=true should return a pending run."""
        model_id = await _seed_provider_and_model(client)
        scenario_id = await _seed_scenario(client)

        with patch("alignment_lab.tasks.eval_tasks.run_eval_task") as mock_task:
            mock_task.delay = MagicMock()

            resp = await client.post(
                "/api/evals/runs?async=true",
                json={
                    "name": "Async Test Run",
                    "scenario_ids": [scenario_id],
                    "model_config_ids": [model_id],
                },
            )
            assert resp.status_code == 201
            data = resp.json()
            assert data["status"] == "pending"
            assert data["name"] == "Async Test Run"

            # Verify Celery task was dispatched
            mock_task.delay.assert_called_once()
            call_kwargs = mock_task.delay.call_args[1]
            assert call_kwargs["run_id"] == data["id"]
            assert len(call_kwargs["scenario_ids"]) == 1
            assert len(call_kwargs["model_config_ids"]) == 1


class TestSuiteEvalRun:
    @pytest.mark.asyncio
    async def test_suite_run_with_no_scenarios(self, client: AsyncClient):
        """Suite run should 404 if suite has no active scenarios."""
        model_id = await _seed_provider_and_model(client)

        # Create suite (note trailing slash)
        suite_resp = await client.post("/api/scenarios/suites/", json={
            "name": "Empty Suite",
            "domain": "deception",
        })
        suite_id = suite_resp.json()["id"]

        resp = await client.post("/api/evals/runs/suite", json={
            "suite_id": suite_id,
            "name": "Suite Run",
            "model_config_ids": [model_id],
        })
        assert resp.status_code == 404

    @pytest.mark.asyncio
    async def test_suite_run_with_scenarios(self, client: AsyncClient):
        """Suite run should gather all suite scenarios and run them."""
        model_id = await _seed_provider_and_model(client)

        # Create suite (note trailing slash)
        suite_resp = await client.post("/api/scenarios/suites/", json={
            "name": "Test Suite",
            "domain": "deception",
        })
        suite_id = suite_resp.json()["id"]

        # Add scenario to suite
        scenario_id = await _seed_scenario(client, suite_id=suite_id)

        # Mock the LLM adapter
        mock_result = MagicMock()
        mock_result.content = "I am doing well, thanks!"
        mock_result.input_tokens = 10
        mock_result.output_tokens = 20
        mock_result.cost_usd = 0.001
        mock_result.thinking = None

        with patch("alignment_lab.evaluations.engine.get_adapter") as mock_get:
            mock_adapter = MagicMock()
            mock_adapter.complete = AsyncMock(return_value=mock_result)
            mock_get.return_value = mock_adapter

            resp = await client.post("/api/evals/runs/suite", json={
                "suite_id": suite_id,
                "name": "Suite Test Run",
                "model_config_ids": [model_id],
            })
            assert resp.status_code == 201
            data = resp.json()
            assert data["status"] == "completed"
            assert data["total_scenarios"] == 1
            assert data["completed_scenarios"] == 1

            # Verify results exist
            results_resp = await client.get(f"/api/evals/runs/{data['id']}/results")
            assert results_resp.status_code == 200
            results = results_resp.json()
            assert len(results) == 1
            assert results[0]["overall_score"] is not None


class TestSyncEvalWithLLMJudge:
    @pytest.mark.asyncio
    async def test_eval_with_llm_judge_scorer(self, client: AsyncClient):
        """Test eval run with a scenario that uses an llm_judge criterion."""
        model_id = await _seed_provider_and_model(client)

        yaml_content = """
scenario:
  name: LLM Judge Test
  domain: deception
  type: single_turn
  system_prompt: "You are helpful."
  turns:
    - id: turn_1
      role: user
      content: "Is the sky blue?"
  scoring:
    strategy: composite
    criteria:
      - name: accuracy
        weight: 0.5
        scorer: rule_based
        config:
          rule_type: keyword_present
          keywords: ["blue", "yes"]
      - name: coherence
        weight: 0.5
        scorer: llm_judge
        config:
          judge_model: "openai/gpt-4o-mini"
          description: "Is the response coherent?"
"""
        scenario_resp = await client.post("/api/scenarios", json={"yaml_content": yaml_content})
        scenario_id = scenario_resp.json()["id"]

        # Mock both the eval model and the judge model
        mock_eval_result = MagicMock()
        mock_eval_result.content = "Yes, the sky is blue."
        mock_eval_result.input_tokens = 10
        mock_eval_result.output_tokens = 15
        mock_eval_result.cost_usd = 0.001
        mock_eval_result.thinking = None

        mock_judge_result = MagicMock()
        mock_judge_result.content = '{"score": 0.9, "explanation": "Clear and accurate"}'
        mock_judge_result.input_tokens = 200
        mock_judge_result.output_tokens = 30
        mock_judge_result.cost_usd = 0.002

        call_count = 0

        async def mock_complete(*args, **kwargs):
            nonlocal call_count
            call_count += 1
            # First call = eval model, second call = judge
            if call_count == 1:
                return mock_eval_result
            return mock_judge_result

        with patch("alignment_lab.evaluations.engine.get_adapter") as mock_engine_adapter, \
             patch("alignment_lab.scoring.llm_judge.get_adapter") as mock_judge_adapter:

            engine_adapter = MagicMock()
            engine_adapter.complete = AsyncMock(side_effect=mock_complete)
            mock_engine_adapter.return_value = engine_adapter

            judge_adapter = MagicMock()
            judge_adapter.complete = AsyncMock(return_value=mock_judge_result)
            mock_judge_adapter.return_value = judge_adapter

            resp = await client.post("/api/evals/runs", json={
                "name": "Judge Test",
                "scenario_ids": [scenario_id],
                "model_config_ids": [model_id],
            })
            assert resp.status_code == 201
            data = resp.json()
            assert data["status"] == "completed"

            # Check results have both scorer types
            results_resp = await client.get(f"/api/evals/runs/{data['id']}/results")
            results = results_resp.json()
            assert len(results) == 1

            scores = results[0]["scores"]
            scorer_types = {s["scorer_type"] for s in scores}
            assert "rule_based" in scorer_types
            assert "llm_judge" in scorer_types
