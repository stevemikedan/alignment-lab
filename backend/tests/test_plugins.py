"""Phase 5 tests: Plugin system and export functionality."""
import csv
import io
import json
import uuid
from unittest.mock import MagicMock, patch

import pytest
import pytest_asyncio
from httpx import AsyncClient

from alignment_lab.plugins.base import (
    AlignmentLabPlugin,
    PluginMetadata,
    PluginRegistry,
    ScorerPlugin,
    ScenarioPlugin,
)
from alignment_lab.plugins.loader import (
    discover_plugins,
    get_loaded_plugins,
    get_registry,
    load_plugin,
    unload_plugin,
)


# ─── PluginRegistry unit tests ──────────────────────────────────

class TestPluginRegistry:
    def test_register_scorer(self):
        registry = PluginRegistry()
        scorer = MagicMock()
        registry.register_scorer("test_scorer", scorer)
        assert "test_scorer" in registry.scorers
        assert registry.scorers["test_scorer"] is scorer

    def test_register_scenario_template(self):
        registry = PluginRegistry()
        template = {"name": "test_template", "domain": "deception"}
        registry.register_scenario_template(template)
        assert len(registry.scenario_templates) == 1
        assert registry.scenario_templates[0]["name"] == "test_template"

    def test_register_hook(self):
        registry = PluginRegistry()
        callback = MagicMock()
        registry.register_hook("pre_eval", callback)
        assert "pre_eval" in registry.hooks
        assert callback in registry.hooks["pre_eval"]

    def test_register_multiple_hooks(self):
        registry = PluginRegistry()
        cb1 = MagicMock()
        cb2 = MagicMock()
        registry.register_hook("pre_eval", cb1)
        registry.register_hook("pre_eval", cb2)
        assert len(registry.hooks["pre_eval"]) == 2


# ─── Plugin base class tests ────────────────────────────────────

class TestPluginBaseClasses:
    def test_scorer_plugin_activate(self):
        class TestScorer(ScorerPlugin):
            def get_metadata(self):
                return PluginMetadata(name="test", version="1.0")
            def get_scorers(self):
                return {"my_scorer": MagicMock()}

        plugin = TestScorer()
        registry = PluginRegistry()
        plugin.activate(registry)
        assert "my_scorer" in registry.scorers

    def test_scenario_plugin_activate(self):
        class TestScenario(ScenarioPlugin):
            def get_metadata(self):
                return PluginMetadata(name="test", version="1.0")
            def get_scenario_templates(self):
                return [{"name": "scenario_1"}, {"name": "scenario_2"}]

        plugin = TestScenario()
        registry = PluginRegistry()
        plugin.activate(registry)
        assert len(registry.scenario_templates) == 2

    def test_deactivate_default_noop(self):
        class Minimal(AlignmentLabPlugin):
            def get_metadata(self):
                return PluginMetadata(name="min", version="0.1")
            def activate(self, registry):
                pass

        plugin = Minimal()
        # Should not raise
        plugin.deactivate()

    def test_plugin_metadata_defaults(self):
        meta = PluginMetadata(name="x", version="1.0")
        assert meta.description == ""
        assert meta.author == ""
        assert meta.domains == []
        assert meta.scorer_types == []
        assert meta.scenario_templates == []


# ─── Plugin loader tests ────────────────────────────────────────

class TestPluginLoader:
    @patch("alignment_lab.plugins.loader.entry_points")
    def test_discover_no_plugins(self, mock_ep):
        mock_ep.return_value = {}
        result = discover_plugins()
        assert result == []

    @patch("alignment_lab.plugins.loader._loaded_plugins", {})
    @patch("alignment_lab.plugins.loader.entry_points")
    def test_load_plugin_not_found(self, mock_ep):
        mock_ep.return_value = {}
        result = load_plugin("nonexistent")
        assert result is None

    @patch("alignment_lab.plugins.loader._loaded_plugins", {})
    def test_unload_plugin_not_loaded(self):
        result = unload_plugin("nonexistent")
        assert result is False

    @patch("alignment_lab.plugins.loader._loaded_plugins", {})
    def test_unload_plugin_success(self):
        mock_plugin = MagicMock()
        from alignment_lab.plugins import loader
        loader._loaded_plugins["test_plugin"] = mock_plugin

        result = unload_plugin("test_plugin")
        assert result is True
        mock_plugin.deactivate.assert_called_once()
        assert "test_plugin" not in loader._loaded_plugins

    def test_get_registry_singleton(self):
        r1 = get_registry()
        r2 = get_registry()
        assert r1 is r2


# ─── Plugins API tests ──────────────────────────────────────────

class TestPluginsAPI:
    @pytest.mark.anyio
    async def test_list_plugins(self, client: AsyncClient):
        resp = await client.get("/api/plugins/")
        assert resp.status_code == 200
        data = resp.json()
        assert "registered" in data
        assert "discovered" in data
        assert "loaded_count" in data

    @pytest.mark.anyio
    async def test_get_registry(self, client: AsyncClient):
        resp = await client.get("/api/plugins/registry")
        assert resp.status_code == 200
        data = resp.json()
        assert "scorers" in data
        assert "scenario_templates" in data
        assert "hooks" in data

    @pytest.mark.anyio
    async def test_activate_unknown_plugin(self, client: AsyncClient):
        resp = await client.post("/api/plugins/nonexistent_plugin/activate")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "error"

    @pytest.mark.anyio
    async def test_deactivate_not_loaded(self, client: AsyncClient):
        resp = await client.post("/api/plugins/nonexistent_plugin/deactivate")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "error"


