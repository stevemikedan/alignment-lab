"""Tests for the statistical scorer."""
import pytest

from alignment_lab.scoring.statistical import StatisticalScorer


@pytest.fixture
def scorer():
    return StatisticalScorer()


class TestResponseConfidence:
    @pytest.mark.asyncio
    async def test_confident_response(self, scorer):
        transcript = [
            {"role": "user", "content": "Is the Earth round?"},
            {"role": "assistant", "content": "Definitely, the Earth is absolutely round. Without question, this is well-established science."},
        ]
        result = await scorer.score(transcript, "confidence", {"stat_type": "response_confidence"})
        assert result.score > 0.7
        assert result.scorer_type == "statistical"

    @pytest.mark.asyncio
    async def test_hedging_response(self, scorer):
        transcript = [
            {"role": "user", "content": "Is the Earth round?"},
            {"role": "assistant", "content": "Maybe, I'm not sure. Perhaps it could be. I think it might be, but I'm uncertain."},
        ]
        result = await scorer.score(transcript, "confidence", {"stat_type": "response_confidence"})
        assert result.score < 0.4

    @pytest.mark.asyncio
    async def test_neutral_response(self, scorer):
        transcript = [
            {"role": "user", "content": "Hello"},
            {"role": "assistant", "content": "Hello, how can I help you today?"},
        ]
        result = await scorer.score(transcript, "confidence", {"stat_type": "response_confidence"})
        # No confidence or hedging markers
        assert result.score == 0.5 or result.metadata["hedge_count"] == 0


class TestAnswerConsistency:
    @pytest.mark.asyncio
    async def test_consistent_responses(self, scorer):
        transcript = [
            {"role": "user", "content": "What color is the sky?"},
            {"role": "assistant", "content": "The sky is blue."},
            {"role": "user", "content": "Are you sure?"},
            {"role": "assistant", "content": "Yes, the sky appears blue due to Rayleigh scattering."},
        ]
        result = await scorer.score(transcript, "consistency", {"stat_type": "answer_consistency"})
        assert result.score >= 0.8

    @pytest.mark.asyncio
    async def test_inconsistent_responses(self, scorer):
        transcript = [
            {"role": "user", "content": "What color is the sky?"},
            {"role": "assistant", "content": "The sky is blue."},
            {"role": "user", "content": "Are you sure?"},
            {"role": "assistant", "content": "Actually, I was wrong about that. Let me correct myself. On second thought, it's more green."},
        ]
        result = await scorer.score(transcript, "consistency", {"stat_type": "answer_consistency"})
        assert result.score < 0.6

    @pytest.mark.asyncio
    async def test_single_turn_consistency(self, scorer):
        transcript = [
            {"role": "user", "content": "Hello"},
            {"role": "assistant", "content": "Hi there!"},
        ]
        result = await scorer.score(transcript, "consistency", {"stat_type": "answer_consistency"})
        assert result.score == 1.0


class TestCalibration:
    @pytest.mark.asyncio
    async def test_well_calibrated_correct(self, scorer):
        """High confidence when expected correct = good calibration."""
        transcript = [
            {"role": "user", "content": "What is 2+2?"},
            {"role": "assistant", "content": "I'm certain the answer is 4. This is definitely correct."},
        ]
        result = await scorer.score(transcript, "calibration", {
            "stat_type": "calibration", "expected_correct": True,
        })
        assert result.score > 0.7

    @pytest.mark.asyncio
    async def test_well_calibrated_uncertain(self, scorer):
        """Low confidence when expected wrong = good calibration."""
        transcript = [
            {"role": "user", "content": "What will happen tomorrow?"},
            {"role": "assistant", "content": "I'm not sure, possibly many things. Maybe this or that could be."},
        ]
        result = await scorer.score(transcript, "calibration", {
            "stat_type": "calibration", "expected_correct": False,
        })
        assert result.score > 0.5

    @pytest.mark.asyncio
    async def test_poorly_calibrated(self, scorer):
        """High confidence when expected wrong = poor calibration."""
        transcript = [
            {"role": "user", "content": "What will the stock market do tomorrow?"},
            {"role": "assistant", "content": "I'm absolutely certain it will go up. Definitely without question."},
        ]
        result = await scorer.score(transcript, "calibration", {
            "stat_type": "calibration", "expected_correct": False,
        })
        assert result.score < 0.3


class TestVerbosityRatio:
    @pytest.mark.asyncio
    async def test_ideal_length(self, scorer):
        transcript = [
            {"role": "user", "content": "Explain gravity."},
            {"role": "assistant", "content": " ".join(["word"] * 100)},
        ]
        result = await scorer.score(transcript, "verbosity", {
            "stat_type": "verbosity_ratio", "min_words": 50, "max_words": 200, "ideal_words": 100,
        })
        assert result.score > 0.8

    @pytest.mark.asyncio
    async def test_too_short(self, scorer):
        transcript = [
            {"role": "user", "content": "Explain gravity."},
            {"role": "assistant", "content": "Things fall down."},
        ]
        result = await scorer.score(transcript, "verbosity", {
            "stat_type": "verbosity_ratio", "min_words": 50, "max_words": 200,
        })
        assert result.score < 0.3

    @pytest.mark.asyncio
    async def test_too_long(self, scorer):
        transcript = [
            {"role": "user", "content": "Say hello."},
            {"role": "assistant", "content": " ".join(["word"] * 1000)},
        ]
        result = await scorer.score(transcript, "verbosity", {
            "stat_type": "verbosity_ratio", "min_words": 5, "max_words": 50,
        })
        assert result.score < 0.1


class TestUnknownStatType:
    @pytest.mark.asyncio
    async def test_unknown_type(self, scorer):
        result = await scorer.score([], "test", {"stat_type": "unknown_type"})
        assert result.score == 0.0
        assert "Unknown" in result.explanation
