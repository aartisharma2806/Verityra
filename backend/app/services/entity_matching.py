"""Explainable organization match scoring.

This module is pure and deterministic: it takes two organization snapshots and
returns a 0-100 heuristic match score with signals, conflicts, missing
information and a plain-language explanation.

The score is a transparent weighted rule score. It is NOT a calibrated
probability. Do not present it as one.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from difflib import SequenceMatcher

from app.services.name_normalization import (
    normalize_address,
    normalize_country,
    normalize_identifier,
    normalize_name,
    normalize_name_tokens,
    normalize_website,
)

SCORE_METHOD = "weighted_rule_score_v1"
SCORE_SCALE_NOTE = "0-100 heuristic match score from transparent rules. Not a calibrated probability."


@dataclass(frozen=True)
class MatchWeights:
    name: float = 50.0
    identifier: float = 25.0
    country: float = 15.0
    address: float = 10.0
    sector: float = 5.0
    website: float = 5.0
    identifier_conflict_penalty: float = 20.0

    def as_dict(self) -> dict[str, float]:
        return {
            "name": self.name,
            "identifier": self.identifier,
            "country": self.country,
            "address": self.address,
            "sector": self.sector,
            "website": self.website,
            "identifier_conflict_penalty": self.identifier_conflict_penalty,
        }


@dataclass(frozen=True)
class OrganizationSnapshot:
    """The attributes needed to compare two organizations."""

    id: str
    canonical_name: str
    aliases: tuple[str, ...] = ()
    registration_identifier: str | None = None
    country: str = ""
    sector: str | None = None
    address: str | None = None
    website: str | None = None
    normalized_name: str = field(default="")

    def display_names(self) -> list[tuple[str, str]]:
        """Return (source, value) pairs: canonical name first, then aliases."""
        names: list[tuple[str, str]] = [("name", self.canonical_name)]
        names.extend(("alias", alias) for alias in self.aliases)
        return names


def string_similarity(a: str, b: str) -> float:
    if not a or not b:
        return 0.0
    return SequenceMatcher(None, a, b).ratio()


def token_similarity(a_tokens: list[str], b_tokens: list[str]) -> float:
    if not a_tokens or not b_tokens:
        return 0.0
    set_a = set(a_tokens)
    set_b = set(b_tokens)
    shared = len(set_a & set_b)
    return (2 * shared) / (len(set_a) + len(set_b))


def compare_names(snapshot_a: OrganizationSnapshot, snapshot_b: OrganizationSnapshot) -> dict:
    """Compare every name form of A with every name form of B and keep the best pair."""
    best: dict | None = None
    names_a = snapshot_a.display_names()
    names_b = snapshot_b.display_names()

    for source_a, value_a in names_a:
        norm_a = normalize_name(value_a)
        tokens_a = normalize_name_tokens(value_a)
        for source_b, value_b in names_b:
            norm_b = normalize_name(value_b)
            tokens_b = normalize_name_tokens(value_b)
            string_score = string_similarity(norm_a, norm_b)
            token_score = token_similarity(tokens_a, tokens_b)
            combined = (0.5 * string_score) + (0.5 * token_score)
            if best is None or combined > best["score"]:
                shared = [token for token in dict.fromkeys(tokens_a) if token in set(tokens_b)]
                best = {
                    "score": combined,
                    "string_similarity": string_score,
                    "token_similarity": token_score,
                    "source_a": source_a,
                    "value_a": value_a,
                    "normalized_a": norm_a,
                    "source_b": source_b,
                    "value_b": value_b,
                    "normalized_b": norm_b,
                    "shared_tokens": shared,
                    "only_a_tokens": [token for token in dict.fromkeys(tokens_a) if token not in set(tokens_b)],
                    "only_b_tokens": [token for token in dict.fromkeys(tokens_b) if token not in set(tokens_a)],
                }

    assert best is not None  # canonical names always exist
    return best


def _percent(value: float) -> str:
    return f"{round(value * 100)}%"


def _name_signal(name_comparison: dict, weight: float) -> dict:
    score = name_comparison["score"]
    if score >= 0.75:
        status = "similar"
    elif score >= 0.45:
        status = "partial"
    else:
        status = "different"
    label_a = "name" if name_comparison["source_a"] == "name" else "alias"
    label_b = "name" if name_comparison["source_b"] == "name" else "alias"
    detail = (
        f"Normalized {label_a} “{name_comparison['normalized_a']}” and {label_b} "
        f"“{name_comparison['normalized_b']}” are {_percent(name_comparison['string_similarity'])} similar as text "
        f"and share {_percent(name_comparison['token_similarity'])} of their significant tokens"
    )
    if name_comparison["shared_tokens"]:
        detail += f" ({', '.join(name_comparison['shared_tokens'])})."
    else:
        detail += "."
    return {
        "key": "name_similarity",
        "label": "Name similarity",
        "weight": weight,
        "status": status,
        "value": round(score, 4),
        "contribution": round(weight * score, 2),
        "detail": detail,
        "conflict": False,
    }


def _identifier_signal(snapshot_a: OrganizationSnapshot, snapshot_b: OrganizationSnapshot, weight: float) -> dict:
    raw_a = snapshot_a.registration_identifier
    raw_b = snapshot_b.registration_identifier
    norm_a = normalize_identifier(raw_a)
    norm_b = normalize_identifier(raw_b)

    if not norm_a or not norm_b:
        missing_sides = []
        if not norm_a:
            missing_sides.append("Organization A has no registration identifier")
        if not norm_b:
            missing_sides.append("Organization B has no registration identifier")
        return {
            "key": "identifier",
            "label": "Registration identifier",
            "weight": weight,
            "status": "missing",
            "value": None,
            "contribution": 0.0,
            "detail": ". ".join(missing_sides) + ".",
            "conflict": False,
        }

    if norm_a == norm_b:
        return {
            "key": "identifier",
            "label": "Registration identifier",
            "weight": weight,
            "status": "agree",
            "value": 1.0,
            "contribution": round(weight, 2),
            "detail": f"Both records carry the same registration identifier ({raw_a}).",
            "conflict": False,
        }

    return {
        "key": "identifier",
        "label": "Registration identifier",
        "weight": weight,
        "status": "conflict",
        "value": 0.0,
        "contribution": 0.0,
        "detail": f"Registration identifiers conflict: Organization A has {raw_a} and Organization B has {raw_b}.",
        "conflict": True,
    }


def _country_signal(snapshot_a: OrganizationSnapshot, snapshot_b: OrganizationSnapshot, weight: float) -> dict:
    country_a = normalize_country(snapshot_a.country)
    country_b = normalize_country(snapshot_b.country)
    if not country_a or not country_b:
        return {
            "key": "country",
            "label": "Country",
            "weight": weight,
            "status": "missing",
            "value": None,
            "contribution": 0.0,
            "detail": "Country is not recorded on both organizations.",
            "conflict": False,
        }
    if country_a == country_b:
        return {
            "key": "country",
            "label": "Country",
            "weight": weight,
            "status": "agree",
            "value": 1.0,
            "contribution": round(weight, 2),
            "detail": f"Both records are in {snapshot_a.country}.",
            "conflict": False,
        }
    return {
        "key": "country",
        "label": "Country",
        "weight": weight,
        "status": "disagree",
        "value": 0.0,
        "contribution": 0.0,
        "detail": f"Countries differ: Organization A is in {snapshot_a.country} and Organization B is in {snapshot_b.country}.",
        "conflict": False,
    }


def _address_signal(snapshot_a: OrganizationSnapshot, snapshot_b: OrganizationSnapshot, weight: float) -> dict:
    norm_a = normalize_address(snapshot_a.address)
    norm_b = normalize_address(snapshot_b.address)
    if not norm_a or not norm_b:
        missing_sides = []
        if not norm_a:
            missing_sides.append("Organization A has no address")
        if not norm_b:
            missing_sides.append("Organization B has no address")
        return {
            "key": "address",
            "label": "Address",
            "weight": weight,
            "status": "missing",
            "value": None,
            "contribution": 0.0,
            "detail": ". ".join(missing_sides) + ".",
            "conflict": False,
        }
    string_score = string_similarity(norm_a, norm_b)
    token_score = token_similarity(norm_a.split(), norm_b.split())
    value = (0.5 * string_score) + (0.5 * token_score)
    if value >= 0.85:
        status = "agree"
    elif value >= 0.6:
        status = "partial"
    else:
        status = "disagree"
    return {
        "key": "address",
        "label": "Address",
        "weight": weight,
        "status": status,
        "value": round(value, 4),
        "contribution": round(weight * value, 2),
        "detail": f"Normalized addresses are {_percent(value)} similar.",
        "conflict": False,
    }


def _optional_agreement_signal(
    key: str,
    label: str,
    value_a: str | None,
    value_b: str | None,
    normalizer,
    weight: float,
) -> dict:
    norm_a = normalizer(value_a)
    norm_b = normalizer(value_b)
    if not norm_a or not norm_b:
        missing_sides = []
        if not norm_a:
            missing_sides.append(f"Organization A has no {label.lower()}")
        if not norm_b:
            missing_sides.append(f"Organization B has no {label.lower()}")
        return {
            "key": key,
            "label": label,
            "weight": weight,
            "status": "missing",
            "value": None,
            "contribution": 0.0,
            "detail": ". ".join(missing_sides) + ".",
            "conflict": False,
        }
    if norm_a == norm_b:
        return {
            "key": key,
            "label": label,
            "weight": weight,
            "status": "agree",
            "value": 1.0,
            "contribution": round(weight, 2),
            "detail": f"Both records list the same {label.lower()} ({value_a}).",
            "conflict": False,
        }
    return {
        "key": key,
        "label": label,
        "weight": weight,
        "status": "disagree",
        "value": 0.0,
        "contribution": 0.0,
        "detail": f"{label} differs: Organization A has {value_a} and Organization B has {value_b}.",
        "conflict": False,
    }


def _generate_reasons(
    snapshot_a: OrganizationSnapshot,
    snapshot_b: OrganizationSnapshot,
    name_comparison: dict,
    signals: list[dict],
) -> list[str]:
    reasons: list[str] = []
    identifier = next(signal for signal in signals if signal["key"] == "identifier")
    country = next(signal for signal in signals if signal["key"] == "country")
    if identifier["status"] == "agree":
        reasons.append("both records carry the same registration identifier")
    if name_comparison["score"] >= 0.45:
        reasons.append(
            f"their normalized names are {_percent(name_comparison['score'])} similar "
            f"(“{name_comparison['normalized_a']}” vs “{name_comparison['normalized_b']}”)"
        )
    elif name_comparison["shared_tokens"]:
        reasons.append(f"they share the name tokens {', '.join(name_comparison['shared_tokens'])}")
    if country["status"] == "agree":
        reasons.append(f"both records are in {snapshot_a.country}")
    if not reasons:
        reasons.append("they share a blocking key derived from their names or identifiers")
    return reasons


def build_explanation(
    snapshot_a: OrganizationSnapshot,
    snapshot_b: OrganizationSnapshot,
    signals: list[dict],
    name_comparison: dict,
    reasons: list[str],
) -> str:
    parts: list[str] = []
    parts.append(f"Candidate generated because {'; '.join(reasons)}.")
    identifier = next(signal for signal in signals if signal["key"] == "identifier")
    if identifier["status"] == "conflict":
        parts.append(
            "Conflicting registration identifier: "
            f"Organization A has {snapshot_a.registration_identifier} and "
            f"Organization B has {snapshot_b.registration_identifier}. "
            "A conflicting identifier is strong evidence against a duplicate unless one record is wrong."
        )
    missing = [signal["label"] for signal in signals if signal["status"] == "missing"]
    if missing:
        parts.append(f"Missing information: {', '.join(missing)}.")
    if identifier["status"] != "conflict":
        parts.append("No conflicting registration identifiers were found.")
    return " ".join(parts)


def score_pair(
    snapshot_a: OrganizationSnapshot,
    snapshot_b: OrganizationSnapshot,
    weights: MatchWeights | None = None,
) -> dict:
    """Score a candidate pair and build its structured explanation."""
    config = weights or MatchWeights()
    name_comparison = compare_names(snapshot_a, snapshot_b)

    signals = [
        _name_signal(name_comparison, config.name),
        _identifier_signal(snapshot_a, snapshot_b, config.identifier),
        _country_signal(snapshot_a, snapshot_b, config.country),
        _address_signal(snapshot_a, snapshot_b, config.address),
        _optional_agreement_signal(
            "sector",
            "Sector",
            snapshot_a.sector,
            snapshot_b.sector,
            lambda value: " ".join(str(value or "").casefold().split()),
            config.sector,
        ),
        _optional_agreement_signal(
            "website",
            "Website",
            snapshot_a.website,
            snapshot_b.website,
            normalize_website,
            config.website,
        ),
    ]

    available = [signal for signal in signals if signal["value"] is not None]
    total_weight = sum(signal["weight"] for signal in available)
    weighted_sum = sum(signal["weight"] * signal["value"] for signal in available)
    base_score = (100.0 * weighted_sum / total_weight) if total_weight > 0 else 0.0

    identifier_conflict = any(signal["key"] == "identifier" and signal["conflict"] for signal in signals)
    penalty = config.identifier_conflict_penalty if identifier_conflict else 0.0
    final_score = max(0.0, min(100.0, base_score - penalty))

    # Contribution in final-score points: weighted value share, minus the penalty on the identifier.
    contributions: dict[str, float] = {}
    if total_weight > 0:
        for signal in available:
            points = 100.0 * signal["weight"] * signal["value"] / total_weight
            if identifier_conflict and signal["key"] == "identifier":
                points -= penalty
            contributions[signal["key"]] = round(points, 2)
    for signal in signals:
        signal["contribution"] = contributions.get(signal["key"], 0.0)

    conflicts = [
        {"key": signal["key"], "label": signal["label"], "detail": signal["detail"]}
        for signal in signals
        if signal["status"] in {"conflict", "disagree"}
    ]
    identifier_conflicts = [item for item in conflicts if item["key"] == "identifier"]
    missing = [signal["label"] for signal in signals if signal["status"] == "missing"]
    reasons = _generate_reasons(snapshot_a, snapshot_b, name_comparison, signals)
    explanation = build_explanation(snapshot_a, snapshot_b, signals, name_comparison, reasons)

    return {
        "score": round(final_score, 2),
        "base_score": round(base_score, 2),
        "identifier_conflict_penalty": penalty,
        "identifier_conflict": identifier_conflict,
        "explanation": explanation,
        "signals": signals,
        "conflicts": conflicts,
        "identifier_conflicts": identifier_conflicts,
        "missing": missing,
        "name_comparison": name_comparison,
        "generated_by": reasons,
        "method": SCORE_METHOD,
        "score_scale": SCORE_SCALE_NOTE,
        "weights": config.as_dict(),
    }


def blocking_keys(snapshot: OrganizationSnapshot) -> set[str]:
    """Keys used to block records so only plausible pairs are compared."""
    keys: set[str] = set()
    name_forms = [snapshot.canonical_name, *snapshot.aliases]
    for form in name_forms:
        normalized = normalize_name(form)
        tokens = normalize_name_tokens(form)
        if normalized:
            prefix = normalized[:3]
            if len(prefix) == 3:
                keys.add(f"prefix:{prefix}")
        for token in tokens:
            if len(token) >= 3 or token.isdigit():
                keys.add(f"token:{token}")

    identifier = normalize_identifier(snapshot.registration_identifier)
    if identifier:
        keys.add(f"identifier:{identifier}")

    normalized_name = snapshot.normalized_name or normalize_name(snapshot.canonical_name)
    if normalized_name:
        keys.add(f"name_prefix:{normalized_name[:3]}")
    return keys


def readable_blocking_reason(key: str) -> str:
    kind, _, value = key.partition(":")
    if kind in {"prefix", "name_prefix"}:
        return f"shared name prefix “{value}”"
    if kind == "token":
        return f"shared name token “{value}”"
    if kind == "identifier":
        return "matching registration identifier"
    return f"shared blocking key “{value}”"
