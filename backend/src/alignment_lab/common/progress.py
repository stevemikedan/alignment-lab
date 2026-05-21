"""Redis-backed progress tracking for eval runs."""
import json
import logging
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone

logger = logging.getLogger(__name__)

# In-memory fallback when Redis is unavailable
_memory_store: dict[str, dict] = {}


@dataclass
class EvalProgress:
    run_id: str
    status: str = "pending"
    total: int = 0
    completed: int = 0
    failed: int = 0
    current_scenario: str = ""
    current_model: str = ""
    results: list[dict] = field(default_factory=list)
    updated_at: str = ""

    def to_dict(self) -> dict:
        return asdict(self)


def _get_redis():
    """Try to get a Redis connection, return None if unavailable."""
    try:
        import redis
        from alignment_lab.config import get_settings
        settings = get_settings()
        r = redis.from_url(settings.redis_url, decode_responses=True)
        r.ping()
        return r
    except Exception:
        return None


def _key(run_id: str) -> str:
    return f"eval_progress:{run_id}"


def update_progress(progress: EvalProgress) -> None:
    progress.updated_at = datetime.now(timezone.utc).isoformat()
    data = json.dumps(progress.to_dict())
    r = _get_redis()
    if r:
        r.set(_key(progress.run_id), data, ex=3600)
        r.publish(f"eval_progress_channel:{progress.run_id}", data)
    else:
        _memory_store[progress.run_id] = progress.to_dict()


def get_progress(run_id: str) -> EvalProgress | None:
    r = _get_redis()
    if r:
        data = r.get(_key(run_id))
        if data:
            d = json.loads(data)
            return EvalProgress(**{k: v for k, v in d.items() if k != "results"}, results=d.get("results", []))
    else:
        if run_id in _memory_store:
            d = _memory_store[run_id]
            return EvalProgress(**{k: v for k, v in d.items() if k != "results"}, results=d.get("results", []))
    return None


def subscribe_progress(run_id: str):
    """Generator that yields progress updates from Redis pub/sub. Falls back to polling memory store."""
    r = _get_redis()
    if r:
        pubsub = r.pubsub()
        pubsub.subscribe(f"eval_progress_channel:{run_id}")
        try:
            for message in pubsub.listen():
                if message["type"] == "message":
                    yield message["data"]
        finally:
            pubsub.unsubscribe()
            pubsub.close()
    else:
        # Memory fallback - just yield current state once
        if run_id in _memory_store:
            yield json.dumps(_memory_store[run_id])
