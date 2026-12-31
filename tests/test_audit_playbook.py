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
    url = "https://www.spokeo.com/Jordan-Vale/demo"
    for unconfirmed in (False, None, 1, "true"):
        assert not readiness_store.listing_is_verified(url, unconfirmed)
    with pytest.raises(ValueError, match="Verify an active listing first"):
        readiness_store.generate_draft_packet("Spokeo", PROFILE, listing_url=url)

    letter = readiness_store.generate_draft_packet(
        "Spokeo",
        PROFILE,
        listing_url=url,
        staff_verified_match=True,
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
        "app_commit": "45b022a",
    }, path=ledger)
    playbook_store.append_playbook_entry({
        "broker_slug": "whitepages",
        "method_or_tool": "playwright_locator",
        "outcome": "FAILED",
        "blocker_code": "SELECTOR_DRIFT",
        "app_commit": "45b022a",
    }, path=ledger)
    playbook_store.append_playbook_entry({
        "broker_slug": "mylife",
        "method_or_tool": "manual_form",
        "outcome": "BLOCKED",
        "blocker_code": "CAPTCHA",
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


@pytest.mark.parametrize("url", ["https://", "https://user:password@example.org", "https://example.org:bad"])
def test_invalid_url_never_qualifies(url):
    assert not readiness_store.listing_is_verified(url, True)


def test_changed_listing_resets_verification_and_fields(tmp_path):
    path = str(tmp_path / "case.db")
    def update(**values):
        readiness_store.upsert_broker_status(path, "spokeo", "FOUND", **values)
        return readiness_store.get_broker_statuses(path)[0]["staff_verified_match"]

    assert update(listing_url="https://example.org/a", staff_verified_match=True, exposed_fields=["email"])
    assert update()
    assert not update(staff_verified_match=False)
    assert update(staff_verified_match=True)
    assert not update(listing_url="https://example.org/b")
    assert readiness_store.get_readiness_summary(path)["exposed_fields"] == 0
    assert build_summary([{"broker_name": "Spokeo"}], [], {})["totals"]["exposed_fields"] == 0


@pytest.mark.parametrize("field", ["note", "broker_slug", "method_or_tool", "app_commit"])
def test_free_text_cannot_enter_playbook(tmp_path, field):
    row = dict(broker_slug="spokeo", method_or_tool="manual_form", outcome="FAILED")
    row[field] = "Sample Person 123 North Maple Street"
    with pytest.raises(ValueError):
        playbook_store.append_playbook_entry(row, tmp_path / "ledger")
    assert not (tmp_path / "ledger").exists()


def test_switch_resets_session_and_routes_all_stores(tmp_path, monkeypatch):
    from components.case_picker import activate
    import config
    import tracker
    state = {"_vault_unlocked": True}
    monkeypatch.setattr(config, "_ROOT", str(tmp_path))
    monkeypatch.setattr(runtime_mode, "_session_state", lambda: state)
    monkeypatch.setattr(runtime_mode, "is_demo_mode", lambda: False)
    for case in ("alpha", "beta"):
        readiness_store.init_case_db(readiness_store.case_vault_path(case))
        activate(state, case)
        assert state == {"_vault_unlocked": True, "_active_case": case}
        assert runtime_mode.db_path() == readiness_store.case_vault_path(case)
        assert runtime_mode.review_queue_path() == readiness_store.case_review_queue_path(case)
        assert runtime_mode.evidence_dir() == str(readiness_store.case_dir(case) / "evidence")
        assert tracker.get_all_requests(runtime_mode.db_path()) == []
        tracker.add_request(runtime_mode.db_path(), "Spokeo", "Email", 45)
        state.update(audit_zip=b"old", user_name="Sample", broker_evidence={"Spokeo": {}})


def test_case_picker_can_return_to_installation(tmp_path, monkeypatch):
    import config
    from streamlit.testing.v1 import AppTest
    monkeypatch.setenv(runtime_mode.DEMO_ENV_VAR, "false")
    monkeypatch.setattr(config, "_ROOT", str(tmp_path))
    for case in ("alpha", "beta"):
        readiness_store.init_case_db(readiness_store.case_vault_path(case))
    app = AppTest.from_string("""
import streamlit as st
import runtime_mode
from components import case_picker
case_picker.render()
st.text(runtime_mode.db_path())
""").run()
    for case in ("alpha", "beta", ""):
        app.selectbox[0].set_value(case).run()
        assert not app.exception
        expected = readiness_store.case_vault_path(case) if case else config.TRACKER_DB_PATH
        assert app.text[0].value == expected


def test_outcome_saved_once_across_reruns(tmp_path, monkeypatch):
    from streamlit.testing.v1 import AppTest
    from components import page_shell
    monkeypatch.setenv(runtime_mode.DEMO_ENV_VAR, "false")
    monkeypatch.setattr(page_shell, "setup", lambda *args: None)
    monkeypatch.setattr(playbook_store, "LEDGER_PATH", tmp_path / "ledger")
    app = AppTest.from_file(os.path.join(ROOT, "pages", "12_Playbook_Radar.py")).run()
    app.button[0].click().run()
    app.run()
    assert not app.exception
    assert len(playbook_store.load_playbook()) == 1


def test_batch_review_keeps_urls_separate_and_revokes_on_edit(monkeypatch):
    from streamlit.testing.v1 import AppTest
    monkeypatch.setenv(runtime_mode.DEMO_ENV_VAR, "true")
    app = AppTest.from_string("""
import streamlit as st
import pandas as pd
import profile_state
from components import letters
profile_state.sync_profile(st.session_state, dict(full_name="Test Person", email="test@example.org",
                                                city="Sample", state="CA", country="US"))
st.session_state.setdefault("listed_confirmed", {})
letters.render(pd.DataFrame([dict(broker_name=b, compliance_email="", optout_url="", notes="", search_url="")
                             for b in ("Alpha", "Beta")]))
""").run()
    app.toggle[0].set_value(True).run()
    for index, name in enumerate(("alpha", "beta")):
        app.text_input[index].set_value(f"https://{name}.test/listing").run()
        app.checkbox[index].check().run()
    app.checkbox[-1].check().run()
    assert not app.exception
    evidence = app.session_state["broker_evidence"]
    assert "alpha.test" in evidence["Alpha"]["reviewed_text"]
    assert "alpha.test" not in evidence["Beta"]["reviewed_text"]
    assert "beta.test" in evidence["Beta"]["reviewed_text"]
    app.session_state["audit_zip"] = b"old"
    app.text_input[0].set_value("https://alpha.test/new").run()
    assert "Alpha" not in app.session_state["broker_evidence"]
    assert "audit_zip" not in app.session_state
