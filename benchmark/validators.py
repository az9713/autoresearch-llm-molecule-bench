"""
Molecular validation functions using RDKit.

Chemistry primer
----------------
SMILES (Simplified Molecular Input Line Entry System) is a text notation
for molecules. RDKit parses SMILES into a molecular graph and can compute
structural properties. All validation here is purely computational — no
wet-lab or quantum chemistry involved.

Key concepts used below:
  - Heavy atoms: all atoms except hydrogen. Hydrogens are implicit in SMILES
    and are not counted unless explicitly added with Chem.AddHs().
  - Valence: the number of bonds an atom can form. Carbon makes 4 bonds,
    nitrogen 3, oxygen 2. A "valence error" means an atom has an impossible
    number of bonds (e.g., carbon with 5 bonds).
  - Donor atom: an atom with a lone pair available to donate to a metal
    center. Nitrogen is the classic donor in transition-metal ligands.
  - Connected molecule: all atoms are reachable from each other (one fragment).
    A disconnected SMILES like "CC.OO" has two fragments.
"""

from __future__ import annotations

from typing import Optional

from rdkit import Chem
from rdkit.Chem import Descriptors, rdMolDescriptors
from rdkit.Chem.rdchem import Mol


# ---------------------------------------------------------------------------
# Parsing
# ---------------------------------------------------------------------------


def parse_smiles(smiles: str) -> Optional[Mol]:
    """Return an RDKit Mol object, or None if the SMILES is invalid.

    RDKit's MolFromSmiles already runs sanitization (valence checks, aromaticity
    perception, etc.) and returns None on failure — no exception handling needed.
    """
    if not smiles or not smiles.strip():
        return None
    return Chem.MolFromSmiles(smiles.strip())


# ---------------------------------------------------------------------------
# Basic validity
# ---------------------------------------------------------------------------


def is_valid_molecule(smiles: str) -> bool:
    """True if RDKit can parse the SMILES and the molecule passes sanitization."""
    return parse_smiles(smiles) is not None


def has_valid_valences(smiles: str) -> bool:
    """True if no atoms have impossible valence counts.

    RDKit's sanitization catches most valence errors during MolFromSmiles, but
    we re-check explicitly here for clarity.
    """
    mol = parse_smiles(smiles)
    if mol is None:
        return False
    try:
        Chem.SanitizeMol(mol)
        return True
    except Exception:
        return False


# ---------------------------------------------------------------------------
# Connectivity
# ---------------------------------------------------------------------------


def is_connected(mol: Mol) -> bool:
    """True if the molecule is a single connected fragment.

    Disconnected SMILES (e.g., 'CC.OO') represent two separate molecules.
    A valid ligand must be a single connected molecule.
    """
    frags = Chem.GetMolFrags(mol)
    return len(frags) == 1


# ---------------------------------------------------------------------------
# Atom counting
# ---------------------------------------------------------------------------


def count_heavy_atoms(mol: Mol) -> int:
    """Count non-hydrogen atoms.

    In SMILES, hydrogens are usually implicit (not written). 'CCO' (ethanol)
    has 3 heavy atoms: 2 carbons + 1 oxygen. This matches how chemists refer
    to atom counts — e.g., Kulik's '22 atoms' means 22 heavy atoms.
    """
    return mol.GetNumHeavyAtoms()


def count_element(mol: Mol, symbol: str) -> int:
    """Count atoms of a specific element by atomic symbol (e.g., 'N', 'O', 'Fe').

    Uses atomic number lookup so the match is case-insensitive to the symbol
    but exact to the element (N != Na).
    """
    atomic_num = Chem.GetPeriodicTable().GetAtomicNumber(symbol)
    return sum(1 for atom in mol.GetAtoms() if atom.GetAtomicNum() == atomic_num)


# ---------------------------------------------------------------------------
# Molecular properties (from RDKit descriptors)
# ---------------------------------------------------------------------------


