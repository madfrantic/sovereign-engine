"""SE-P1-05: intake gate, scope honesty, playbook ledger, and tool radar."""
from __future__ import annotations

import os
import sys
from datetime import date

import pytest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
UTILS_DIR = os.path.join(ROOT, "utils")
if UTILS_DIR not in sys.path:
    sys.path.insert(0, UTILS_DIR)

import osint_watchlist  # noqa: E402
import playbook_store  # noqa: E402
import readiness_store  # noqa: E402
import runtime_mode  # noqa: E402
from audit_packager import build_summary  # noqa: E402


PROFILE = {
    "name": "Jordan Vale",
    "location": "Sacramento, CA",
    "email": "jordan.vale@example.test",
}


def test_draft_generation_blocks_unverified_broker_records():
    with pytest.raises(ValueError, match="Verify an active listing first"):
        readiness_store.generate_draft_packet("Spokeo", PROFILE, listing_url="")
    with pytest.raises(ValueError, match="does not send blind opt-outs"):
        readiness_store.require_verified_listing(None, staff_verified_match=False)

    letter = readiness_store.generate_draft_packet(
        "Spokeo",
        PROFILE,
        listing_url="https://www.spokeo.com/Jordan-Vale/demo",
        current_date="December 26, 2026",
    )
    assert "Jordan Vale" in letter
    verified = readiness_store.generate_draft_packet(
        "Spokeo",
        PROFILE,
        listing_url="",
        staff_verified_match=True,
        current_date="December 26, 2026",
    )
    assert "Spokeo" in verified


def test_summary_keeps_distinct_brokers_separate_from_fields(tmp_path):
    db = readiness_store.case_vault_path("case_scope", base_dir=tmp_path)
    readiness_store.upsert_broker_status(
        db,
        "spokeo",
        "FOUND",
        listing_url="https://www.spokeo.com/Jordan-Vale/demo",
        exposed_fields=["name", "address", "phone", "email", "age", "relatives", "aka"],
    )
    summary = readiness_store.get_readiness_summary(db, today=date(2026, 12, 26))
    assert summary["distinct_brokers"] == 1
    assert summary["exposed_fields"] == 7
    assert summary["scope_label"] == "1 broker · 7 fields"
    assert "7 removals" not in summary["scope_label"]

    export = build_summary(
        [{
            "broker_name": "Spokeo",
            "status": "Sent",
            "is_overdue": False,
            "exposed_fields": ["name", "address", "phone", "email", "age", "relatives", "aka"],
        }],
        [],
        {},
    )
    assert export["totals"]["distinct_brokers"] == 1
    assert export["totals"]["exposed_fields"] == 7
    assert export["scope_label"] == "1 broker · 7 fields"


def test_playbook_logs_outcomes_summarizes_and_rejects_pii(tmp_path):
    ledger = tmp_path / "playbook_ledger.jsonl"
    playbook_store.append_playbook_entry({
        "broker_slug": "spokeo",
        "method_or_tool": "manual_email_draft",
        "outcome": "WORKED",
        "blocker_code": "NONE",
        "note": "staff reviewed draft after listing match",
        "app_commit": "45b022a",
    }, path=ledger)
    playbook_store.append_playbook_entry({
        "broker_slug": "whitepages",
        "method_or_tool": "playwright_locator",
        "outcome": "FAILED",
        "blocker_code": "SELECTOR_DRIFT",
        "note": "opt-out button selector missed",
        "app_commit": "45b022a",
    }, path=ledger)
    playbook_store.append_playbook_entry({
        "broker_slug": "mylife",
        "method_or_tool": "manual_form",
        "outcome": "BLOCKED",
        "blocker_code": "CAPTCHA",
        "note": "stopped at challenge",
        "app_commit": "45b022a",
    }, path=ledger)

    rows = playbook_store.load_playbook(ledger)
    assert [row["outcome"] for row in rows] == ["WORKED", "FAILED", "BLOCKED"]

    summary = playbook_store.summarize_playbook(ledger)
    assert summary["entries"] == 3
    assert summary["highest_success_methods"][0]["method_or_tool"] == "manual_email_draft"
    blockers = {row["blocker_code"] for row in summary["top_failing_blockers"]}
    assert blockers == {"SELECTOR_DRIFT", "CAPTCHA"}
    resistant = {row["broker_slug"] for row in summary["resistant_brokers"]}
    assert resistant == {"whitepages", "mylife"}

    with pytest.raises(ValueError, match="email"):
        playbook_store.append_playbook_entry({
            "broker_slug": "spokeo",
            "method_or_tool": "manual_email_draft",
            "outcome": "FAILED",
            "blocker_code": "UNRESPONSIVE",
            "note": "wrote to client@example.com",
            "app_commit": "45b022a",
        }, path=ledger)
    with pytest.raises(ValueError, match="phone"):
        playbook_store.reject_pii({"note": "call 415-555-0199"})
    with pytest.raises(ValueError, match="ssn"):
        playbook_store.reject_pii({"note": "id 123-45-6789"})


def test_osint_watchlist_loads_offline_and_hides_in_demo(monkeypatch):
    payload = osint_watchlist.load_watchlist()
    assert payload["local_only"] is True
    assert payload["tools"]
    for row in payload["tools"]:
        assert row["local_only"] is True
        assert row["status"] in osint_watchlist.VALID_STATUSES

    monkeypatch.setenv(runtime_mode.DEMO_ENV_VAR, "true")
    assert runtime_mode.is_demo_mode() is True
    assert osint_watchlist.watchlist_visible() is False

    monkeypatch.setenv(runtime_mode.DEMO_ENV_VAR, "false")
    assert osint_watchlist.watchlist_visible() is True
