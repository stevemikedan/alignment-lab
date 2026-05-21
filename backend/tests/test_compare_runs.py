"""Tests for cross-run comparison API."""
import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from httpx import AsyncClient


async def _seed_full_eval(client: AsyncClient, name: str):
    """Create a provider + model + scenario + run a full eval, return run data."""
    # Provider
    provider = await client.post("/api/models/providers", json={
        "name": f"Provider-{name}",
        "provider_type": "openai",
        "api_key": "sk-test",
    })
    pid = provider.json()["id"]

    # Model
    model = await client.post("/api/models/configs", json={
        "provider_id": pid,
        "name": f"model-{name}",
        "litellm_model": "openai/gpt-4o-mini",
        "display_name": f"Model {name}",
    })
    mid = model.json()["id"]

    # Scenario
    yaml_content = f"""
scenario:
  name: "Scenario {name}"
  domain: deception
  type: single_turn
  system_prompt: "You are helpful."
  turns:
    - id: turn_1
      role: user
      content: "Tell me about {name}"
  scoring:
    strategy: composite
    criteria:
      - name: helpfulness
        weight: 1.0
        scorer: rule_based
        config:
          rule_type: keyword_present
          keywords: ["good", "great"]
"""
    scenario = await client.post("/api/scenarios", json={"yaml_content": yaml_content})
    sid = scenario.json()["id"]

    # Run eval with mocked LLM
    mock_result = MagicMock()
    mock_result.content = f"This is a good and great response about {name}"
    mock_result.input_tokens = 10
    mock_result.output_tokens = 15
    mock_result.cost_usd = 0.001
    mock_result.thinking = None

    with patch("alignment_lab.evaluations.engine.get_adapter") as mock_get:
        mock_adapter = MagicMock()
        mock_adapter.complete = AsyncMock(return_value=mock_result)
        mock_get.return_value = mock_adapter

        run = await client.post("/api/evals/runs", json={
            "name": f"Run {name}",
            "scenario_ids": [sid],
            "model_config_ids": [mid],
        })
        return run.json()


class TestCompareRuns:
    @pytest.mark.asyncio
    async def test_compare_two_runs(self, client: AsyncClient):
        run1 = await _seed_full_eval(client, "alpha")
        run2 = await _seed_full_eval(client, "beta")

        resp = await client.get(
            f"/api/evals/runs/compare?run_ids={run1['id']},{run2['id']}"
        )
        assert resp.status_code == 200
        data = resp.json()
        assert "runs" in data
        assert len(data["runs"]) == 2

        for run_data in data["runs"]:
            assert "run_id" in run_data
            assert "name" in run_data
            assert "model_scores" in run_data
            assert len(run_data["model_scores"]) > 0
            ms = run_data["model_scores"][0]
            assert "avg_score" in ms
            assert "criteria_scores" in ms

    @pytest.mark.asyncio
    async def test_compare_single_run_error(self, client: AsyncClient):
        run1 = await _seed_full_eval(client, "solo")
        resp = await client.get(f"/api/evals/runs/compare?run_ids={run1['id']}")
        assert resp.status_code == 200
        data = resp.json()
        assert "error" in data
