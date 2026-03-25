"""Tests for benchmark/challenges.py — verify challenge definitions are well-formed."""

import pytest

from benchmark.challenges import (
    CHALLENGES,
    get_all_challenges,
    get_challenge_by_id,
    get_challenges_by_level,
)

VALID_CONSTRAINT_KEYS = {
    "valid_smiles",
    "is_connected",
    "heavy_atom_count",
    "element_count",
    "nitrogen_donors",
    "has_aromatic_ring",
    "mw_range",
    "logp_range",
}


def test_all_challenges_have_required_fields():
    for ch in CHALLENGES:
        assert ch.id, f"Challenge missing id: {ch}"
        assert ch.name, f"Challenge '{ch.id}' missing name"
        assert ch.prompt, f"Challenge '{ch.id}' missing prompt"
        assert ch.description, f"Challenge '{ch.id}' missing description"
        assert 1 <= ch.level <= 5, f"Challenge '{ch.id}' has invalid level {ch.level}"


def test_all_challenge_ids_are_unique():
    ids = [ch.id for ch in CHALLENGES]
    assert len(ids) == len(set(ids)), f"Duplicate challenge IDs found: {ids}"


def test_all_prompts_end_with_format_instruction():
    for ch in CHALLENGES:
        assert "SMILES" in ch.prompt, (
            f"Challenge '{ch.id}' prompt doesn't mention SMILES"
        )
        assert "nothing else" in ch.prompt.lower() or "only" in ch.prompt.lower(), (
            f"Challenge '{ch.id}' prompt doesn't enforce output format"
        )


def test_all_constraint_keys_are_known():
    for ch in CHALLENGES:
        for key in ch.constraints:
            assert key in VALID_CONSTRAINT_KEYS, (
                f"Challenge '{ch.id}' has unknown constraint key '{key}'"
            )


def test_get_challenge_by_id():
    ch = get_challenge_by_id("L1_valid")
    assert ch.id == "L1_valid"
    assert ch.level == 1


def test_get_challenge_by_id_raises_on_unknown():
    with pytest.raises(KeyError, match="Unknown challenge"):
        get_challenge_by_id("NONEXISTENT")


def test_get_all_challenges_returns_list():
    challenges = get_all_challenges()
    assert len(challenges) >= 7


def test_get_challenges_by_level():
    l2 = get_challenges_by_level(2)
    assert len(l2) == 4  # count_10, count_15, count_22, count_30
    for ch in l2:
        assert ch.level == 2


def test_kulik_challenge_exists_with_correct_constraints():
    kulik = get_challenge_by_id("L4_kulik_22")
    assert kulik.constraints.get("heavy_atom_count") == 22
    assert kulik.constraints.get("element_count", {}).get("N") == 2
    assert kulik.constraints.get("nitrogen_donors") == 2


def test_l5_challenge_has_property_ranges():
    l5 = get_challenge_by_id("L5_multi_30")
    assert "mw_range" in l5.constraints
    assert "logp_range" in l5.constraints
    lo, hi = l5.constraints["mw_range"]
    assert lo < hi
