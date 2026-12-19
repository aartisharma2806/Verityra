"""Organization name, identifier and address normalization tests."""

from __future__ import annotations

from app.services.name_normalization import (
    normalize_address,
    normalize_country,
    normalize_identifier,
    normalize_name,
    normalize_name_tokens,
    normalize_website,
)


def test_normalize_name_folds_case_whitespace_and_punctuation():
    assert normalize_name("  AURELIA   Civic-Systems,  B.V. ") == "aurelia civic systems"
    assert normalize_name("Calder & Finch Analytics") == "calder and finch analytics"
    assert normalize_name("O'Brien—Holdings (North)") == "o brien holdings north"


def test_normalize_name_strips_common_legal_suffixes():
    cases = {
        "Nordhaven Grid Services Pvt Ltd": "nordhaven grid services",
        "Nordhaven Grid Services Private Limited": "nordhaven grid services",
        "Briarwood Public Works Ltd": "briarwood public works",
        "Briarwood Public Works Limited": "briarwood public works",
        "Halden Data Collective AB": "halden data collective",
        "Meridian Group GmbH": "meridian group",
        "Calder and Finch Analytics Ltd.": "calder and finch analytics",
        "Fenwick Harbour Logistics PLC": "fenwick harbour logistics",
        "Iverna Bridge Partners S.A.": "iverna bridge partners",
    }
    for raw, expected in cases.items():
        assert normalize_name(raw) == expected, raw


def test_normalize_name_keeps_meaningful_words_and_identifiers():
    assert normalize_name("PT Delta 2026 Services") == "pt delta 2026 services"
    assert normalize_name("Level 3 Communications Ltd") == "level 3 communications"
    assert normalize_name("A1 Rail Engineering") == "a1 rail engineering"
    assert normalize_name("Limited") == "limited"  # never strip every token


def test_normalize_name_expands_common_abbreviations():
    assert normalize_name("Intl Mgmt Svcs Ltd") == "international management services"
    assert normalize_name("Assoc Bros Mfg Co") == "association brothers manufacturing"
    assert normalize_name("Natl Grid Grp") == "national grid group"


def test_normalize_name_handles_unicode_and_accents():
    assert normalize_name("Société Générale Énergie") == normalize_name("Societe Generale Energie")
    assert normalize_name("Ægir Maritime") == "aegir maritime"
    assert normalize_name("Straße Bau AG") == "strasse bau"
    assert normalize_name("東京 電力 株式会社") == "東京 電力 株式会社"


def test_normalize_name_tokens_returns_token_list():
    assert normalize_name_tokens("  Nordhaven Grid Services Pvt Ltd ") == ["nordhaven", "grid", "services"]
    assert normalize_name_tokens("Acme & Sons Limited") == ["acme", "and", "sons"]


def test_normalize_identifier_ignores_case_and_punctuation():
    assert normalize_identifier("NL-KVK-88412031") == "NLKVK88412031"
    assert normalize_identifier(" nl kvk 88412031 ") == "NLKVK88412031"
    assert normalize_identifier(None) == ""
    assert normalize_identifier("   ") == ""


def test_normalize_address_expands_abbreviations():
    assert normalize_address("12 High St., Suite 4") == "12 high street suite 4"
    assert normalize_address("  1 King's Rd, London") == "1 king s road london"
    assert normalize_address(None) == ""
    assert normalize_address("   ") == ""
    assert normalize_address("Bahnhofstrasse 5, Zürich") == normalize_address("bahnhofstrasse 5 zurich")


def test_normalize_country_and_website():
    assert normalize_country("  Netherlands ") == "netherlands"
    assert normalize_country(None) == ""
    assert normalize_website("https://www.Example.org/about?x=1") == "example.org"
    assert normalize_website("http://example.org:8080/") == "example.org"
    assert normalize_website(None) == ""
