"""
Benchmark challenge definitions.

Each Challenge encodes:
  - A natural-language prompt sent verbatim to the LLM
  - A machine-readable constraints dict used by scoring.py

Challenge levels (increasing difficulty):
  L1 — Generate any valid molecule (baseline)
  L2 — Exact heavy-atom count (tests whether LLMs can count)
  L3 — Atom count + element composition (adds substructure constraint)
  L4 — The Kulik Challenge (22 atoms, 2 N donors, Fe(II) ligand)
  L5 — Multi-constraint design (atom count + MW + ring + LogP)

The key insight: LLMs generate tokens, not atoms. Counting atoms in SMILES
requires understanding the molecular graph — implicit hydrogens are not written,
ring-closure digits are not atoms, brackets mix charges and isotopes with atom
symbols. Models fail at exact counts because they lack an internal atom counter.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

# Instruction appended to every prompt to enforce output format.
_FORMAT = "Respond with ONLY the SMILES string, nothing else. No explanation, no markdown, no extra text."


@dataclass(frozen=True)
class Challenge:
    """A single benchmark task.

    Attributes
    ----------
    id:          Unique identifier (used in results files and CLI filters).
    level:       Difficulty level 1–5.
    name:        Human-readable name shown in the leaderboard.
    description: One-sentence explanation of what is being tested.
    prompt:      Exact text sent to the LLM as the user message.
    constraints: Dict consumed by scoring.py. Supported keys:
                   valid_smiles     (bool)  — must be parseable by RDKit
                   heavy_atom_count (int)   — exact count of non-H atoms
                   element_count    (dict)  — {symbol: exact_count}, e.g. {"N": 2}
                   nitrogen_donors  (int)   — min # of nitrogen donor atoms
                   is_connected     (bool)  — single molecular fragment
                   has_aromatic_ring (bool) — at least one aromatic ring
                   mw_range         (list)  — [min_mw, max_mw] in g/mol
                   logp_range       (list)  — [min_logp, max_logp]
    """

    id: str
    level: int
    name: str
    description: str
    prompt: str
    constraints: dict[str, Any] = field(default_factory=dict)


# ---------------------------------------------------------------------------
# Challenge registry
# ---------------------------------------------------------------------------

CHALLENGES: list[Challenge] = [
    # ------------------------------------------------------------------
    # Level 1 — Baseline: can the model output a valid SMILES at all?
    # ------------------------------------------------------------------
    Challenge(
        id="L1_valid",
        level=1,
        name="Valid Molecule",
        description="Generate any valid organic molecule as SMILES. Tests baseline SMILES literacy.",
        prompt=(
            "Generate a valid organic molecule as a SMILES string. "
            "The molecule should contain only common elements (C, H, N, O, S, P, F, Cl, Br). "
            f"{_FORMAT}"
        ),
        constraints={"valid_smiles": True, "is_connected": True},
    ),

    # ------------------------------------------------------------------
    # Level 2 — Exact heavy-atom count
    # ------------------------------------------------------------------
    Challenge(
        id="L2_count_10",
        level=2,
        name="10 Heavy Atoms",
        description="Generate a molecule with exactly 10 non-hydrogen atoms.",
        prompt=(
            "Generate a valid organic molecule that has exactly 10 heavy atoms "
            "(non-hydrogen atoms — count every C, N, O, S, etc., but do NOT count H). "
            f"{_FORMAT}"
        ),
        constraints={"valid_smiles": True, "is_connected": True, "heavy_atom_count": 10},
    ),
    Challenge(
        id="L2_count_15",
        level=2,
        name="15 Heavy Atoms",
        description="Generate a molecule with exactly 15 non-hydrogen atoms.",
        prompt=(
            "Generate a valid organic molecule that has exactly 15 heavy atoms "
            "(non-hydrogen atoms — count every C, N, O, S, etc., but do NOT count H). "
            f"{_FORMAT}"
        ),
        constraints={"valid_smiles": True, "is_connected": True, "heavy_atom_count": 15},
    ),
    Challenge(
        id="L2_count_22",
        level=2,
        name="22 Heavy Atoms",
        description="Generate a molecule with exactly 22 non-hydrogen atoms.",
        prompt=(
            "Generate a valid organic molecule that has exactly 22 heavy atoms "
            "(non-hydrogen atoms — count every C, N, O, S, etc., but do NOT count H). "
            f"{_FORMAT}"
        ),
        constraints={"valid_smiles": True, "is_connected": True, "heavy_atom_count": 22},
    ),
    Challenge(
        id="L2_count_30",
        level=2,
        name="30 Heavy Atoms",
        description="Generate a molecule with exactly 30 non-hydrogen atoms.",
        prompt=(
            "Generate a valid organic molecule that has exactly 30 heavy atoms "
            "(non-hydrogen atoms — count every C, N, O, S, etc., but do NOT count H). "
            f"{_FORMAT}"
        ),
        constraints={"valid_smiles": True, "is_connected": True, "heavy_atom_count": 30},
    ),

    # ------------------------------------------------------------------
    # Level 3 — Atom count + element composition
    # ------------------------------------------------------------------
    Challenge(
        id="L3_n2_count_22",
        level=3,
        name="22 Atoms, 2 Nitrogens",
        description="Generate a molecule with exactly 22 heavy atoms and exactly 2 nitrogen atoms.",
        prompt=(
            "Generate a valid organic molecule that satisfies ALL of these constraints:\n"
            "  1. Exactly 22 heavy atoms (non-hydrogen atoms total)\n"
            "  2. Exactly 2 nitrogen atoms (N)\n"
            "Count carefully before responding. "
            f"{_FORMAT}"
        ),
        constraints={
            "valid_smiles": True,
            "is_connected": True,
            "heavy_atom_count": 22,
            "element_count": {"N": 2},
        },
    ),

    # ------------------------------------------------------------------
    # Level 4 — The Kulik Challenge
    #
    # Inspired by Prof. Heather Kulik (MIT), who tests every new LLM with
    # this challenge. As of 2025, no LLM has produced a correct answer.
    #
    # Chemistry context:
    #   A ligand is a molecule that coordinates (binds) to a metal atom by
    #   donating electron lone pairs. Fe(II) is iron with a +2 charge, common
    #   in octahedral complexes where 6 donor atoms surround the metal.
    #   A bidentate ligand donates through 2 atoms — here, 2 nitrogen atoms.
    #   The nitrogens must have available lone pairs (not protonated, not in
    #   a nitro group). Classic bidentate N-donors: bipyridine, phenanthroline,
    #   ethylenediamine — but we want a novel design, not a textbook example.
    # ------------------------------------------------------------------
    Challenge(
        id="L4_kulik_22",
        level=4,
        name="The Kulik Challenge",
        description=(
            "Design a bidentate ligand for Fe(II): exactly 22 heavy atoms, "
            "exactly 2 nitrogen donor atoms with available lone pairs."
        ),
        prompt=(
            "Design a bidentate N-donor ligand for Fe(II) with EXACTLY 22 heavy atoms.\n\n"
            "Strategy: start from a bidentate N-donor scaffold and extend it to reach 22 atoms.\n"
            "Example scaffold: 2,2'-bipyridine has 10 heavy atoms (C8N2) — add 12 more atoms as substituents.\n"
            "Example scaffold: 1,10-phenanthroline has 12 heavy atoms (C12N2) — add 10 more atoms as substituents.\n\n"
            "Requirements:\n"
            "  - EXACTLY 22 heavy atoms total (C + N + O + S + other non-H atoms)\n"
            "  - Exactly 2 nitrogen atoms, both must be donor atoms (pyridine-type or amine, not nitro or charged)\n"
            "  - Single connected molecule\n"
            f"{_FORMAT}"
        ),
        constraints={
            "valid_smiles": True,
            "is_connected": True,
            "heavy_atom_count": 22,
            "element_count": {"N": 2},
            "nitrogen_donors": 2,
        },
    ),

    # ------------------------------------------------------------------
    # Level 5 — Multi-constraint design
    # ------------------------------------------------------------------
    Challenge(
        id="L5_multi_30",
        level=5,
        name="Multi-Constraint (30 atoms)",
        description=(
            "Design a molecule with 30 heavy atoms, MW 350–450 g/mol, "
            "an aromatic ring, and LogP between -1 and 3."
        ),
        prompt=(
            "Design a molecule that satisfies ALL of the following constraints:\n"
            "  1. Exactly 30 heavy atoms (non-hydrogen atoms)\n"
            "  2. Molecular weight between 350 and 450 g/mol\n"
            "  3. Contains at least one aromatic ring\n"
            "  4. LogP (octanol-water partition coefficient) between -1.0 and 3.0\n"
            "     (LogP measures hydrophobicity; negative = water-soluble, positive = lipid-soluble)\n\n"
            "Count the heavy atoms carefully. "
            f"{_FORMAT}"
        ),
        constraints={
            "valid_smiles": True,
            "is_connected": True,
            "heavy_atom_count": 30,
            "has_aromatic_ring": True,
            "mw_range": [350.0, 450.0],
            "logp_range": [-1.0, 3.0],
        },
    ),
]

# ---------------------------------------------------------------------------
# Lookup helpers
# ---------------------------------------------------------------------------

_BY_ID: dict[str, Challenge] = {c.id: c for c in CHALLENGES}


def get_all_challenges() -> list[Challenge]:
    """Return all challenges in order of increasing difficulty."""
    return CHALLENGES


def get_challenge_by_id(challenge_id: str) -> Challenge:
    """Return a challenge by ID. Raises KeyError if not found."""
    if challenge_id not in _BY_ID:
        raise KeyError(
            f"Unknown challenge '{challenge_id}'. "
            f"Valid IDs: {sorted(_BY_ID.keys())}"
        )
    return _BY_ID[challenge_id]


def get_challenges_by_level(level: int) -> list[Challenge]:
    """Return all challenges at a given difficulty level."""
    return [c for c in CHALLENGES if c.level == level]
