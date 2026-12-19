"""Explainable match scoring tests (pure functions, no database)."""

from __future__ import annotations

from app.services.entity_matching import (
    MatchWeights,
    OrganizationSnapshot,
    blocking_keys,
    compare_names,
    score_pair,
    string_similarity,
    token_similarity,
)


def _snapshot(**overrides) -> OrganizationSnapshot:
    data = {
        "id": "00000000-0000-0000-0000-000000000001",
        "canonical_name": "Nordhaven Grid Services",
        "aliases": (),
        "registration_identifier": "NO-ORG-123456",
        "country": "Norway",
        "sector": "Energy infrastructure",
        "address": "12 High Street, Oslo",
        "website": "https://www.nordhaven.example.org",
    }
    data.update(overrides)
    return OrganizationSnapshot(**data)


def _signal(scored: dict, key: str) -> dict:
    return next(signal for signal in scored["signals"] if signal["key"] == key)


def test_string_and_token_similarity_bounds():
    assert string_similarity("nordhaven grid", "nordhaven grid") == 1.0
    assert string_similarity("nordhaven grid", "nordhaven power") < 1.0
    assert string_similarity("", "anything") == 0.0
    assert token_similarity(["a", "b"], ["a", "b"]) == 1.0
    assert token_similarity(["a", "b"], ["c", "d"]) == 0.0
    assert token_similarity([], ["a"]) == 0.0
    assert 0.0 < token_similarity(["a", "b"], ["a", "c"]) < 1.0


def test_compare_names_uses_best_pair_including_aliases():
    a = _snapshot(canonical_name="Nordhaven Grid Services", aliases=("Nordhaven Power Grid",))
    b = _snapshot(
        id="00000000-0000-0000-0000-000000000002",
        canonical_name="Nordhaven Power Grid AS",
        aliases=(),
        registration_identifier="NO-ORG-999999",
    )
    comparison = compare_names(a, b)
    assert comparison["source_a"] == "alias"
    assert comparison["source_b"] == "name"
    assert comparison["value_a"] == "Nordhaven Power Grid"
    assert comparison["score"] == 1.0
    assert comparison["shared_tokens"] == ["nordhaven", "power", "grid"]


def test_identical_organizations_score_100_with_no_conflicts():
    a = _snapshot()
    b = _snapshot(id="00000000-0000-0000-0000-000000000002")
    scored = score_pair(a, b)
    assert scored["score"] == 100.0
    assert scored["identifier_conflict"] is False
    assert scored["conflicts"] == []
    assert scored["missing"] == []
    assert _signal(scored, "identifier")["status"] == "agree"
    assert _signal(scored, "country")["status"] == "agree"
    assert _signal(scored, "address")["status"] == "agree"
    assert _signal(scored, "website")["status"] == "agree"
    assert scored["method"] == "weighted_rule_score_v1"
    assert "probability" in scored["score_scale"].lower()


def test_conflicting_identifier_is_flagged_and_penalized():
    a = _snapshot()
    b = _snapshot(
        id="00000000-0000-0000-0000-000000000002",
        registration_identifier="NO-ORG-654321",
    )
    scored = score_pair(a, b)
    identifier = _signal(scored, "identifier")
    assert identifier["status"] == "conflict"
    assert identifier["conflict"] is True
    assert identifier["contribution"] < 0
    assert scored["identifier_conflict"] is True
    assert scored["identifier_conflict_penalty"] == 20.0
    assert any(item["key"] == "identifier" for item in scored["conflicts"])
    assert scored["identifier_conflicts"][0]["key"] == "identifier"
    assert "Conflicting registration identifier" in scored["explanation"]
    assert scored["score"] < 100.0
    assert scored["score"] == round(scored["base_score"] - 20.0, 2)


def test_identifier_comparison_ignores_case_and_punctuation():
    a = _snapshot(registration_identifier="NO-ORG-123456", canonical_name="Very Different Name")
    b = _snapshot(
        id="00000000-0000-0000-0000-000000000002",
        registration_identifier="no org 123456",
        canonical_name="Another Completely Separate Company",
        address="99 Other Road, Bergen",
        website="https://other.example.org",
        sector="Shipping",
    )
    scored = score_pair(a, b)
    identifier = _signal(scored, "identifier")
    assert identifier["status"] == "agree"
    assert scored["identifier_conflict"] is False
    assert "both records carry the same registration identifier" in scored["explanation"]


def test_missing_attributes_are_excluded_from_the_weighted_average():
    a = _snapshot()
    b = _snapshot(
        id="00000000-0000-0000-0000-000000000002",
        registration_identifier=None,
        address=None,
        sector=None,
        website=None,
    )
    scored = score_pair(a, b)
    for key in ("identifier", "address", "sector", "website"):
        signal = _signal(scored, key)
        assert signal["status"] == "missing"
        assert signal["value"] is None
        assert signal["contribution"] == 0.0
    assert scored["missing"] == ["Registration identifier", "Address", "Sector", "Website"]
    # Name and country agree, so the score is still the maximum available score.
    assert scored["score"] == 100.0
    assert scored["base_score"] == 100.0
    assert "Missing information" in scored["explanation"]


def test_country_and_address_disagreement_lower_the_score():
    a = _snapshot()
    b = _snapshot(
        id="00000000-0000-0000-0000-000000000002",
        country="Sweden",
        address="99 Other Road, Stockholm",
    )
    scored = score_pair(a, b)
    assert _signal(scored, "country")["status"] == "disagree"
    assert _signal(scored, "address")["status"] == "disagree"
    assert scored["identifier_conflict"] is False
    assert any(item["key"] == "country" for item in scored["conflicts"])
    assert scored["score"] < 90.0


def test_weights_are_configurable_and_score_is_deterministic():
    a = _snapshot()
    b = _snapshot(
        id="00000000-0000-0000-0000-000000000002",
        canonical_name="Nordhaven Power Services",
        registration_identifier="NO-ORG-777777",
        address="99 Other Road, Oslo",
    )
    default = score_pair(a, b)
    again = score_pair(a, b)
    assert default["score"] == again["score"]

    name_heavy = score_pair(a, b, MatchWeights(name=90, identifier=5, country=5, address=0, sector=0, website=0))
    assert name_heavy["weights"]["name"] == 90.0
    assert name_heavy["score"] != default["score"]
    assert name_heavy["score"] >= default["score"]


def test_blocking_keys_group_similar_names_and_identifiers():
    a = _snapshot()
    b = _snapshot(
        id="00000000-0000-0000-0000-000000000002",
        canonical_name="NORDHAVEN GRID SERVICES PVT LTD",
        registration_identifier=None,
    )
    unrelated = _snapshot(
        id="00000000-0000-0000-0000-000000000003",
        canonical_name="Fenwick Harbour Logistics",
        registration_identifier="UK-09884217",
        aliases=(),
    )
    keys_a = blocking_keys(a)
    keys_b = blocking_keys(b)
    keys_unrelated = blocking_keys(unrelated)
    assert keys_a & keys_b
    assert not (keys_a & keys_unrelated)
    assert "identifier:NOORG123456" in keys_a
    assert "token:nordhaven" in keys_a
    assert "prefix:nor" in keys_a
