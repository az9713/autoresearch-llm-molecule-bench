#!/usr/bin/env python
"""
Generate a leaderboard from benchmark results.

Reads:   results/raw/*.jsonl
Writes:  results/summary.json
         results/leaderboard.md
         README.md (between leaderboard markers, if --update-readme is set)

Usage
-----
python generate_leaderboard.py
python generate_leaderboard.py --update-readme
python generate_leaderboard.py --results-dir path/to/results
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

from benchmark.challenges import get_all_challenges
from benchmark.config import LEADERBOARD_FILE, RESULTS_DIR, SUMMARY_FILE

# Markers in README.md between which the leaderboard is injected
_MARKER_START = "<!-- LEADERBOARD_START -->"
_MARKER_END = "<!-- LEADERBOARD_END -->"


# ---------------------------------------------------------------------------
# Load and aggregate results
# ---------------------------------------------------------------------------


def load_results(raw_dir: Path) -> list[dict]:
    """Load all JSONL records from results/raw/."""
    records = []
    for jsonl_file in sorted(raw_dir.glob("*.jsonl")):
        with jsonl_file.open(encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    try:
                        records.append(json.loads(line))
                    except json.JSONDecodeError:
                        pass
    return records


def aggregate(records: list[dict]) -> dict:
    """Aggregate records into per-(model, challenge) statistics.

    Returns a nested dict:
      {model_key: {challenge_id: {pass_rate, avg_score, num_trials, ...}}}
    """
    # Group by (model, challenge_id)
    groups: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for rec in records:
        key = (rec["model"], rec["challenge_id"])
        groups[key].append(rec)

    summary: dict[str, dict[str, dict]] = defaultdict(dict)
    for (model, challenge_id), recs in groups.items():
        scores = [r["score"]["score"] for r in recs]
        passes = [r["score"]["overall_pass"] for r in recs]
        summary[model][challenge_id] = {
            "num_trials": len(recs),
            "pass_count": sum(passes),
            "pass_rate": sum(passes) / len(passes),
            "avg_score": sum(scores) / len(scores),
            "min_score": min(scores),
            "max_score": max(scores),
        }
    return dict(summary)


# ---------------------------------------------------------------------------
# Leaderboard table rendering
# ---------------------------------------------------------------------------


def render_leaderboard(summary: dict) -> str:
    """Render a markdown leaderboard table from the aggregated summary."""
    challenges = get_all_challenges()
    challenge_ids = [c.id for c in challenges]
    challenge_names = {c.id: c.name for c in challenges}

    if not summary:
        return "_No results found. Run `python run_benchmark.py` first._\n"

    models = sorted(summary.keys())

    # Header
    col_headers = ["Model"] + [challenge_names.get(cid, cid) for cid in challenge_ids] + ["Overall"]
    sep = ["-" * max(len(h), 7) for h in col_headers]

    lines = [
        "| " + " | ".join(col_headers) + " |",
        "| " + " | ".join(sep) + " |",
    ]

    model_overall: dict[str, float] = {}

    for model in models:
        row_scores = []
        valid_scores = []
        for cid in challenge_ids:
            if cid in summary.get(model, {}):
                s = summary[model][cid]
                n = s["num_trials"]
                p = s["pass_count"]
                avg = s["avg_score"]
                cell = f"{p}/{n} ({avg:.2f})"
                valid_scores.append(avg)
            else:
                cell = "—"
            row_scores.append(cell)

        overall = sum(valid_scores) / len(valid_scores) if valid_scores else 0.0
        model_overall[model] = overall

        row = [f"`{model}`"] + row_scores + [f"**{overall:.2f}**"]
        lines.append("| " + " | ".join(row) + " |")

    # Sort by overall (descending) — rebuild table
    models_sorted = sorted(models, key=lambda m: model_overall[m], reverse=True)
    lines = [
        "| " + " | ".join(col_headers) + " |",
        "| " + " | ".join(sep) + " |",
    ]
    for model in models_sorted:
        row_scores = []
        valid_scores = []
        for cid in challenge_ids:
            if cid in summary.get(model, {}):
                s = summary[model][cid]
                n = s["num_trials"]
                p = s["pass_count"]
                avg = s["avg_score"]
                cell = f"{p}/{n} ({avg:.2f})"
                valid_scores.append(avg)
            else:
                cell = "—"
            row_scores.append(cell)
        overall = sum(valid_scores) / len(valid_scores) if valid_scores else 0.0
        row = [f"`{model}`"] + row_scores + [f"**{overall:.2f}**"]
        lines.append("| " + " | ".join(row) + " |")

    # Legend
    legend = (
        "\n_Cells show `passes/trials (avg score)`. "
        "Score: 0.25 valid SMILES + 0.15 connected + 0.50 constraints + 0.10 novelty._"
    )
    return "\n".join(lines) + "\n" + legend + "\n"


# ---------------------------------------------------------------------------
# README injection
# ---------------------------------------------------------------------------


def update_readme(leaderboard_md: str, readme_path: Path) -> None:
    """Inject the leaderboard table into README.md between marker comments."""
    if not readme_path.exists():
        print(f"  README not found at {readme_path} — skipping injection.")
        return

    content = readme_path.read_text(encoding="utf-8")
    if _MARKER_START not in content or _MARKER_END not in content:
        print(f"  Markers not found in README — add {_MARKER_START} and {_MARKER_END}.")
        return

    pattern = re.compile(
        re.escape(_MARKER_START) + r".*?" + re.escape(_MARKER_END),
        re.DOTALL,
    )
    replacement = f"{_MARKER_START}\n\n{leaderboard_md}\n{_MARKER_END}"
    new_content = pattern.sub(replacement, content)
    readme_path.write_text(new_content, encoding="utf-8")
    print(f"  README updated: {readme_path}")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate leaderboard from benchmark results.")
    parser.add_argument(
        "--results-dir",
        type=Path,
        default=RESULTS_DIR,
        help="Path to the results directory (default: results/).",
    )
    parser.add_argument(
        "--update-readme",
        action="store_true",
        help="Inject the leaderboard table into README.md.",
    )
    args = parser.parse_args()

    raw_dir = args.results_dir / "raw"
    if not raw_dir.exists():
        print(f"No results found at {raw_dir}. Run the benchmark first.")
        sys.exit(1)

    print(f"Loading results from {raw_dir}...")
    records = load_results(raw_dir)
    if not records:
        print("No records found. Run 'python run_benchmark.py' first.")
        sys.exit(1)
    print(f"  Loaded {len(records)} records.")

    summary = aggregate(records)
    print(f"  Aggregated: {len(summary)} models × multiple challenges.")

    # Write summary.json
    summary_path = args.results_dir / "summary.json"
    summary_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"  Summary written: {summary_path}")

    # Write leaderboard.md
    leaderboard_md = render_leaderboard(summary)
    leaderboard_path = args.results_dir / "leaderboard.md"
    leaderboard_path.write_text(leaderboard_md, encoding="utf-8")
    print(f"  Leaderboard written: {leaderboard_path}")

    if args.update_readme:
        readme_path = Path(__file__).parent / "README.md"
        update_readme(leaderboard_md, readme_path)

    print("\nDone. Leaderboard preview:\n")
    print(leaderboard_md)


if __name__ == "__main__":
    main()
