"""Reusable organization name, identifier and address normalization.

Normalization is only used for comparison and blocking. Original names and
values stay untouched in the database. The normalizer never removes digits or
meaningful words; it only folds case, removes accents and punctuation, expands
a small set of common abbreviations and strips trailing legal form suffixes.
"""

from __future__ import annotations

import re
import unicodedata

# Multi-word suffixes are checked before single-word suffixes.
LEGAL_SUFFIXES: tuple[tuple[str, ...], ...] = (
    ("private", "limited"),
    ("pvt", "ltd"),
    ("pvt", "limited"),
    ("public", "limited", "company"),
    ("public", "limited"),
    ("limited", "liability", "partnership"),
    ("pty", "ltd"),
    ("ltd",),
    ("limited",),
    ("llp",),
    ("llc",),
    ("inc",),
    ("incorporated",),
    ("corp",),
    ("corporation",),
    ("plc",),
    ("gmbh",),
    ("kgaa",),
    ("ag",),
    ("kg",),
    ("bv",),
    ("nv",),
    ("sa",),
    ("sas",),
    ("sarl",),
    ("srl",),
    ("spa",),
    ("ab",),
    ("aps",),
    ("as",),
    ("oy",),
    ("oyj",),
    ("pty",),
    ("co",),
    ("company",),
    ("sl",),
    ("snc",),
    ("cv",),
)

# Common abbreviations expanded only when they appear as a whole word.
ABBREVIATIONS: dict[str, str] = {
    "intl": "international",
    "mgmt": "management",
    "svcs": "services",
    "svc": "service",
    "assoc": "association",
    "bros": "brothers",
    "mfg": "manufacturing",
    "natl": "national",
    "grp": "group",
    "dept": "department",
    "govt": "government",
    "univ": "university",
}

ADDRESS_ABBREVIATIONS: dict[str, str] = {
    "st": "street",
    "rd": "road",
    "ave": "avenue",
    "av": "avenue",
    "blvd": "boulevard",
    "ln": "lane",
    "dr": "drive",
    "sq": "square",
    "ste": "suite",
    "apt": "apartment",
    "bldg": "building",
    "hwy": "highway",
    "pkwy": "parkway",
    "ct": "court",
    "pl": "place",
}

_MULTI_SPACE = re.compile(r"\s+")
# Dotted single-letter legal forms such as "B.V." or "S.A." become one token.
_DOTTED_LETTERS = re.compile(r"(?<![a-z0-9])(?:[a-z]\.){2,}")

# Letters that casefold and NFKD do not turn into ASCII equivalents.
_LETTER_TRANSLATION = str.maketrans(
    {
        "æ": "ae",
        "œ": "oe",
        "ø": "o",
        "ł": "l",
        "đ": "d",
        "ð": "d",
        "þ": "th",
    }
)


def _fold(value: str) -> str:
    """Fold unicode, case and accents to a plain lowercase string."""
    normalized = unicodedata.normalize("NFKC", value).casefold().translate(_LETTER_TRANSLATION)
    decomposed = unicodedata.normalize("NFKD", normalized)
    return "".join(char for char in decomposed if not unicodedata.combining(char))


def _words(value: str) -> list[str]:
    folded = _fold(value)
    # "&" means "and" in organization names, so keep the word.
    folded = folded.replace("&", " and ")
    # Join dotted single-letter forms: "b.v." -> "bv", "s.a." -> "sa".
    folded = _DOTTED_LETTERS.sub(lambda match: match.group(0).replace(".", ""), folded)
    # Keep letters and digits in every script; split on punctuation and symbols.
    cleaned = "".join(char if char.isalnum() else " " for char in folded)
    return [word for word in _MULTI_SPACE.split(cleaned) if word]


def _apply_abbreviations(tokens: list[str], table: dict[str, str]) -> list[str]:
    return [table.get(token, token) for token in tokens]


def _strip_legal_suffixes(tokens: list[str]) -> list[str]:
    """Remove trailing legal form suffixes while keeping at least one token."""
    remaining = list(tokens)
    changed = True
    while changed and len(remaining) > 1:
        changed = False
        for suffix in LEGAL_SUFFIXES:
            length = len(suffix)
            if len(remaining) - length < 1:
                continue
            if tuple(remaining[-length:]) == suffix:
                remaining = remaining[:-length]
                changed = True
                break
    return remaining


def normalize_name_tokens(name: str) -> list[str]:
    """Return normalized comparison tokens for an organization name."""
    tokens = _words(name)
    expanded = _apply_abbreviations(tokens, ABBREVIATIONS)
    return _strip_legal_suffixes(expanded)


def normalize_name(name: str) -> str:
    """Return a normalized comparison form of an organization name."""
    return " ".join(normalize_name_tokens(name))


def normalize_identifier(identifier: str | None) -> str:
    """Compare identifiers without case, spaces or punctuation (for example hyphens)."""
    if not identifier:
        return ""
    folded = _fold(identifier).upper()
    return "".join(char for char in folded if char.isalnum())


def normalize_country(country: str | None) -> str:
    if not country:
        return ""
    return " ".join(_words(country))


def normalize_address(address: str | None) -> str:
    """Normalize an address for comparison; returns an empty string when absent."""
    if not address or not address.strip():
        return ""
    tokens = _words(address)
    return " ".join(_apply_abbreviations(tokens, ADDRESS_ABBREVIATIONS))


def normalize_website(website: str | None) -> str:
    """Return the host name without scheme, leading www and path."""
    if not website or not website.strip():
        return ""
    cleaned = _fold(website.strip())
    if "://" in cleaned:
        cleaned = cleaned.split("://", 1)[1]
    host = cleaned.split("/", 1)[0].split("?", 1)[0].split("#", 1)[0]
    if "@" in host:
        host = host.rsplit("@", 1)[1]
    if ":" in host:
        host = host.split(":", 1)[0]
    if host.startswith("www."):
        host = host[4:]
    return host.rstrip(".")
