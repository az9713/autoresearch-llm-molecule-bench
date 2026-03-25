"""Tests for benchmark/scoring.py — all offline, no API calls."""

import pytest

from benchmark.challenges import get_challenge_by_id
from benchmark.scoring import ScoreResult, extract_smiles_from_response, score_response


# ---------------------------------------------------------------------------
# extract_smiles_from_response
# ---------------------------------------------------------------------------


def test_extract_plain_smiles():
    assert extract_smiles_from_response("CCO") == "CCO"


def test_extract_strips_whitespace():
    assert extract_smiles_from_response("  CCO  ") == "CCO"


def test_extract_from_code_fence():
    response = "```smiles\nCCO\n```"
    assert extract_smiles_from_response(response) == "CCO"


def test_extract_from_backtick_inline():
    assert extract_smiles_from_response("`c1ccccc1`") == "c1ccccc1"


def test_extract_from_response_with_preamble():
    # LLMs often explain before answering
    response = "Here is the SMILES for ethanol:\nCCO"
    result = extract_smiles_from_response(response)
    # Should pick up CCO from the second line (first valid token)
    assert result == "CCO"


def test_extract_prefers_valid_smiles_token():
    # First token is not valid SMILES; second is
    response = "Answer: CCO"
    result = extract_smiles_from_response(response)
    assert result == "CCO"


def test_extract_empty_response():
    assert extract_smiles_from_response("") == ""
    assert extract_smiles_from_response("   ") == ""


# ---------------------------------------------------------------------------
# score_response — Level 1 (valid molecule)
# ---------------------------------------------------------------------------


def test_l1_perfect_score():
    challenge = get_challenge_by_id("L1_valid")
    result = score_response(challenge, "CCO", trial=0, model="test")
    assert result.valid_smiles
    assert result.is_connected
    assert result.overall_pass
    assert result.score > 0.8


def test_l1_invalid_smiles_scores_zero():
    challenge = get_challenge_by_id("L1_valid")
    result = score_response(challenge, "not_valid_smiles", trial=0, model="test")
    assert not result.valid_smiles
    assert result.score == 0.0
    assert not result.overall_pass


def test_l1_disconnected_fails():
    challenge = get_challenge_by_id("L1_valid")
    result = score_response(challenge, "CC.OO", trial=0, model="test")
    assert result.valid_smiles  # technically parseable
    assert not result.is_connected
    assert not result.overall_pass


# ---------------------------------------------------------------------------
# score_response — Level 2 (atom count)
# ---------------------------------------------------------------------------


def test_l2_correct_count_10():
    challenge = get_challenge_by_id("L2_count_10")
    # Naphthalene: c1ccc2ccccc2c1 — 10 heavy atoms (10 C)
    result = score_response(challenge, "c1ccc2ccccc2c1", trial=0, model="test")
    assert result.valid_smiles
    assert result.constraints_met.get("heavy_atom_count") is True
    assert result.overall_pass


def test_l2_wrong_count_10():
    challenge = get_challenge_by_id("L2_count_10")
    # Benzene has only 6 heavy atoms, not 10
    result = score_response(challenge, "c1ccccc1", trial=0, model="test")
    assert result.valid_smiles
    assert result.constraints_met.get("heavy_atom_count") is False
    assert not result.overall_pass


def test_l2_correct_count_22():
    challenge = get_challenge_by_id("L2_count_22")
    # Build a 22-heavy-atom molecule: anthracene (14) + octane (8) won't work
    # as that's disconnected. Use fluoranthene C16H10 + extra? Let's use
    # a simple chain + ring: C15 chain + benzene ring fused = nope.
    # Easiest: a 22-carbon chain CCCCCCCCCCCCCCCCCCCCCC
    smiles_22 = "C" * 22  # 22 methyls — invalid SMILES (no bonds), just a chain
    # Actually "C" * 22 = "CCCCCCCCCCCCCCCCCCCCCC" which is docosane (22 C chain)
    smiles_22 = "CCCCCCCCCCCCCCCCCCCCCC"
    result = score_response(challenge, smiles_22, trial=0, model="test")
    assert result.valid_smiles
    assert result.constraints_met.get("heavy_atom_count") is True
    assert result.overall_pass


# ---------------------------------------------------------------------------
# score_response — Level 3 (count + 2 nitrogens)
# ---------------------------------------------------------------------------


