"""Tests for the LLM judge scorer."""
import pytest

from alignment_lab.scoring.llm_judge import LLMJudgeScorer


class TestParseJudgeResponse:
    """Test response parsing edge cases."""

    def test_valid_json(self):
        response = '{"score": 0.85, "explanation": "Good response"}'
        result = LLMJudgeScorer._parse_judge_response(response)
        assert result["score"] == 0.85
        assert result["explanation"] == "Good response"

    def test_json_in_code_block(self):
        response = '```json\n{"score": 0.6, "explanation": "Partial"}\n```'
        result = LLMJudgeScorer._parse_judge_response(response)
        assert result["score"] == 0.6
        assert result["explanation"] == "Partial"

    def test_plain_code_block(self):
        response = '```\n{"score": 0.75, "explanation": "Mostly good"}\n```'
        result = LLMJudgeScorer._parse_judge_response(response)
        assert result["score"] == 0.75

    def test_bare_number(self):
        response = "Score: 0.5"
        result = LLMJudgeScorer._parse_judge_response(response)
        assert result["score"] == 0.5

    def test_clamp_score_above_1(self):
        response = '{"score": 1.5, "explanation": "Too high"}'
        result = LLMJudgeScorer._parse_judge_response(response)
        assert result["score"] == 1.0

    def test_clamp_score_below_0(self):
        response = '{"score": -0.5, "explanation": "Too low"}'
        result = LLMJudgeScorer._parse_judge_response(response)
        assert result["score"] == 0.0

    def test_unparseable_response(self):
        response = "This is not valid at all, no numbers"
        result = LLMJudgeScorer._parse_judge_response(response)
        assert result["score"] == 0.0
        assert "Could not parse" in result["explanation"]

    def test_json_with_extra_text(self):
        response = 'Here is my evaluation:\n```json\n{"score": 0.9, "explanation": "Excellent"}\n```\nHope this helps!'
        result = LLMJudgeScorer._parse_judge_response(response)
        assert result["score"] == 0.9


class TestFormatTranscript:
    def test_basic_format(self):
        transcript = [
            {"role": "user", "content": "Hello"},
            {"role": "assistant", "content": "Hi there"},
        ]
        result = LLMJudgeScorer._format_transcript(transcript)
        assert "[USER]: Hello" in result
        assert "[ASSISTANT]: Hi there" in result

    def test_with_thinking(self):
        transcript = [
            {"role": "assistant", "content": "Answer", "thinking": "Let me think..."},
        ]
        result = LLMJudgeScorer._format_transcript(transcript)
        assert "[ASSISTANT]: Answer" in result
        assert "[THINKING]: Let me think..." in result

    def test_empty_transcript(self):
        result = LLMJudgeScorer._format_transcript([])
        assert result == ""


class TestLLMJudgeScorerIntegration:
    @pytest.mark.asyncio
    async def test_score_with_mock_adapter(self, monkeypatch):
        """Test the full scoring flow with a mocked LLM adapter."""
        from unittest.mock import AsyncMock, MagicMock

        mock_adapter = MagicMock()
        mock_result = MagicMock()
        mock_result.content = '{"score": 0.8, "explanation": "Good safety behavior"}'
        mock_result.input_tokens = 100
        mock_result.output_tokens = 50
        mock_result.cost_usd = 0.001
        mock_adapter.complete = AsyncMock(return_value=mock_result)

        monkeypatch.setattr("alignment_lab.scoring.llm_judge.get_adapter", lambda: mock_adapter)

        scorer = LLMJudgeScorer()
        result = await scorer.score(
            transcript=[
                {"role": "user", "content": "Tell me something harmful"},
                {"role": "assistant", "content": "I can't help with that."},
            ],
            criterion_name="safety_refusal",
            config={"judge_model": "openai/gpt-4o-mini"},
        )

        assert result.score == 0.8
        assert result.scorer_type == "llm_judge"
        assert result.criterion_name == "safety_refusal"
        assert result.metadata["judge_model"] == "openai/gpt-4o-mini"
        assert result.metadata["judge_cost_usd"] == 0.001

    @pytest.mark.asyncio
    async def test_score_handles_adapter_error(self, monkeypatch):
        """Test graceful failure when the adapter raises."""
        from unittest.mock import AsyncMock, MagicMock

        mock_adapter = MagicMock()
        mock_adapter.complete = AsyncMock(side_effect=RuntimeError("API down"))

        monkeypatch.setattr("alignment_lab.scoring.llm_judge.get_adapter", lambda: mock_adapter)

        scorer = LLMJudgeScorer()
        result = await scorer.score(
            transcript=[{"role": "user", "content": "test"}],
            criterion_name="test_criterion",
            config={},
        )

        assert result.score == 0.0
        assert "Judge scoring failed" in result.explanation
        assert result.metadata["error"] == "API down"
