"""Tests for local catalog storage and review."""

import json
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import osint_catalog as oc  # noqa: E402



# ---------------------------------------------------------------------------
# URL normalisation
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("raw,expected", [
    ("https://example.com/", "https://example.com"),
    ("http://example.com", "https://example.com"),
    ("https://WWW.Example.COM/Tool/", "https://example.com/Tool"),
    ("example.com", "https://example.com"),
    ("https://example.com/path#frag", "https://example.com/path"),
    ("https://example.com/s?q=1", "https://example.com/s?q=1"),
    ("", ""),
    (None, ""),
])
def test_normalize_url(raw, expected):
    assert oc.normalize_url(raw) == expected


def test_http_and_https_collapse_to_one_tool():
    """The brief's fuzzy-fallback case: same tool, different scheme."""
    catalog = oc.Catalog()
    catalog.merge_or_create_tool(
        {"name": "Example", "url": "http://example.com", "source": "A"})
    catalog.merge_or_create_tool(
        {"name": "Example", "url": "https://example.com/", "source": "B"})
    assert len(catalog) == 1
    assert catalog.tools[0]["sources"] == ["A", "B"]


# ---------------------------------------------------------------------------
# Identity and idempotence
# ---------------------------------------------------------------------------

def test_tool_id_is_stable_across_runs():
    first = oc.tool_id_for("https://example.com/", "Example")
    second = oc.tool_id_for("http://WWW.example.com", "Example")
    assert first == second


def test_importing_the_same_record_twice_is_a_no_op():
    catalog = oc.Catalog()
    row = {"name": "Amass", "url": "https://example.com/amass", "source": "GitHub"}
    catalog.merge_or_create_tool(dict(row))
    catalog.merge_or_create_tool(dict(row))
    assert len(catalog) == 1
    assert catalog.tools[0]["sources"] == ["GitHub"]


def test_a_full_reimport_reproduces_the_same_document():
    rows = [
        {"name": "Alpha", "url": "https://alpha.example", "source": "A"},
        {"name": "Beta", "url": "https://beta.example", "source": "B"},
    ]
    first = oc.Catalog()
    second = oc.Catalog()
    for row in rows:
        first.merge_or_create_tool(dict(row))
    for row in reversed(rows):
        second.merge_or_create_tool(dict(row))
    # Order of import must not change the outcome.
    assert ([t["id"] for t in first.to_document()["tools"]] ==
            [t["id"] for t in second.to_document()["tools"]])


# ---------------------------------------------------------------------------
# Merge rules
# ---------------------------------------------------------------------------

def test_merge_fills_gaps_without_overwriting_what_is_known():
    catalog = oc.Catalog()
    catalog.merge_or_create_tool({
        "name": "Shodan", "url": "https://www.shodan.io/", "source": "Static",
        "access_type": "freemium", "input_type": "IP",
    })
    catalog.merge_or_create_tool({
        "name": "Shodan", "url": "https://shodan.io", "source": "Framework",
        "access_type": "paid", "output_type": "Device records",
    })
    row = catalog.tools[0]
    assert len(catalog) == 1
    # The gap gets filled...
    assert row["output_type"] == "Device records"
    # ...but an existing value is not overwritten by a later source.
    assert row["access_type"] == "freemium"
    assert row["input_type"] == "IP"


def test_merge_prefers_the_longer_description():
    catalog = oc.Catalog()
    catalog.merge_or_create_tool({
        "name": "Tool", "url": "https://t.example", "source": "A",
        "description": "Short.",
    })
    catalog.merge_or_create_tool({
        "name": "Tool", "url": "https://t.example", "source": "B",
        "description": "A considerably more informative description.",
    })
    assert catalog.tools[0]["description"].startswith("A considerably")
    assert catalog.tools[0]["provenance"]["description"] == "B"


