"""Tests for benchmark/validators.py — all offline, no API calls."""

import pytest
from rdkit import Chem

from benchmark.validators import (
    count_element,
    count_heavy_atoms,
    get_logp,
    get_molecular_weight,
    has_aromatic_ring,
    has_nitrogen_donor_atoms,
    has_ring_system,
    is_connected,
    is_valid_molecule,
    parse_smiles,
)


# ---------------------------------------------------------------------------
# parse_smiles / is_valid_molecule
# ---------------------------------------------------------------------------


def test_parse_valid_smiles():
    assert parse_smiles("CCO") is not None       # ethanol
    assert parse_smiles("c1ccccc1") is not None  # benzene
    assert parse_smiles("CC#N") is not None      # acetonitrile


def test_parse_invalid_smiles():
    assert parse_smiles("not_a_smiles") is None
    assert parse_smiles("") is None
    assert parse_smiles("   ") is None
    assert parse_smiles("C1CC") is None          # unclosed ring


def test_is_valid_molecule():
    assert is_valid_molecule("CCO")
    assert not is_valid_molecule("garbage")
    assert not is_valid_molecule("")


# ---------------------------------------------------------------------------
# count_heavy_atoms
# ---------------------------------------------------------------------------


def test_count_heavy_atoms_ethanol():
    mol = parse_smiles("CCO")
    assert count_heavy_atoms(mol) == 3  # 2C + 1O


def test_count_heavy_atoms_benzene():
    mol = parse_smiles("c1ccccc1")
    assert count_heavy_atoms(mol) == 6  # 6 aromatic C


def test_count_heavy_atoms_water():
    mol = parse_smiles("O")
    assert count_heavy_atoms(mol) == 1  # just O


def test_count_heavy_atoms_caffeine():
    # Caffeine: C8H10N4O2 → 14 heavy atoms
    mol = parse_smiles("Cn1cnc2c1c(=O)n(C)c(=O)n2C")
    assert count_heavy_atoms(mol) == 14


# ---------------------------------------------------------------------------
# count_element
# ---------------------------------------------------------------------------


def test_count_element_nitrogen_pyridine():
    mol = parse_smiles("c1ccncc1")  # pyridine: 1 N
    assert count_element(mol, "N") == 1


def test_count_element_nitrogen_bipyridine():
    mol = parse_smiles("c1ccnc(-c2ccccn2)c1")  # 2,2'-bipyridine: 2 N
    assert count_element(mol, "N") == 2


def test_count_element_oxygen():
    mol = parse_smiles("CC(=O)O")  # acetic acid: 2 O
    assert count_element(mol, "O") == 2


def test_count_element_zero():
    mol = parse_smiles("c1ccccc1")  # benzene: no N
    assert count_element(mol, "N") == 0


# ---------------------------------------------------------------------------
# Molecular properties
# ---------------------------------------------------------------------------


def test_molecular_weight_ethanol():
    mol = parse_smiles("CCO")
    mw = get_molecular_weight(mol)
    assert 45 < mw < 47  # exact MW of ethanol ~46.04


def test_logp_ethanol():
    mol = parse_smiles("CCO")
    logp = get_logp(mol)
    assert logp < 1.0  # ethanol is moderately hydrophilic


def test_logp_octane():
    mol = parse_smiles("CCCCCCCC")  # octane: very hydrophobic
    logp = get_logp(mol)
    assert logp > 3.0


# ---------------------------------------------------------------------------
# Connectivity
# ---------------------------------------------------------------------------


def test_connected_single_molecule():
    mol = parse_smiles("CCO")
    assert is_connected(mol)


def test_disconnected_two_fragments():
    mol = parse_smiles("CC.OO")  # ethane and hydrogen peroxide — two fragments
    assert not is_connected(mol)


def test_connected_ring():
    mol = parse_smiles("c1ccccc1")
    assert is_connected(mol)


# ---------------------------------------------------------------------------
# Ring systems
# ---------------------------------------------------------------------------


def test_has_ring_benzene():
    mol = parse_smiles("c1ccccc1")
    assert has_ring_system(mol)
    assert has_aromatic_ring(mol)


def test_no_ring_ethanol():
    mol = parse_smiles("CCO")
    assert not has_ring_system(mol)
    assert not has_aromatic_ring(mol)


def test_has_ring_cyclohexane_not_aromatic():
    mol = parse_smiles("C1CCCCC1")  # cyclohexane: ring but not aromatic
    assert has_ring_system(mol)
    assert not has_aromatic_ring(mol)


# ---------------------------------------------------------------------------
# Nitrogen donor atoms
# ---------------------------------------------------------------------------


def test_pyridine_is_donor():
    # Pyridine has 1 sp2 nitrogen with a lone pair — classic donor
    mol = parse_smiles("c1ccncc1")
    assert has_nitrogen_donor_atoms(mol, 1)
    assert not has_nitrogen_donor_atoms(mol, 2)


def test_bipyridine_has_two_donors():
    # 2,2'-bipyridine: the canonical bidentate N-donor ligand
    mol = parse_smiles("c1ccnc(-c2ccccn2)c1")
    assert has_nitrogen_donor_atoms(mol, 2)


def test_ethylenediamine_two_donors():
    # H2N-CH2-CH2-NH2: sp3 amines, classic N-donor
    mol = parse_smiles("NCCN")
    assert has_nitrogen_donor_atoms(mol, 2)


def test_nitro_group_not_donor():
    # Nitrobenzene: the N is in a nitro group [N+](=O)[O-] — NOT a donor
    mol = parse_smiles("O=[N+]([O-])c1ccccc1")
    assert not has_nitrogen_donor_atoms(mol, 1)


def test_quaternary_ammonium_not_donor():
    # Tetramethylammonium: N has degree 4 and positive charge — no lone pair
    mol = parse_smiles("[N+](C)(C)(C)C")
    assert not has_nitrogen_donor_atoms(mol, 1)


def test_phenanthroline_two_donors():
    # 1,10-phenanthroline: 2 pyridine-type N donors, common in Fe complexes
    mol = parse_smiles("c1cnc2ccc3cccnc3c2c1")
    assert has_nitrogen_donor_atoms(mol, 2)
