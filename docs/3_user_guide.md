# User Guide

> Complete instructions for setting up, running, and interpreting the LLM Molecule Benchmark.

---

## Table of Contents

1. [Prerequisites](#1-prerequisites)
2. [Installation](#2-installation)
3. [API Key Setup](#3-api-key-setup)
4. [Project Structure](#4-project-structure)
5. [Running the Benchmark](#5-running-the-benchmark)
6. [Understanding the Results](#6-understanding-the-results)
7. [Generating the Leaderboard](#7-generating-the-leaderboard)
8. [Expected Results](#8-expected-results)
9. [Cost Estimates](#9-cost-estimates)
10. [Adding Models and Challenges](#10-adding-models-and-challenges)
11. [Running Tests (Offline)](#11-running-tests-offline)
12. [Troubleshooting](#12-troubleshooting)

---

## 1. Prerequisites

### Hardware

| Resource | Minimum | Notes |
|---|---|---|
| CPU | Any modern x86_64 or ARM64 | All computation is API calls + RDKit (pure CPU) |
| RAM | 2 GB free | RDKit loads ~100 MB; rest is Python |
| Disk | 500 MB free | Python + RDKit installation |
| GPU | **Not required** | No local model inference |
| Network | Required | LLM API calls go over the internet |

### Software

- **Python 3.10 or later** — check with `python --version`
- **pip** — bundled with Python
- **git** — for cloning the repository

### Supported operating systems

Windows 10/11, macOS 12+, Ubuntu 20.04+. All dependencies (including RDKit) install cleanly via pip on all three platforms.

---

## 2. Installation

```bash
# Clone the repository
git clone https://github.com/az9713/llm-molecule-benchmark
cd llm-molecule-benchmark

# Install dependencies (takes 1–3 minutes; RDKit is ~300 MB)
pip install -r requirements.txt

# Verify the installation (no API keys needed)
python -m pytest tests/ -q
```

Expected output from the test run:
```
62 passed in 12s
```

If all 62 tests pass, the installation is correct. No API keys are needed to run tests — the test suite mocks all LLM calls.

---

## 3. API Key Setup

The benchmark calls LLM APIs over the internet. You need at least one API key.

### Step 1: Copy the template

```bash
cp .env.example .env
```

### Step 2: Edit `.env` and add your keys

```bash
# .env
OPENAI_API_KEY=sk-...
ANTHROPIC_API_KEY=sk-ant-...
GEMINI_API_KEY=AI...
TOGETHERAI_API_KEY=...
```

You only need keys for the providers you want to benchmark. **Together AI** is the cheapest option and offers $5 free credit on signup — a good starting point.

### Step 3: Load the keys into your environment

**On Windows (PowerShell):**
```powershell
Get-Content .env | ForEach-Object {
    if ($_ -match '^([^#][^=]*)=(.*)$') {
        [System.Environment]::SetEnvironmentVariable($Matches[1], $Matches[2], 'Process')
    }
}
```

**On macOS/Linux (bash/zsh):**
```bash
export $(grep -v '^#' .env | xargs)
```

Alternatively, install `python-dotenv` and the benchmark will load `.env` automatically:
```bash
pip install python-dotenv
```

### Available providers

| Short name | Provider | API key variable | Sign-up URL |
|---|---|---|---|
| `gpt-4.1`, `gpt-4.1-mini` | OpenAI | `OPENAI_API_KEY` | platform.openai.com |
| `claude-sonnet`, `claude-haiku` | Anthropic | `ANTHROPIC_API_KEY` | console.anthropic.com |
| `gemini-2.5-flash`, `gemini-2.5-pro` | Google | `GEMINI_API_KEY` | aistudio.google.com |
| `llama-4-maverick`, `llama-4-scout` | Together AI | `TOGETHERAI_API_KEY` | api.together.xyz |

---

## 4. Project Structure

```
llm-molecule-benchmark/
│
├── run_benchmark.py          ← Main entry point
├── generate_leaderboard.py   ← Build leaderboard table from results
├── requirements.txt
│
├── benchmark/
│   ├── challenges.py         ← The 8 challenge definitions (prompts + constraints)
│   ├── validators.py         ← RDKit molecular validation functions
│   ├── scoring.py            ← Score a response against a challenge
│   ├── llm.py                ← litellm API wrapper
│   ├── runner.py             ← Orchestrator (models × challenges × trials)
│   ├── config.py             ← Model aliases, cost estimates, parameters
│   └── common_molecules.py   ← Known molecules for novelty detection
│
├── tests/
│   ├── test_validators.py    ← RDKit validation tests (offline)
│   ├── test_scoring.py       ← Scoring pipeline tests (offline)
│   ├── test_challenges.py    ← Challenge definition tests (offline)
│   └── test_runner_mock.py   ← End-to-end tests with mocked LLM (offline)
│
├── results/
│   ├── raw/                  ← JSONL output, one file per model
│   ├── summary.json          ← Aggregated scores (generated)
│   └── leaderboard.md        ← Rendered markdown table (generated)
│
└── docs/
    ├── 1_material_science.md
    ├── 2_ai_role.md
    └── 3_user_guide.md  ← this file
```

---

## 5. Running the Benchmark

### 5.1 Dry run (always start here)

Before spending any API credits, run a dry run to see what would be executed and the estimated cost:

```bash
python run_benchmark.py --dry-run
```

Example output:
```
============================================================
DRY RUN — no API calls will be made
============================================================
  Models:      gpt-4.1, claude-sonnet, gemini-2.5-flash, llama-4-maverick
  Challenges:  8 (L1_valid, L2_count_10, L2_count_15, ...)
  Trials:      3
  Total calls: 96

  gpt-4.1                   ~$0.03
  claude-sonnet             ~$0.06
  gemini-2.5-flash          ~$0.00
  llama-4-maverick          ~$0.00
  TOTAL                     ~$0.10
============================================================
```

### 5.2 List available models and challenges

```bash
python run_benchmark.py --list
```

### 5.3 Quick test (one model, one challenge, one trial)

A good way to verify your API keys and see sample output without much spend:

```bash
# Test with the cheapest provider first
python run_benchmark.py --models gemini-2.5-flash --challenges L1_valid --trials 1
```

Expected output:
```
Starting benchmark: 1 models × 1 challenges × 1 trials = 1 calls

  RUN    [1/1] gemini-2.5-flash / L1_valid / trial 0 ... PASS (score=0.90, 1.2s)

Done. 1 calls succeeded, 0 errors.
Results written to: results/raw/
```

### 5.4 The Kulik Challenge only

Run just the signature challenge across all default models:

```bash
python run_benchmark.py --challenges L4_kulik_22
```

### 5.5 Full benchmark (all models, all challenges)

```bash
python run_benchmark.py
```

This runs 4 models × 8 challenges × 3 trials = **96 API calls**. Takes roughly 5–10 minutes depending on API latency.

### 5.6 Resume an interrupted run

If the benchmark is interrupted (Ctrl+C, network error, etc.), simply run the same command again. The runner reads existing JSONL files and skips already-completed (model, challenge, trial) combinations automatically:

```bash
python run_benchmark.py   # resumes from where it stopped
```

To start fresh and re-run everything (re-spends API credits):

```bash
python run_benchmark.py --no-resume
```

### 5.7 All CLI options

```
usage: run_benchmark.py [-h] [--models MODEL [MODEL ...]]
                        [--challenges ID [ID ...]]
                        [--trials N] [--temperature T]
                        [--dry-run] [--no-resume] [--list]

options:
  --models MODEL [MODEL ...]    Model aliases to benchmark (default: all 4)
  --challenges ID [ID ...]      Challenge IDs to run (default: all 8)
  --trials N                    Repetitions per (model, challenge) (default: 3)
  --temperature T               LLM sampling temperature (default: 0.0)
  --dry-run                     Show plan and cost estimate, make no API calls
  --no-resume                   Ignore existing results, re-run everything
  --list                        List available models and challenges, then exit
```

---

## 6. Understanding the Results

### 6.1 JSONL format

Each completed (model, challenge, trial) is appended as one JSON line to `results/raw/{model}.jsonl`. You can inspect results immediately after a run:

```bash
# View last result for gpt-4.1 (pretty-printed)
python -c "
import json
lines = open('results/raw/gpt-4.1.jsonl').readlines()
print(json.dumps(json.loads(lines[-1]), indent=2))
"
```

Example record:

```json
{
  "timestamp": "2026-03-24T18:00:00Z",
  "model": "gpt-4.1",
  "challenge_id": "L4_kulik_22",
  "trial": 0,
  "prompt": "Design a ligand suitable for coordinating with Fe(II)...",
  "raw_response": "c1ccnc(-c2ccccn2)c1",
  "elapsed_s": 1.42,
  "score": {
    "challenge_id": "L4_kulik_22",
    "model": "gpt-4.1",
    "trial": 0,
    "raw_response": "c1ccnc(-c2ccccn2)c1",
    "extracted_smiles": "c1ccnc(-c2ccccn2)c1",
    "valid_smiles": true,
    "is_connected": true,
    "valid_valences": true,
    "constraints_met": {
      "valid_smiles": true,
      "is_connected": true,
      "heavy_atom_count": false,
      "element_N": true,
      "nitrogen_donors": true
    },
    "is_novel": false,
    "overall_pass": false,
    "score": 0.6
  }
}
```

**Reading this record:**
- The model produced `c1ccnc(-c2ccccn2)c1` — which is **2,2'-bipyridine**, a valid bidentate N-donor ligand.
- It passed the connectivity, nitrogen count, and donor tests.
- But `heavy_atom_count: false` — bipyridine has **12** heavy atoms, not 22.
- `is_novel: false` — bipyridine is in the common molecules list (a textbook answer).
- Score = 0.60: valid SMILES (0.25) + connected (0.15) + 3/5 constraints (0.30) + no novelty (0.00).

This is the most likely pattern for frontier LLMs: they know the *type* of molecule to produce but systematically under-count atoms.

### 6.2 Score breakdown

| Score range | Interpretation |
|---|---|
| 0.00 | Invalid SMILES — model produced nonsense |
| 0.25–0.40 | Valid SMILES, wrong constraints |
| 0.50–0.65 | Correct molecule type, wrong atom count or composition |
| 0.70–0.85 | Most constraints met; minor misses |
| 0.90–1.00 | All constraints met on a novel molecule |
| `overall_pass: true` | Binary pass — every constraint satisfied |

### 6.3 The extracted_smiles field

The scorer strips markdown, backticks, and preamble text from the raw response before validating. This ensures models are not penalized for formatting — only for chemical correctness.

---

## 7. Generating the Leaderboard

After running the benchmark (or any subset of it), generate the leaderboard:

```bash
# Generate leaderboard.md and summary.json
python generate_leaderboard.py

# Also inject the table into README.md (between <!-- LEADERBOARD_START/END --> markers)
python generate_leaderboard.py --update-readme
```

The leaderboard shows, for each (model, challenge) pair:
- `X/3` — number of trials where `overall_pass` was `true`
- `(0.XX)` — average composite score across trials

Example:

| Model | Valid | 10 Atoms | 22 Atoms | 22+2N | Kulik | Multi | Overall |
|---|---|---|---|---|---|---|---|
| `gemini-2.5-flash` | 3/3 (0.90) | 2/3 (0.72) | 1/3 (0.62) | 1/3 (0.60) | 0/3 (0.55) | 0/3 (0.48) | **0.65** |
| `gpt-4.1` | 3/3 (0.90) | 1/3 (0.68) | 0/3 (0.58) | 0/3 (0.55) | 0/3 (0.50) | 0/3 (0.45) | **0.61** |

---

## 8. Expected Results

Based on the design of the benchmark, here is what to expect from current frontier LLMs:

### Level 1 (valid molecule): High pass rates

All frontier models reliably produce valid SMILES when asked to generate any molecule. Expect 3/3 or 2/3 pass rates across models. This is the baseline that confirms the models understand the output format.

### Level 2 (exact atom count): Variable performance

This is where meaningful differentiation begins. Models frequently produce molecules that are close to the target size but not exact (e.g., producing 20 or 24 atoms when asked for 22). Expect pass rates of 0–2/3 for the 22-atom challenge, somewhat better for 10 atoms (a rounder number that appears more in training data).

### Level 3 (count + composition): Low but non-zero

Satisfying two simultaneous numerical constraints is significantly harder. Some models occasionally succeed, especially if they have seen many molecules with 2 nitrogen atoms in similar contexts.

### Level 4 (The Kulik Challenge): Near-zero pass rate

As of the interview (late 2024) and expected through early 2026: **no LLM reliably passes this challenge**. The most common failure mode is the correct *type* of molecule (bipyridine, phenanthroline, substituted bipyridine) but wrong *atom count* — typically 12–18 atoms instead of 22.

If a model passes this challenge even once out of 3 trials, that is a notable result worth reporting.

### Level 5 (multi-constraint): Zero pass rate expected

Four simultaneous heterogeneous constraints (atom count, molecular weight window, aromatic ring, LogP window) are beyond current LLM constraint satisfaction capability. Even a model that happens to satisfy 3/4 constraints will likely fail the fourth.

### Summary expectation

| Challenge | Expected best pass rate (3 trials) | Most common failure |
|---|---|---|
| L1 Valid Molecule | 3/3 | None (all models pass) |
| L2 Count 10 | 1–2/3 | Wrong count by ±2 |
| L2 Count 22 | 0–1/3 | Returns ~12-atom molecule |
| L3 Count+Composition | 0–1/3 | Wrong count |
| L4 Kulik Challenge | **0/3** (all models fail) | Bipyridine (12 atoms) |
| L5 Multi-Constraint | 0/3 | Multiple constraints violated |

---

## 9. Cost Estimates

All estimates assume `temperature=0.0`, 3 trials, ~400 input tokens + ~80 output tokens per call.

### Full benchmark (4 models × 8 challenges × 3 trials = 96 calls)

| Model | Input cost | Output cost | Total |
|---|---|---|---|
| `gpt-4.1` | ~$0.03 | ~$0.02 | **~$0.05** |
| `claude-sonnet` | ~$0.05 | ~$0.03 | **~$0.08** |
| `gemini-2.5-flash` | ~$0.01 | ~$0.00 | **~$0.01** |
| `llama-4-maverick` | ~$0.01 | ~$0.00 | **~$0.01** |
| **Total** | | | **~$0.15** |

> **Note**: These are estimates based on published pricing as of March 2026. Actual costs may vary. The dry-run flag (`--dry-run`) shows estimates before any spend.

### Running only the Kulik Challenge (4 models × 1 challenge × 3 trials = 12 calls)

~$0.02 total.

### Budget-conscious options

| Goal | Command | Estimated cost |
|---|---|---|
| Verify setup | `--models gemini-2.5-flash --challenges L1_valid --trials 1` | ~$0.00 |
| Test one model | `--models gpt-4.1 --trials 1` | ~$0.01 |
| Kulik Challenge only | `--challenges L4_kulik_22` | ~$0.02 |
| Full benchmark | *(default)* | ~$0.15 |
| Full benchmark × 10 trials | `--trials 10` | ~$0.50 |

### Free options

- **Google Gemini** has a free tier (rate-limited). `gemini-2.5-flash` can be run at no cost within that limit.
- **Together AI** provides $5 free credit on sign-up, more than enough for multiple full runs of the Llama models.

---

## 10. Adding Models and Challenges

### Add a new model

Edit `benchmark/config.py`:

```python
MODEL_MAP: dict[str, str] = {
    ...
    "my-model": "provider/model-name-on-litellm",
}
```

For litellm model string formats, see the [litellm provider documentation](https://docs.litellm.ai/docs/providers). Then run:

```bash
python run_benchmark.py --models my-model --dry-run  # verify
python run_benchmark.py --models my-model            # run
```

### Add a new challenge

Edit `benchmark/challenges.py` — add one `Challenge(...)` entry to `CHALLENGES`:

```python
Challenge(
    id="L3_oxygen_count_18",
    level=3,
    name="18 Atoms, 3 Oxygens",
    description="18 heavy atoms with exactly 3 oxygen atoms.",
    prompt=(
        "Generate a valid organic molecule with exactly 18 heavy atoms "
        "and exactly 3 oxygen atoms. "
        "Respond with ONLY the SMILES string, nothing else."
    ),
    constraints={
        "valid_smiles": True,
        "is_connected": True,
        "heavy_atom_count": 18,
        "element_count": {"O": 3},
    },
),
```

Supported constraint keys and their types:

| Key | Type | Description |
|---|---|---|
| `valid_smiles` | `bool` | RDKit must parse the SMILES |
| `is_connected` | `bool` | Single molecular fragment |
| `heavy_atom_count` | `int` | Exact count of non-H atoms |
| `element_count` | `dict[str, int]` | e.g. `{"N": 2, "O": 1}` |
| `nitrogen_donors` | `int` | Min. N atoms with available lone pair |
| `has_aromatic_ring` | `bool` | At least one aromatic ring |
| `mw_range` | `[float, float]` | `[min_mw, max_mw]` in g/mol |
| `logp_range` | `[float, float]` | `[min_logp, max_logp]` |

---

## 11. Running Tests (Offline)

The full test suite runs without any API keys:

```bash
# Run all 62 tests
python -m pytest tests/ -v

# Run only validator tests
python -m pytest tests/test_validators.py -v

# Run only scoring tests
python -m pytest tests/test_scoring.py -v

# Run the mock end-to-end tests
python -m pytest tests/test_runner_mock.py -v
```

Expected output: `62 passed` in approximately 10–15 seconds.

The tests serve as a development tool: if you add a new constraint type or modify the scoring logic, add a test case to confirm the new behavior before running against real APIs.

---

## 12. Troubleshooting

### `ModuleNotFoundError: No module named 'rdkit'`

```bash
pip install rdkit
```

RDKit is now available on PyPI and installs via pip on all platforms. If the pip install fails, try the conda route:
```bash
conda install -c conda-forge rdkit
```

### `litellm.exceptions.AuthenticationError`

Your API key is missing or incorrect. Check that:
1. The `.env` file has the correct key
2. The key is exported to the environment (see [API Key Setup](#3-api-key-setup))
3. The key has not expired or been revoked

### `litellm.exceptions.RateLimitError` (retried and failed)

You have hit the API rate limit. The benchmark retries with exponential backoff (5s, 10s, 20s). If this persists:
- Run with fewer models: `--models gemini-2.5-flash`
- Add a longer delay: edit `API_CALL_DELAY` in `benchmark/config.py` (default: 1.0 seconds)

### Results not appearing in leaderboard

Ensure the JSONL files exist in `results/raw/`:
```bash
ls results/raw/
```

Then run:
```bash
python generate_leaderboard.py
```

If `results/raw/` is empty, the benchmark has not produced any results yet.

### Windows encoding errors

If you see `UnicodeEncodeError` in the terminal output, your Windows console code page does not support certain characters. Run:
```powershell
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
```
Or set the environment variable:
```powershell
$env:PYTHONIOENCODING = "utf-8"
```

### Test failures after modifying code

Run the full test suite:
```bash
python -m pytest tests/ -v --tb=short
```

The most likely cause of failures after code changes is a modified scoring formula or constraint key name that is not reflected in the tests. Add or update the relevant test case in `tests/test_scoring.py` or `tests/test_challenges.py`.

---

*This document is part of the [LLM Molecule Benchmark](../README.md) documentation.*
