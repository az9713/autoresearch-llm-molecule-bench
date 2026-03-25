#!/usr/bin/env python
"""
LLM Molecule Benchmark — entry point.

Usage examples
--------------
# Full benchmark (all models, all challenges, 3 trials)
python run_benchmark.py

# Dry run: see what would run and estimated cost without spending money
python run_benchmark.py --dry-run

# Single model, single challenge
python run_benchmark.py --models gpt-4.1 --challenges L1_valid

# Multiple models, specific challenges, 1 trial
python run_benchmark.py --models gpt-4.1 claude-sonnet --challenges L4_kulik_22 L3_n2_count_22 --trials 1

# List available models and challenges
python run_benchmark.py --list

# Resume a previous interrupted run (default: enabled)
python run_benchmark.py --no-resume
"""

import argparse
import sys

from dotenv import load_dotenv
load_dotenv()

from benchmark.challenges import get_all_challenges
from benchmark.config import DEFAULT_MODELS, MODEL_MAP
from benchmark.runner import run_benchmark


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Benchmark LLMs on constrained molecular design tasks.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument(
        "--models",
        nargs="+",
        metavar="MODEL",
        default=None,
        help=f"Model aliases to benchmark (default: {DEFAULT_MODELS}). "
             "Use --list to see all available models.",
    )
    parser.add_argument(
        "--challenges",
        nargs="+",
        metavar="ID",
        default=None,
        help="Challenge IDs to run (default: all). Use --list to see all IDs.",
    )
    parser.add_argument(
        "--trials",
        type=int,
        default=3,
        metavar="N",
        help="Number of trials per (model, challenge) pair (default: 3).",
    )
    parser.add_argument(
        "--temperature",
        type=float,
        default=0.0,
        help="LLM sampling temperature (default: 0.0 = deterministic).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print what would run and estimated cost, without making API calls.",
    )
    parser.add_argument(
        "--no-resume",
        action="store_true",
        help="Ignore existing results and re-run everything (re-spends API credits).",
    )
    parser.add_argument(
        "--list",
        action="store_true",
        help="List available models and challenges, then exit.",
    )
    return parser.parse_args()


def list_available() -> None:
    print("\nAvailable models:")
    for alias in sorted(MODEL_MAP):
        mark = "*" if alias in DEFAULT_MODELS else " "
        print(f"  {mark} {alias:<25}  {MODEL_MAP[alias]}")
    print("  (* = included in default run)\n")

    print("Available challenges:")
    for ch in get_all_challenges():
        print(f"  L{ch.level}  {ch.id:<25} {ch.name}")
    print()


def main() -> None:
    args = parse_args()

    if args.list:
        list_available()
        sys.exit(0)

    run_benchmark(
        models=args.models,
        challenge_ids=args.challenges,
        num_trials=args.trials,
        temperature=args.temperature,
        dry_run=args.dry_run,
        resume=not args.no_resume,
    )


if __name__ == "__main__":
    main()