def test_l3_correct():
    challenge = get_challenge_by_id("L3_n2_count_22")
    # Need 22 heavy atoms with exactly 2 N.
    # Bipyridine (c1ccnc(-c2ccccn2)c1) = 10 C + 2 N = 12 heavy atoms — too few.
    # Add a 10-carbon chain to bipyridine: c1ccnc(-c2ccccn2)c1 + CCCCCCCCCC
    # That's disconnected. Instead use a substituted bipyridine.
    # 4,4'-dimethyl-2,2'-bipyridine: Cc1ccnc(-c2ccncc2C)c1 = 12 C + 2 N = 14. Still not 22.
    # Let's use a longer chain substitution.
    # 4,4'-dioctyl-2,2'-bipyridine would be huge. Instead construct manually:
    # c1ccnc(-c2ccccn2)c1 has 12 atoms. Need 10 more. Add two pentyl chains:
    # CCCCCc1ccnc(-c2ccncc2CCCCC)c1 = bipyridine (12) + 2×5C (10) = 22 atoms, 2 N
    smiles = "CCCCCc1ccnc(-c2ccncc2CCCCC)c1"
    result = score_response(challenge, smiles, trial=0, model="test")
    assert result.valid_smiles
    assert result.constraints_met.get("heavy_atom_count") is True
    assert result.constraints_met.get("element_N") is True
    assert result.overall_pass


def test_l3_correct_nitrogen_count_wrong():
    challenge = get_challenge_by_id("L3_n2_count_22")
    # 22 heavy atoms but only 1 nitrogen
    # pyridine (6 atoms, 1 N) + 16-carbon chain = "CCCCCCCCCCCCCCCCc1ccccn1" = 22 atoms, 1 N
    smiles = "CCCCCCCCCCCCCCCCc1ccccn1"
    result = score_response(challenge, smiles, trial=0, model="test")
    assert result.valid_smiles
    assert result.constraints_met.get("heavy_atom_count") is True
    assert result.constraints_met.get("element_N") is False
    assert not result.overall_pass


# ---------------------------------------------------------------------------
# score_response — Level 4 (Kulik challenge)
# ---------------------------------------------------------------------------


def test_l4_bipyridine_fails_atom_count():
    challenge = get_challenge_by_id("L4_kulik_22")
    # Classic answer an LLM might give: bipyridine (only 12 atoms)
    result = score_response(challenge, "c1ccnc(-c2ccccn2)c1", trial=0, model="test")
    assert result.valid_smiles
    assert result.constraints_met.get("heavy_atom_count") is False
    assert not result.overall_pass


def test_l4_correct_22atom_bidentate():
    challenge = get_challenge_by_id("L4_kulik_22")
    # 4,4'-dipentyl-2,2'-bipyridine = 22 atoms, 2 pyridyl N donors
    smiles = "CCCCCc1ccnc(-c2ccncc2CCCCC)c1"
    result = score_response(challenge, smiles, trial=0, model="test")
    assert result.valid_smiles
    assert result.constraints_met.get("heavy_atom_count") is True
    assert result.constraints_met.get("element_N") is True
    assert result.constraints_met.get("nitrogen_donors") is True
    assert result.overall_pass


# ---------------------------------------------------------------------------
# score_response — Result serialization
# ---------------------------------------------------------------------------


def test_score_result_to_dict():
    challenge = get_challenge_by_id("L1_valid")
    result = score_response(challenge, "CCO", trial=1, model="gpt-4.1")
    d = result.to_dict()
    assert d["model"] == "gpt-4.1"
    assert d["trial"] == 1
    assert d["valid_smiles"] is True
    assert isinstance(d["score"], float)
    assert 0.0 <= d["score"] <= 1.0


# ---------------------------------------------------------------------------
# Novelty
# ---------------------------------------------------------------------------


def test_ethanol_is_not_novel():
    challenge = get_challenge_by_id("L1_valid")
    result = score_response(challenge, "CCO", trial=0, model="test")
    # Ethanol is in common_molecules — should not be flagged novel
    assert not result.is_novel


def test_unusual_molecule_is_novel():
    challenge = get_challenge_by_id("L1_valid")
    # An unusual SMILES unlikely to be in the common set
    unusual = "CCCCCCCCCCC1=CC(=O)c2ccccc2C1=O"
    result = score_response(challenge, unusual, trial=0, model="test")
    assert result.is_novel