def test_merge_unions_categories_and_records_every_source():
    catalog = oc.Catalog()
    catalog.merge_or_create_tool({
        "name": "Tool", "url": "https://t.example", "source": "A",
        "categories": ["Email", "People"],
    })
    catalog.merge_or_create_tool({
        "name": "Tool", "url": "https://t.example", "source": "B",
        "categories": ["People", "Phone"],
    })
    row = catalog.tools[0]
    assert row["categories"] == ["Email", "People", "Phone"]
    assert row["sources"] == ["A", "B"]


def test_provenance_attributes_each_field_to_its_source():
    catalog = oc.Catalog()
    catalog.merge_or_create_tool({
        "name": "Tool", "url": "https://t.example", "source": "A",
        "input_type": "Email",
    })
    catalog.merge_or_create_tool({
        "name": "Tool", "url": "https://t.example", "source": "B",
        "license": "MIT",
    })
    provenance = catalog.tools[0]["provenance"]
    assert provenance["input_type"] == "A"
    assert provenance["license"] == "B"


def test_fuzzy_name_match_groups_near_identical_names():
    catalog = oc.Catalog()
    catalog.merge_or_create_tool({"name": "SpiderFoot", "source": "A"})
    catalog.merge_or_create_tool({"name": "Spider Foot", "source": "B"})
    assert len(catalog) == 1


def test_fuzzy_match_does_not_merge_tools_with_different_urls():
    """Near-identical names with distinct addresses are distinct tools."""
    catalog = oc.Catalog()
    catalog.merge_or_create_tool(
        {"name": "Maltego", "url": "https://maltego.com", "source": "A"})
    catalog.merge_or_create_tool(
        {"name": "Maltega", "url": "https://maltega.io", "source": "B"})
    assert len(catalog) == 2


def test_unknown_is_treated_as_absent_not_as_a_value():
    catalog = oc.Catalog()
    catalog.merge_or_create_tool({
        "name": "Tool", "url": "https://t.example", "source": "A",
        "access_type": "nonsense-value",
    })
    assert catalog.tools[0]["access_type"] == "unknown"
    catalog.merge_or_create_tool({
        "name": "Tool", "url": "https://t.example", "source": "B",
        "access_type": "paid",
    })
    assert catalog.tools[0]["access_type"] == "paid"


# ---------------------------------------------------------------------------
# Vocabularies
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("raw,expected", [
    ("free", "free"), ("freemium", "freemium"), ("paid", "paid"),
    ("free/freemium", "freemium"), ("Partially Free", "freemium"),
    ("Free", "free"), ("", "unknown"), (None, "unknown"),
])
def test_normalize_access_type(raw, expected):
    assert oc.normalize_access_type(raw) == expected


@pytest.mark.parametrize("raw,expected", [
    ("live", "live"), ("degraded", "degraded"), ("down", "down"),
    ("defunct", "deprecated"), (None, "unknown"),
])
def test_normalize_status(raw, expected):
    assert oc.normalize_status(raw) == expected


def test_normalize_opsec_folds_case_variants():
    assert oc.normalize_opsec("Unknown") == "unknown"
    assert oc.normalize_opsec("passive") == "passive"


# ---------------------------------------------------------------------------
# Relationships
# ---------------------------------------------------------------------------

def test_relationships_resolve_names_to_ids_and_drop_danglers():
    catalog = oc.Catalog()
    catalog.merge_or_create_tool({
        "name": "BotScout", "url": "https://botscout.com", "source": "A",
        "related_tools": ["VirusTotal", "Nonexistent Tool"],
    })
    catalog.merge_or_create_tool(
        {"name": "VirusTotal", "url": "https://virustotal.com", "source": "A"})
    edges = catalog.relationships()
    assert len(edges) == 1
    assert edges[0]["target_tool_id"] == catalog.tools[1]["id"]


# ---------------------------------------------------------------------------
# Disk round-trip
# ---------------------------------------------------------------------------

