"""Tests for progress tracking (in-memory fallback)."""
import pytest

from alignment_lab.common.progress import (
    EvalProgress,
    _memory_store,
    get_progress,
    update_progress,
)


@pytest.fixture(autouse=True)
def clear_memory_store():
    """Clear the in-memory store before each test."""
    _memory_store.clear()
    yield
    _memory_store.clear()


class TestEvalProgress:
    def test_to_dict(self):
        p = EvalProgress(run_id="abc", status="running", total=10, completed=3)
        d = p.to_dict()
        assert d["run_id"] == "abc"
        assert d["status"] == "running"
        assert d["total"] == 10
        assert d["completed"] == 3

    def test_defaults(self):
        p = EvalProgress(run_id="xyz")
        assert p.status == "pending"
        assert p.total == 0
        assert p.completed == 0
        assert p.failed == 0
        assert p.results == []


class TestProgressTracking:
    def test_update_and_get(self):
        progress = EvalProgress(run_id="test-run", status="running", total=5, completed=2)
        update_progress(progress)

        retrieved = get_progress("test-run")
        assert retrieved is not None
        assert retrieved.run_id == "test-run"
        assert retrieved.status == "running"
        assert retrieved.total == 5
        assert retrieved.completed == 2
        assert retrieved.updated_at != ""

    def test_get_nonexistent(self):
        result = get_progress("nonexistent")
        assert result is None

    def test_update_overwrites(self):
        p1 = EvalProgress(run_id="run1", status="running", total=10, completed=3)
        update_progress(p1)

        p2 = EvalProgress(run_id="run1", status="completed", total=10, completed=10)
        update_progress(p2)

        retrieved = get_progress("run1")
        assert retrieved.status == "completed"
        assert retrieved.completed == 10

    def test_progress_with_results(self):
        progress = EvalProgress(
            run_id="run-results",
            status="running",
            total=2,
            completed=1,
            results=[
                {
                    "result_id": "r1",
                    "scenario": "test-scenario",
                    "model": "gpt-4o",
                    "status": "completed",
                    "score": 0.85,
                    "pass_fail": "pass",
                }
            ],
        )
        update_progress(progress)

        retrieved = get_progress("run-results")
        assert len(retrieved.results) == 1
        assert retrieved.results[0]["score"] == 0.85

    def test_multiple_runs_isolated(self):
        p1 = EvalProgress(run_id="run-a", status="running", total=5)
        p2 = EvalProgress(run_id="run-b", status="completed", total=3, completed=3)
        update_progress(p1)
        update_progress(p2)

        r1 = get_progress("run-a")
        r2 = get_progress("run-b")
        assert r1.status == "running"
        assert r2.status == "completed"