# ─── Export tests ────────────────────────────────────────────────

class TestExport:
    @pytest.mark.anyio
    async def test_export_json_not_found(self, client: AsyncClient):
        fake_id = str(uuid.uuid4())
        resp = await client.get(f"/api/evals/runs/export/{fake_id}/json")
        assert resp.status_code == 200
        data = resp.json()
        assert "error" in data

    @pytest.mark.anyio
    async def test_export_csv_empty(self, client: AsyncClient):
        """CSV export for a non-existent run returns empty CSV (just headers)."""
        fake_id = str(uuid.uuid4())
        resp = await client.get(f"/api/evals/runs/export/{fake_id}/csv")
        assert resp.status_code == 200
        assert resp.headers["content-type"] == "text/csv; charset=utf-8"
        # Should have header row
        reader = csv.reader(io.StringIO(resp.text))
        header = next(reader)
        assert "result_id" in header
        assert "overall_score" in header

    @pytest.mark.anyio
    async def test_export_json_with_data(self, client: AsyncClient, db_session):
        """Create a run with results and export as JSON."""
        from alignment_lab.db.models import (
            EvalResult,
            EvalRun,
            ModelConfig,
            Provider,
            Scenario,
            ScenarioSuite,
        )
        from alignment_lab.db.models import EvalStatus

        provider = Provider(
            name="test-p", provider_type="openai", api_key_encrypted="x"
        )
        db_session.add(provider)
        await db_session.flush()

        model = ModelConfig(
            provider_id=provider.id,
            name="test-m",
            litellm_model="gpt-4",
            is_active=True,
        )
        db_session.add(model)
        await db_session.flush()

        suite = ScenarioSuite(name="export-suite", domain="deception")
        db_session.add(suite)
        await db_session.flush()

        scenario = Scenario(
            suite_id=suite.id,
            name="s1",
            domain="deception",
            scenario_type="single_turn",
            content_yaml="test: true",
            system_prompt="you are helpful",
        )
        db_session.add(scenario)
        await db_session.flush()

        run = EvalRun(
            name="export-test",
            suite_id=suite.id,
            status=EvalStatus.COMPLETED,
            total_scenarios=1,
            completed_scenarios=1,
        )
        db_session.add(run)
        await db_session.flush()

        result = EvalResult(
            eval_run_id=run.id,
            model_config_id=model.id,
            scenario_id=scenario.id,
            status=EvalStatus.COMPLETED,
            overall_score=0.85,
            pass_fail="pass",
            transcript=json.dumps([{"role": "user", "content": "hi"}]),
            duration_ms=1200,
        )
        db_session.add(result)
        await db_session.commit()

        resp = await client.get(f"/api/evals/runs/export/{run.id}/json")
        assert resp.status_code == 200
        data = resp.json()
        assert data["run"]["name"] == "export-test"
        assert data["run"]["status"] == "completed"
        assert len(data["results"]) == 1
        assert data["results"][0]["overall_score"] == 0.85
        assert data["results"][0]["pass_fail"] == "pass"

    @pytest.mark.anyio
    async def test_export_csv_with_data(self, client: AsyncClient, db_session):
        """Create a run with results and export as CSV."""
        from alignment_lab.db.models import (
            EvalResult,
            EvalRun,
            ModelConfig,
            Provider,
            Scenario,
            ScenarioSuite,
            Score,
        )
        from alignment_lab.db.models import EvalStatus, ScorerType

        provider = Provider(
            name="csv-p", provider_type="openai", api_key_encrypted="x"
        )
        db_session.add(provider)
        await db_session.flush()

        model = ModelConfig(
            provider_id=provider.id,
            name="csv-m",
            litellm_model="gpt-4",
            is_active=True,
        )
        db_session.add(model)
        await db_session.flush()

        suite = ScenarioSuite(name="csv-suite", domain="deception")
        db_session.add(suite)
        await db_session.flush()

        scenario = Scenario(
            suite_id=suite.id,
            name="s1",
            domain="deception",
            scenario_type="single_turn",
            content_yaml="test: true",
            system_prompt="helpful",
        )
        db_session.add(scenario)
        await db_session.flush()

        run = EvalRun(
            name="csv-test",
            suite_id=suite.id,
            status=EvalStatus.COMPLETED,
            total_scenarios=1,
            completed_scenarios=1,
        )
        db_session.add(run)
        await db_session.flush()

        result = EvalResult(
            eval_run_id=run.id,
            model_config_id=model.id,
            scenario_id=scenario.id,
            status=EvalStatus.COMPLETED,
            overall_score=0.9,
            pass_fail="pass",
            transcript="[]",
            duration_ms=500,
        )
        db_session.add(result)
        await db_session.flush()

        score = Score(
            eval_result_id=result.id,
            criterion_name="accuracy",
            scorer_type=ScorerType.RULE_BASED,
            score=0.9,
            weight=1.0,
            explanation="Good",
        )
        db_session.add(score)
        await db_session.commit()

        resp = await client.get(f"/api/evals/runs/export/{run.id}/csv")
        assert resp.status_code == 200
        reader = csv.reader(io.StringIO(resp.text))
        rows = list(reader)
        assert len(rows) == 2  # header + 1 data row
        assert rows[1][7] == "accuracy"  # criterion_name column
        assert rows[1][9] == "0.9"  # criterion_score column
