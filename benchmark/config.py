"""
Central configuration for the benchmark.

All tuneable parameters live here. Override via environment variables or
by passing arguments to run_benchmark.py.
"""

from __future__ import annotations

from pathlib import Path

# ---------------------------------------------------------------------------
# Directories
# ---------------------------------------------------------------------------

PROJECT_ROOT = Path(__file__).parent.parent
RESULTS_DIR = PROJECT_ROOT / "results"
RAW_DIR = RESULTS_DIR / "raw"
SUMMARY_FILE = RESULTS_DIR / "summary.json"
LEADERBOARD_FILE = RESULTS_DIR / "leaderboard.md"

# ---------------------------------------------------------------------------
# Sampling parameters
# ---------------------------------------------------------------------------

TEMPERATURE: float = 0.0   # Deterministic; set >0 to explore diversity
NUM_TRIALS: int = 3        # Repeat each (model, challenge) this many times
MAX_TOKENS: int = 256      # SMILES are short; cap output to control cost
API_TIMEOUT: int = 60      # Seconds before giving up on an API call
API_CALL_DELAY: float = 1.0  # Seconds between API calls (rate-limit buffer)

# ---------------------------------------------------------------------------
# Models
# ---------------------------------------------------------------------------
# Short aliases → litellm model strings.
# To add a new model, add one entry here. No other changes needed.
#
# litellm prefix conventions:
#   openai/       → OpenAI API    (OPENAI_API_KEY)
#   anthropic/    → Anthropic API (ANTHROPIC_API_KEY)
#   gemini/       → Google AI     (GEMINI_API_KEY)
#   together_ai/  → Together AI   (TOGETHERAI_API_KEY)
# ---------------------------------------------------------------------------

MODEL_MAP: dict[str, str] = {
    # Frontier models (as of March 2026)
    "gpt-4.1":           "openai/gpt-4.1",
    "gpt-4.1-mini":      "openai/gpt-4.1-mini",
    "claude-sonnet":     "anthropic/claude-sonnet-4-20250514",
    "claude-haiku":      "anthropic/claude-haiku-4-20250514",
    "gemini-2.5-flash":  "gemini/gemini-2.5-flash-preview-04-17",
    "gemini-2.5-pro":    "gemini/gemini-2.5-pro-preview-05-06",
    "llama-4-maverick":  "together_ai/meta-llama/Llama-4-Maverick-17B-128E-Instruct-FP8",
    "llama-4-scout":     "together_ai/meta-llama/Llama-4-Scout-17B-16E-Instruct",
    # Autoprompt loop models (cheap + capable, for autonomous prompt optimization)
    "claude-haiku-4.5":  "anthropic/claude-haiku-4-5-20251001",   # default: hybrid reasoning
    "gemini-flash-lite": "gemini/gemini-3.1-flash-lite-preview",   # fastest, cheapest
    "gpt-5.4-nano":      "openai/gpt-5.4-nano-2026-03-17",        # OpenAI cheapest
}

# Models included in a default full benchmark run
DEFAULT_MODELS: list[str] = [
    "gpt-4.1",
    "claude-sonnet",
    "gemini-2.5-flash",
    "llama-4-maverick",
]

# ---------------------------------------------------------------------------
# Cost estimates (approximate, $/1M tokens as of early 2026)
# Used only for the --dry-run cost estimate; not enforced at runtime.
# ---------------------------------------------------------------------------

COST_PER_1M_INPUT: dict[str, float] = {
    "gpt-4.1":           2.00,
    "gpt-4.1-mini":      0.40,
    "claude-sonnet":     3.00,
    "claude-haiku":      0.25,
    "gemini-2.5-flash":  0.15,
    "gemini-2.5-pro":    1.25,
    "llama-4-maverick":  0.27,
    "llama-4-scout":     0.18,
    "claude-haiku-4.5":  1.00,
    "gemini-flash-lite": 0.25,
    "gpt-5.4-nano":      0.20,
}

COST_PER_1M_OUTPUT: dict[str, float] = {
    "gpt-4.1":           8.00,
    "gpt-4.1-mini":      1.60,
    "claude-sonnet":    15.00,
    "claude-haiku":      1.25,
    "gemini-2.5-flash":  0.60,
    "gemini-2.5-pro":    5.00,
    "llama-4-maverick":  0.27,
    "llama-4-scout":     0.18,
    "claude-haiku-4.5":  5.00,
    "gemini-flash-lite": 1.50,
    "gpt-5.4-nano":      1.25,
}

# Rough token estimates per call
AVG_INPUT_TOKENS = 400   # system prompt + challenge prompt
AVG_OUTPUT_TOKENS = 80   # a SMILES string
