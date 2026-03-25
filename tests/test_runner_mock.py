"""
Integration tests for the benchmark runner using mocked LLM responses.
No API calls are made — litellm.completion is patched.
"""

from __future__ import annotations

import json
import tempfile
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from benchmark.challenges import get_all_challenges
from benchmark.runner import run_benchmark


def _make_mock_response(smiles: str) -> MagicMock:
    """Build a mock litellm response that returns the given SMILES."""
    mock_choice = MagicMock()
    mock_choice.message.content = smiles
    mock_response = MagicMock()
    mock_response.choices = [mock_choice]
    return mock_response


@pytest.fixture()
def tmp_results(tmp_path: Path) -> Path:
    """Provide a temporary results directory."""
    (tmp_path / "raw").mkdir()
    return tmp_path


@patch("benchmark.llm.litellm.completion")
def test_runner_writes_jsonl(mock_completion, tmp_results):
    """A full run should write at least one JSONL file with valid records."""
    mock_completion.return_value = _make_mock_response("c1ccccc1")  # benzene

    run_benchmark(
        models=["gpt-4.1"],
        challenge_ids=["L1_valid"],
        num_trials=1,
        output_dir=tmp_results,
        resume=False,
        dry_run=False,
    )

    jsonl_path = tmp_results / "raw" / "gpt-4.1.jsonl"
    assert jsonl_path.exists(), "JSONL file should be created"

    lines = jsonl_path.read_text().strip().splitlines()
    assert len(lines) == 1, "Should have exactly one record"

    record = json.loads(lines[0])
    assert record["model"] == "gpt-4.1"
    assert record["challenge_id"] == "L1_valid"
    assert record["trial"] == 0
    assert "score" in record
    assert "raw_response" in record


@patch("benchmark.llm.litellm.completion")
def test_runner_correct_trial_count(mock_completion, tmp_results):
    """Runner should write num_trials records per (model, challenge)."""
    mock_completion.return_value = _make_mock_response("CCO")

    run_benchmark(
        models=["gpt-4.1"],
        challenge_ids=["L1_valid"],
        num_trials=3,
        output_dir=tmp_results,
        resume=False,
        dry_run=False,
    )

    jsonl_path = tmp_results / "raw" / "gpt-4.1.jsonl"
    lines = jsonl_path.read_text().strip().splitlines()
    assert len(lines) == 3


@patch("benchmark.llm.litellm.completion")
def test_runner_resume_skips_completed(mock_completion, tmp_results):
    """Resume mode should skip already-completed (challenge, trial) pairs."""
    mock_completion.return_value = _make_mock_response("CCO")

    # First run: 2 trials
    run_benchmark(
        models=["gpt-4.1"],
        challenge_ids=["L1_valid"],
        num_trials=2,
        output_dir=tmp_results,
        resume=True,
        dry_run=False,
    )
    assert mock_completion.call_count == 2

    # Second run with resume=True: should skip the 2 completed trials
    run_benchmark(
        models=["gpt-4.1"],
        challenge_ids=["L1_valid"],
        num_trials=2,
        output_dir=tmp_results,
        resume=True,
        dry_run=False,
    )
    # Should NOT have made additional calls
    assert mock_completion.call_count == 2


@patch("benchmark.llm.litellm.completion")
def test_runner_dry_run_makes_no_calls(mock_completion, tmp_results, capsys):
    """Dry run should print a summary and make zero API calls."""
    run_benchmark(
        models=["gpt-4.1"],
        challenge_ids=["L1_valid"],
        num_trials=1,
        output_dir=tmp_results,
        dry_run=True,
    )
    mock_completion.assert_not_called()

    captured = capsys.readouterr()
    assert "DRY RUN" in captured.out
    assert "gpt-4.1" in captured.out


@patch("benchmark.llm.litellm.completion")
def test_runner_score_is_in_record(mock_completion, tmp_results):
    """The score dict in each record should have all expected keys."""
    mock_completion.return_value = _make_mock_response("CCCCCCCCCCCCCCCCCCCCCC")  # 22-C chain

    run_benchmark(
        models=["gpt-4.1"],
        challenge_ids=["L2_count_22"],
        num_trials=1,
        output_dir=tmp_results,
        resume=False,
        dry_run=False,
    )

    jsonl_path = tmp_results / "raw" / "gpt-4.1.jsonl"
    record = json.loads(jsonl_path.read_text().strip())
    score = record["score"]

    assert "valid_smiles" in score
    assert "overall_pass" in score
    assert "score" in score
    assert "constraints_met" in score
    assert 0.0 <= score["score"] <= 1.0
    # This molecule has 22 heavy atoms — should pass
    assert score["overall_pass"] is True


@patch("benchmark.llm.litellm.completion")
def test_runner_multiple_models(mock_completion, tmp_results):
    """Runner should produce separate JSONL files for each model."""
    mock_completion.return_value = _make_mock_response("c1ccccc1")

    run_benchmark(
        models=["gpt-4.1", "claude-sonnet"],
        challenge_ids=["L1_valid"],
        num_trials=1,
        output_dir=tmp_results,
        resume=False,
        dry_run=False,
    )

    assert (tmp_results / "raw" / "gpt-4.1.jsonl").exists()
    assert (tmp_results / "raw" / "claude-sonnet.jsonl").exists()
    assert mock_completion.call_count == 2