def get_molecular_weight(mol: Mol) -> float:
    """Exact monoisotopic molecular weight in g/mol."""
    return Descriptors.ExactMolWt(mol)


def get_logp(mol: Mol) -> float:
    """Wildman-Crippen LogP (octanol-water partition coefficient).

    LogP measures hydrophobicity. Negative values = hydrophilic,
    positive values = hydrophobic. Drug-like molecules typically have LogP < 5.
    """
    return Descriptors.MolLogP(mol)


# ---------------------------------------------------------------------------
# Ring systems
# ---------------------------------------------------------------------------


def has_ring_system(mol: Mol) -> bool:
    """True if the molecule contains at least one ring of any type."""
    return rdMolDescriptors.CalcNumRings(mol) > 0


def has_aromatic_ring(mol: Mol) -> bool:
    """True if the molecule contains at least one aromatic ring.

    Aromatic rings (like benzene) are planar, delocalized π systems.
    In SMILES, aromatic atoms are lowercase: c1ccccc1 = benzene.
    """
    return rdMolDescriptors.CalcNumAromaticRings(mol) > 0


# ---------------------------------------------------------------------------
# Coordination chemistry (ligand qualification)
# ---------------------------------------------------------------------------

# SMARTS pattern for nitro groups: nitrogen with two oxygens and a positive charge.
# Nitro-group nitrogens have no lone pair available for metal coordination.
_NITRO_PATTERN = Chem.MolFromSmarts("[N+](=O)[O-]")

# SMARTS for nitrile (C≡N): the nitrogen lone pair is partly used for the triple
# bond and is a weaker donor, but can still coordinate. We do NOT exclude nitriles.


def has_nitrogen_donor_atoms(mol: Mol, required_count: int) -> bool:
    """True if the molecule has at least `required_count` nitrogen donor atoms.

    A nitrogen is considered a potential donor if:
      1. It is not in a nitro group (no lone pair available).
      2. It has degree (bond count) ≤ 3 (sp3 or sp2 nitrogen — has a lone pair).
      3. It has no formal positive charge (protonation removes lone pair).

    This is a heuristic. Real coordination chemistry depends on 3D geometry,
    metal identity, and electronic structure — but this check is sufficient for
    a first-pass benchmark filter.

    Common nitrogen donors: pyridine (sp2 N), amine (sp3 N), imine (C=N).
    Non-donors caught here: nitro groups (N+), quaternary ammonium (N+, degree 4).
    """
    nitro_matches: set[int] = set()
    if _NITRO_PATTERN is not None:
        for match in mol.GetSubstructMatches(_NITRO_PATTERN):
            nitro_matches.add(match[0])  # first atom in match is the N

    donor_count = 0
    for atom in mol.GetAtoms():
        if atom.GetAtomicNum() != 7:  # 7 = nitrogen
            continue
        if atom.GetIdx() in nitro_matches:
            continue
        if atom.GetFormalCharge() > 0:
            continue
        if atom.GetDegree() > 3:
            continue
        donor_count += 1

    return donor_count >= required_count


# ---------------------------------------------------------------------------
# Convenience: full check dict
# ---------------------------------------------------------------------------


def full_check(smiles: str) -> dict:
    """Run all validators and return a summary dict.

    Useful for debugging and manual inspection.
    """
    mol = parse_smiles(smiles)
    if mol is None:
        return {
            "valid_smiles": False,
            "smiles": smiles,
        }
    return {
        "valid_smiles": True,
        "smiles": smiles,
        "canonical_smiles": Chem.MolToSmiles(mol),
        "heavy_atoms": count_heavy_atoms(mol),
        "molecular_weight": round(get_molecular_weight(mol), 3),
        "logp": round(get_logp(mol), 3),
        "is_connected": is_connected(mol),
        "has_ring": has_ring_system(mol),
        "has_aromatic_ring": has_aromatic_ring(mol),
        "nitrogen_count": count_element(mol, "N"),
        "has_2_n_donors": has_nitrogen_donor_atoms(mol, 2),
    }
