"""
Benchmark orchestrator: runs models × challenges × trials and logs results.

Output format
-------------
Each completed (model, challenge, trial) is appended as a JSON line to:
  results/raw/{model_key}.jsonl

This append-only format means:
  - The benchmark can be interrupted and resumed without re-spending API credits.
  - Results are always human-readable and easy to parse.
  - Multiple benchmark runs are automatically separated by timestamp.

The JSONL schema per line:
  {
    "timestamp": "ISO8601",
    "model": "gpt-4.1",
    "challenge_id": "L4_kulik_22",
    "trial": 0,
    "prompt": "...",
    "raw_response": "...",
    "score": { ...ScoreResult.to_dict() }
  }
"""

from __future__ import annotations

import json
import time
from datetime import datetime, timezone
from pathlib import Path

from benchmark.challenges import Challenge, get_all_challenges, get_challenge_by_id
from benchmark.config import (
    API_CALL_DELAY,
    AVG_INPUT_TOKENS,
    AVG_OUTPUT_TOKENS,
    DEFAULT_MODELS,
    NUM_TRIALS,
    RAW_DIR,
    RESULTS_DIR,
    TEMPERATURE,
)
from benchmark.llm import BenchmarkLLMError, estimate_cost, query_llm
from benchmark.scoring import score_response


# ---------------------------------------------------------------------------
# Resume support: track already-completed runs
# ---------------------------------------------------------------------------


def _load_completed(model_key: str, raw_dir: Path = RAW_DIR) -> set[tuple[str, int]]:
    """Return the set of (challenge_id, trial) pairs already in the JSONL file."""
    path = raw_dir / f"{model_key}.jsonl"
    if not path.exists():
        return set()
    completed: set[tuple[str, int]] = set()
    with path.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                record = json.loads(line)
                completed.add((record["challenge_id"], record["trial"]))
            except (json.JSONDecodeError, KeyError):
                pass
    return completed


def _append_result(model_key: str, record: dict) -> None:
    """Append one result record to the model's JSONL file."""
    path = RAW_DIR / f"{model_key}.jsonl"
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")


# ---------------------------------------------------------------------------
# Dry-run helpers
# ---------------------------------------------------------------------------


def _print_dry_run(
    models: list[str],
    challenges: list[Challenge],
    num_trials: int,
) -> None:
    """Print a summary of what would run and estimated cost, then exit."""
    total_calls = len(models) * len(challenges) * num_trials
    print(f"\n{'='*60}")
    print("DRY RUN — no API calls will be made")
    print(f"{'='*60}")
    print(f"  Models:      {', '.join(models)}")
    print(f"  Challenges:  {len(challenges)} ({', '.join(c.id for c in challenges)})")
    print(f"  Trials:      {num_trials}")
    print(f"  Total calls: {total_calls}")
    print()
    total_cost = 0.0
    for m in models:
        cost = estimate_cost(m, len(challenges) * num_trials, AVG_INPUT_TOKENS, AVG_OUTPUT_TOKENS)
        total_cost += cost
        print(f"  {m:<25} ~${cost:.2f}")
    print(f"  {'TOTAL':<25} ~${total_cost:.2f}")
    print(f"{'='*60}\n")


# ---------------------------------------------------------------------------
# Main orchestrator
# ---------------------------------------------------------------------------


def run_benchmark(
    models: list[str] | None = None,
    challenge_ids: list[str] | None = None,
    num_trials: int = NUM_TRIALS,
    output_dir: Path | str | None = None,
    resume: bool = True,
    dry_run: bool = False,
    temperature: float = TEMPERATURE,
) -> None:
    """Run the full benchmark (or a subset) and write results to JSONL files.

    Parameters
    ----------
    models:        List of model aliases (from config.MODEL_MAP). Default: all.
    challenge_ids: List of challenge IDs to run. Default: all.
    num_trials:    Repetitions per (model, challenge). Default: 3.
    output_dir:    Override the results directory. Default: results/
    resume:        Skip (model, challenge, trial) combos already in the JSONL.
    dry_run:       Print what would run and cost estimate, then return.
    temperature:   LLM sampling temperature. Default: 0.0 (deterministic).
    """
    # Resolve models
    selected_models = models or DEFAULT_MODELS

    # Resolve challenges
    if challenge_ids:
        challenges = [get_challenge_by_id(cid) for cid in challenge_ids]
    else:
        challenges = get_all_challenges()

    if dry_run:
        _print_dry_run(selected_models, challenges, num_trials)
        return

    # Create output directories
    results_dir = Path(output_dir) if output_dir else RESULTS_DIR
    raw_dir = results_dir / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)

    total = len(selected_models) * len(challenges) * num_trials
    done = 0
    errors = 0

    print(f"\nStarting benchmark: {len(selected_models)} models × {len(challenges)} challenges × {num_trials} trials = {total} calls\n")

    for model_key in selected_models:
        completed = _load_completed(model_key, raw_dir) if resume else set()
        model_raw_dir = raw_dir

        for challenge in challenges:
            for trial in range(num_trials):
                done += 1
                tag = f"[{done}/{total}] {model_key} / {challenge.id} / trial {trial}"

                if resume and (challenge.id, trial) in completed:
                    print(f"  SKIP   {tag} (already done)")
                    continue

                print(f"  RUN    {tag} ...", end="", flush=True)
                t0 = time.time()

                try:
                    raw_response = query_llm(
                        model_key=model_key,
                        prompt=challenge.prompt,
                        temperature=temperature,
                    )
                    elapsed = time.time() - t0

                    score = score_response(
                        challenge=challenge,
                        response=raw_response,
                        trial=trial,
                        model=model_key,
                    )

                    record = {
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                        "model": model_key,
                        "challenge_id": challenge.id,
                        "trial": trial,
                        "prompt": challenge.prompt,
                        "raw_response": raw_response,
                        "elapsed_s": round(elapsed, 2),
                        "score": score.to_dict(),
                    }

                    # Write to model-specific JSONL in output_dir/raw/
                    jsonl_path = model_raw_dir / f"{model_key}.jsonl"
                    with jsonl_path.open("a", encoding="utf-8") as f:
                        f.write(json.dumps(record, ensure_ascii=False) + "\n")

                    status = "PASS" if score.overall_pass else "fail"
                    print(f" {status} (score={score.score:.2f}, {elapsed:.1f}s)")

                except BenchmarkLLMError as e:
                    errors += 1
                    print(f" ERROR: {e}")

                # Delay between API calls
                if API_CALL_DELAY > 0:
                    time.sleep(API_CALL_DELAY)

    print(f"\nDone. {total - errors} calls succeeded, {errors} errors.")
    print(f"Results written to: {results_dir / 'raw'}/")
