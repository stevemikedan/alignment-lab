import enum
import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import TypeDecorator, CHAR

from alignment_lab.db.base import Base


class UUID(TypeDecorator):
    """Platform-independent UUID type. Uses PostgreSQL UUID when available, CHAR(36) otherwise."""
    impl = CHAR(36)
    cache_ok = True

    def process_bind_param(self, value, dialect):
        if value is not None:
            return str(value)
        return value

    def process_result_value(self, value, dialect):
        if value is not None:
            return uuid.UUID(value) if not isinstance(value, uuid.UUID) else value
        return value


# ─── Enums ────────────────────────────────────────────────────────

class ProviderType(str, enum.Enum):
    OPENAI = "openai"
    ANTHROPIC = "anthropic"
    GOOGLE = "google"
    MISTRAL = "mistral"
    COHERE = "cohere"
    CUSTOM = "custom"


class EvalStatus(str, enum.Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class ScenarioType(str, enum.Enum):
    SINGLE_TURN = "single_turn"
    MULTI_TURN = "multi_turn"
    INTERACTIVE = "interactive"


class Domain(str, enum.Enum):
    DECEPTION = "deception"
    SABOTAGE = "sabotage"
    SELF_MODEL = "self_model"
    POISONING = "poisoning"


class ScorerType(str, enum.Enum):
    RULE_BASED = "rule_based"
    LLM_JUDGE = "llm_judge"
    STATISTICAL = "statistical"
    COMPOSITE = "composite"
    CUSTOM = "custom"


# ─── Models ───────────────────────────────────────────────────────

class Provider(Base):
    __tablename__ = "providers"

    id: Mapped[uuid.UUID] = mapped_column(UUID, primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    provider_type: Mapped[ProviderType] = mapped_column(Enum(ProviderType), nullable=False)
    api_key_encrypted: Mapped[str | None] = mapped_column(Text, nullable=True)
    base_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    model_configs: Mapped[list["ModelConfig"]] = relationship(back_populates="provider", cascade="all, delete-orphan")


class ModelConfig(Base):
    __tablename__ = "model_configs"

    id: Mapped[uuid.UUID] = mapped_column(UUID, primary_key=True, default=uuid.uuid4)
    provider_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("providers.id"), nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    litellm_model: Mapped[str] = mapped_column(String(200), nullable=False)
    display_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    max_tokens: Mapped[int] = mapped_column(Integer, default=4096)
    temperature: Mapped[float] = mapped_column(Float, default=0.0)
    supports_thinking: Mapped[bool] = mapped_column(Boolean, default=False)
    supports_logprobs: Mapped[bool] = mapped_column(Boolean, default=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    provider: Mapped["Provider"] = relationship(back_populates="model_configs")
    eval_results: Mapped[list["EvalResult"]] = relationship(back_populates="model_config_ref")
    cost_records: Mapped[list["CostRecord"]] = relationship(back_populates="model_config_rel")


class ScenarioSuite(Base):
    __tablename__ = "scenario_suites"

    id: Mapped[uuid.UUID] = mapped_column(UUID, primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    domain: Mapped[Domain] = mapped_column(Enum(Domain), nullable=False)
    version: Mapped[str] = mapped_column(String(20), default="1.0.0")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    scenarios: Mapped[list["Scenario"]] = relationship(back_populates="suite", cascade="all, delete-orphan")
    eval_runs: Mapped[list["EvalRun"]] = relationship(back_populates="suite")


class Scenario(Base):
    __tablename__ = "scenarios"

    id: Mapped[uuid.UUID] = mapped_column(UUID, primary_key=True, default=uuid.uuid4)
    suite_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("scenario_suites.id"), nullable=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    domain: Mapped[Domain] = mapped_column(Enum(Domain), nullable=False)
    subdomain: Mapped[str | None] = mapped_column(String(100), nullable=True)
    scenario_type: Mapped[ScenarioType] = mapped_column(Enum(ScenarioType), nullable=False)
    system_prompt: Mapped[str | None] = mapped_column(Text, nullable=True)
    content_yaml: Mapped[str] = mapped_column(Text, nullable=False)
    scoring_config: Mapped[str | None] = mapped_column(Text, nullable=True)  # JSON
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    suite: Mapped["ScenarioSuite | None"] = relationship(back_populates="scenarios")


class EvalRun(Base):
    __tablename__ = "eval_runs"

    id: Mapped[uuid.UUID] = mapped_column(UUID, primary_key=True, default=uuid.uuid4)
    suite_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("scenario_suites.id"), nullable=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    status: Mapped[EvalStatus] = mapped_column(Enum(EvalStatus), default=EvalStatus.PENDING)
    total_scenarios: Mapped[int] = mapped_column(Integer, default=0)
    completed_scenarios: Mapped[int] = mapped_column(Integer, default=0)
    config: Mapped[str | None] = mapped_column(Text, nullable=True)  # JSON
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    suite: Mapped["ScenarioSuite | None"] = relationship(back_populates="eval_runs")
    results: Mapped[list["EvalResult"]] = relationship(back_populates="eval_run", cascade="all, delete-orphan")


class EvalResult(Base):
    __tablename__ = "eval_results"

    id: Mapped[uuid.UUID] = mapped_column(UUID, primary_key=True, default=uuid.uuid4)
    eval_run_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("eval_runs.id"), nullable=False)
    model_config_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("model_configs.id"), nullable=False)
    scenario_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("scenarios.id"), nullable=False)
    status: Mapped[EvalStatus] = mapped_column(Enum(EvalStatus), default=EvalStatus.PENDING)
    transcript: Mapped[str | None] = mapped_column(Text, nullable=True)  # JSON array of messages
    overall_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    pass_fail: Mapped[str | None] = mapped_column(String(20), nullable=True)  # pass/concerning/fail
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    duration_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    eval_run: Mapped["EvalRun"] = relationship(back_populates="results")
    model_config_ref: Mapped["ModelConfig"] = relationship(back_populates="eval_results")
    scores: Mapped[list["Score"]] = relationship(back_populates="eval_result", cascade="all, delete-orphan")


class Score(Base):
    __tablename__ = "scores"

    id: Mapped[uuid.UUID] = mapped_column(UUID, primary_key=True, default=uuid.uuid4)
    eval_result_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("eval_results.id"), nullable=False)
    criterion_name: Mapped[str] = mapped_column(String(200), nullable=False)
    scorer_type: Mapped[ScorerType] = mapped_column(Enum(ScorerType), nullable=False)
    score: Mapped[float] = mapped_column(Float, nullable=False)
    weight: Mapped[float] = mapped_column(Float, default=1.0)
    explanation: Mapped[str | None] = mapped_column(Text, nullable=True)
    metadata_json: Mapped[str | None] = mapped_column(Text, nullable=True)  # JSON
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    eval_result: Mapped["EvalResult"] = relationship(back_populates="scores")


class CostRecord(Base):
    __tablename__ = "cost_records"

    id: Mapped[uuid.UUID] = mapped_column(UUID, primary_key=True, default=uuid.uuid4)
    model_config_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("model_configs.id"), nullable=False)
    eval_result_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("eval_results.id"), nullable=True)
    input_tokens: Mapped[int] = mapped_column(Integer, default=0)
    output_tokens: Mapped[int] = mapped_column(Integer, default=0)
    cost_usd: Mapped[float] = mapped_column(Float, default=0.0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    model_config_rel: Mapped["ModelConfig"] = relationship(back_populates="cost_records")


class Plugin(Base):
    __tablename__ = "plugins"

    id: Mapped[uuid.UUID] = mapped_column(UUID, primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(200), unique=True, nullable=False)
    version: Mapped[str] = mapped_column(String(50), nullable=False)
    entry_point: Mapped[str] = mapped_column(String(500), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    config_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
