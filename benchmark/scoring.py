"""
Scoring pipeline: parse an LLM response and evaluate it against a challenge.

Score breakdown (0.0 – 1.0):
  0.25  valid SMILES (parseable by RDKit)
  0.15  chemical reasonableness (connected + valid valences)
  0.50  constraints satisfied (fraction of challenge constraints met)
  0.10  novelty (not a well-known textbook molecule)

A model that returns valid-but-trivial molecules (e.g., ethanol) scores ~0.35.
A model that nails all constraints on a novel molecule scores ~0.90–1.00.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from rdkit import Chem

from benchmark.challenges import Challenge
from benchmark.common_molecules import is_common_molecule
from benchmark.validators import (
    count_element,
    count_heavy_atoms,
    get_logp,
    get_molecular_weight,
    has_aromatic_ring,
    has_nitrogen_donor_atoms,
    is_connected,
    parse_smiles,
)


# ---------------------------------------------------------------------------
# SMILES extraction
# ---------------------------------------------------------------------------

# Regex to strip markdown code fences:  ```smiles ... ``` or ``` ... ```
_CODE_FENCE = re.compile(r"```[a-z]*\n?(.*?)\n?```", re.DOTALL | re.IGNORECASE)
# Inline code: `CCO`
_INLINE_CODE = re.compile(r"`([^`]+)`")


def extract_smiles_from_response(response: str) -> str:
    """Extract the most likely SMILES string from a raw LLM response.

    Strategy (in order):
      1. Strip markdown code fences.
      2. Strip inline backtick code.
      3. Take the first non-empty line.
      4. Try each whitespace-separated token through RDKit; return the first
         token that parses as a valid molecule.
      5. Fall back to the full stripped first line (may be invalid).

    This handles the common LLM failure modes:
      - Wrapping output in ```smiles ... ```
      - Adding a one-line explanation before the SMILES
      - Multiple candidate SMILES on the same line
    """
    text = response.strip()

    # 1. Remove code fences
    fence_match = _CODE_FENCE.search(text)
    if fence_match:
        text = fence_match.group(1).strip()

    # 2. Remove inline backticks
    inline_match = _INLINE_CODE.search(text)
    if inline_match:
        text = inline_match.group(1).strip()

    # 3. Try every token on every non-empty line; return the first valid SMILES
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    if not lines:
        return ""

    for line in lines:
        for token in line.split():
            if parse_smiles(token) is not None:
                return token

    # 4. Fallback — return the raw first line even if invalid
    return lines[0]


# ---------------------------------------------------------------------------
# ScoreResult dataclass
# ---------------------------------------------------------------------------


@dataclass
class ScoreResult:
    """Full scoring output for one (challenge, trial, model) combination."""

    challenge_id: str
    model: str
    trial: int

    # Raw and extracted output
    raw_response: str
    extracted_smiles: str

    # Basic validity
    valid_smiles: bool
    is_connected: bool
    valid_valences: bool  # implied by valid_smiles, kept for explicitness

    # Per-constraint results — keys mirror Challenge.constraints
    constraints_met: dict[str, bool] = field(default_factory=dict)

    # Novelty
    is_novel: bool = True

    # Summary
    overall_pass: bool = False
    score: float = 0.0

    def to_dict(self) -> dict:
        return {
            "challenge_id": self.challenge_id,
            "model": self.model,
            "trial": self.trial,
            "raw_response": self.raw_response,
            "extracted_smiles": self.extracted_smiles,
            "valid_smiles": self.valid_smiles,
            "is_connected": self.is_connected,
            "valid_valences": self.valid_valences,
            "constraints_met": self.constraints_met,
            "is_novel": self.is_novel,
            "overall_pass": self.overall_pass,
            "score": round(self.score, 4),
        }


# ---------------------------------------------------------------------------
# Core scoring function
# ---------------------------------------------------------------------------


def score_response(
    challenge: Challenge,
    response: str,
    trial: int,
    model: str,
) -> ScoreResult:
    """Score one LLM response against a challenge.

    Parameters
    ----------
    challenge : Challenge
        The benchmark task being evaluated.
    response : str
        Raw text returned by the LLM.
    trial : int
        Trial index (0-based) for this run.
    model : str
        Short model name (e.g. 'gpt-4.1').

    Returns
    -------
    ScoreResult
        Fully populated scoring result.
    """
    extracted = extract_smiles_from_response(response)
    mol = parse_smiles(extracted)

    valid = mol is not None
    connected = is_connected(mol) if valid else False

    result = ScoreResult(
        challenge_id=challenge.id,
        model=model,
        trial=trial,
        raw_response=response,
        extracted_smiles=extracted,
        valid_smiles=valid,
        is_connected=connected,
        valid_valences=valid,  # RDKit MolFromSmiles already validates valences
    )

    if not valid:
        result.score = 0.0
        result.overall_pass = False
        return result

    # ------------------------------------------------------------------
    # Evaluate each constraint
    # ------------------------------------------------------------------
    constraints_met: dict[str, bool] = {}
    c = challenge.constraints

    if "valid_smiles" in c:
        constraints_met["valid_smiles"] = valid

    if "is_connected" in c:
        constraints_met["is_connected"] = connected

    if "heavy_atom_count" in c:
        actual = count_heavy_atoms(mol)
        target = c["heavy_atom_count"]
        constraints_met["heavy_atom_count"] = actual == target

    if "element_count" in c:
        for symbol, target_count in c["element_count"].items():
            key = f"element_{symbol}"
            constraints_met[key] = count_element(mol, symbol) == target_count

    if "nitrogen_donors" in c:
        constraints_met["nitrogen_donors"] = has_nitrogen_donor_atoms(
            mol, c["nitrogen_donors"]
        )

    if "has_aromatic_ring" in c:
        constraints_met["has_aromatic_ring"] = has_aromatic_ring(mol)

    if "mw_range" in c:
        mw = get_molecular_weight(mol)
        lo, hi = c["mw_range"]
        constraints_met["mw_range"] = lo <= mw <= hi

    if "logp_range" in c:
        logp = get_logp(mol)
        lo, hi = c["logp_range"]
        constraints_met["logp_range"] = lo <= logp <= hi

    result.constraints_met = constraints_met

    # ------------------------------------------------------------------
    # Novelty
    # ------------------------------------------------------------------
    result.is_novel = not is_common_molecule(extracted)

    # ------------------------------------------------------------------
    # Composite score
    # ------------------------------------------------------------------
    # validity:               0.25
    # chemical reasonableness: 0.15 (connected + valid valences; same gate here)
    # constraints fraction:   0.50
    # novelty:                0.10

    validity_score = 0.25
    reasonableness_score = 0.15 if connected else 0.0

    if constraints_met:
        constraint_fraction = sum(constraints_met.values()) / len(constraints_met)
    else:
        constraint_fraction = 1.0  # no constraints = trivially satisfied
    constraint_score = 0.50 * constraint_fraction

    novelty_score = 0.10 if result.is_novel else 0.0

    result.score = validity_score + reasonableness_score + constraint_score + novelty_score

    # overall_pass: all constraints satisfied AND molecule is connected
    result.overall_pass = connected and all(constraints_met.values())

    return result