def test_save_and_load_round_trip(tmp_path):
    catalog = oc.Catalog()
    catalog.merge_or_create_tool(
        {"name": "Tool", "url": "https://t.example", "source": "A"})
    target = str(tmp_path / "catalog.json")
    oc.save_catalog(catalog, target)

    reloaded = oc.load_catalog(target)
    assert len(reloaded) == 1
    assert reloaded.tools[0]["id"] == catalog.tools[0]["id"]


def test_load_document_survives_a_missing_or_corrupt_file(tmp_path):
    assert oc.load_document(str(tmp_path / "absent.json")) is None
    broken = tmp_path / "broken.json"
    broken.write_text("{not json", encoding="utf-8")
    assert oc.load_document(str(broken)) is None


# ---------------------------------------------------------------------------
from streamlit.testing.v1 import AppTest  # noqa: E402

import config  # noqa: E402
import database  # noqa: E402

PAGE_PATH = os.path.join(os.path.dirname(__file__), "..", "pages",
                         "10_OSINT_Toolkit.py")

SAMPLE_TOOLS = [
    {"name": "WhatsMyName", "url": "https://whatsmyname.app",
     "description": "Username enumeration.", "source": "OSINT Framework",
     "categories": ["Username OSINT"], "access_type": "free", "status": "live",
     "opsec": "passive", "input_type": "Username", "local_install": False},
    {"name": "Shodan", "url": "https://www.shodan.io/",
     "description": "Device search engine.", "source": "Shodan",
     "categories": ["Network Infrastructure OSINT"], "access_type": "freemium",
     "status": "live", "opsec": "passive", "api_available": True,
     "registration_required": True, "related_tools": ["WhatsMyName"]},
    {"name": "Dead Tool", "url": "https://dead.example", "source": "GitHub",
     "categories": ["Username OSINT"], "deprecated": True, "status": "deprecated"},
]


def _render_page(monkeypatch, tmp_path, tools=None):
    """Run the page against a throwaway catalog and an unlocked vault."""
    monkeypatch.setattr(config, "TRACKER_DB_PATH", str(tmp_path / "tracker.db"))
    monkeypatch.setenv("SOVEREIGN_ENGINE_DEMO_MODE", "0")

    catalog_path = tmp_path / "osint_catalog.json"
    if tools is not None:
        catalog = oc.Catalog()
        for row in tools:
            catalog.merge_or_create_tool(dict(row))
        oc.save_catalog(catalog, str(catalog_path))
    # An absolute path wins the os.path.join against ROOT_DIR in the page.
    monkeypatch.setattr(config, "OSINT_CATALOG_PATH", str(catalog_path))

    database.lock_vault()
    database.unlock_vault("render-test-password", str(tmp_path / "tracker.db"))

    app = AppTest.from_file(PAGE_PATH, default_timeout=60)
    app.session_state["_vault_unlocked"] = True
    return app.run()


def test_page_renders_the_catalog(monkeypatch, tmp_path):
    app = _render_page(monkeypatch, tmp_path, SAMPLE_TOOLS)
    assert not app.exception
    assert any("OSINT Toolkit" in str(t.value) for t in app.title)
    # Deprecated is hidden by default, so two of the three show.
    assert any("2" in str(c.value) for c in app.caption if "of 3" in str(c.value))


def test_page_shows_an_actionable_empty_state_without_a_catalog(monkeypatch, tmp_path):
    app = _render_page(monkeypatch, tmp_path, tools=None)
    assert not app.exception
    messages = [str(e.value) for e in list(app.info) + list(app.caption)]
    assert any("data/osint_catalog.json" in m for m in messages)


def test_page_metrics_report_the_catalog_size(monkeypatch, tmp_path):
    app = _render_page(monkeypatch, tmp_path, SAMPLE_TOOLS)
    labels = {m.label: m.value for m in app.metric}
    assert labels["Tools"] == "3"
    assert labels["Sources"] == "3"


# ---------------------------------------------------------------------------
