"""Regressions for the defects found in the SE-P1-06 cloud review."""
import os
import sqlite3

import pytest
from fastapi.testclient import TestClient
from streamlit.testing.v1 import AppTest

import api.main as api_main
import config
import database
import profile_state
import readiness_store
import review_queue
import runtime_mode
import spokeo_automation
import tracker

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
URL = "https://www.spokeo.com/Alex-Rivera/p1"

LETTERS = """
import pandas as pd
import streamlit as st
from components import letters
st.session_state.setdefault("listed_confirmed", {})
if st.session_state.get("page", "letters") == "letters":
    letters.render(pd.DataFrame([
        dict(broker_name=b, compliance_email="", optout_url="", notes="", search_url=s)
        for b, s in (("Spokeo", "https://www.spokeo.com/"), ("MyLife", "https://www.mylife.com/"),
                     ("NoLink", ""))]))
"""

RESULTS = """
import pandas as pd
from components import results
results.render(pd.DataFrame([dict(
    broker_name="Spokeo", compliance_email="", optout_url="", notes="",
    search_url="https://www.spokeo.com/", automated_search=True, last_verified="")]))
"""


def _profile(name="Alex Rivera"):
    return {"full_name": name, "email": "alex@example.invalid", "city": "Los Angeles", "state": "CA"}


def _app(script, monkeypatch, state=None):
    monkeypatch.setenv(runtime_mode.DEMO_ENV_VAR, "0")
    app = AppTest.from_string(script, default_timeout=60)
    app.session_state["profile"] = _profile()
    for key, value in (state or {}).items():
        app.session_state[key] = value
    return app


def _captured(broker="Spokeo", name="Alex Rivera"):
    state = {"profile": _profile(name)}
    profile_state.remember_record_url(state, broker, URL)
    return {"captured_record_urls": state["captured_record_urls"]}


def _url_box(app, broker):
    return next(t for t in app.text_input if t.label == f"Record URL for {broker}")


# 1 -- captured URL reaches the Letters page
def test_captured_url_prefills_only_its_own_broker(monkeypatch):
    app = _app(LETTERS, monkeypatch, _captured()).run()
    assert not app.exception
    assert _url_box(app, "Spokeo").value == URL
    # Prefilling never counts as the staff member's verification.
    assert not any(c.value for c in app.checkbox)
    app.selectbox[0].set_value("MyLife").run()
    assert _url_box(app, "MyLife").value == ""


def test_captured_url_is_not_offered_for_another_person(monkeypatch):
    app = _app(LETTERS, monkeypatch, _captured(name="Someone Else")).run()
    assert _url_box(app, "Spokeo").value == ""


def test_edited_url_survives_leaving_the_page(monkeypatch):
    app = _app(LETTERS, monkeypatch, _captured()).run()
    _url_box(app, "Spokeo").set_value(URL + "-fixed").run()
    app.session_state["page"] = "elsewhere"
    app.run()
    app.session_state["page"] = "letters"
    app.run()
    assert _url_box(app, "Spokeo").value == URL + "-fixed"


# 1 + 2 -- the dashboard hands the URL over and explains a manual search
def test_autosearch_warns_on_manual_search_and_stores_the_url(monkeypatch):
    def fake(name, location, on_manual_search=None):
        on_manual_search()
        return {"outcome": "closed", "record_url": URL}

    monkeypatch.setattr(spokeo_automation, "run_search_and_wait", fake)
    monkeypatch.setattr(runtime_mode, "browser_automation_enabled", lambda: True)
    app = _app(RESULTS, monkeypatch, {"listed_confirmed": {}}).run()
    app.button(key="autosearch_Spokeo").click().run()
    assert not app.exception
    assert any("Search by hand in the open Chrome window" in w.value for w in app.warning)
    state = {"profile": _profile(), "captured_record_urls": app.session_state["captured_record_urls"]}
    assert profile_state.captured_record_url(state, "Spokeo") == URL


# 3 + 4 -- Settings copy and password status
@pytest.mark.parametrize("case", [None, "alpha"])
def test_settings_scope_copy_and_password_status(monkeypatch, tmp_path, case):
    monkeypatch.setenv(runtime_mode.DEMO_ENV_VAR, "0")
    monkeypatch.setattr(config, "_ROOT", str(tmp_path))
    monkeypatch.setattr(config, "TRACKER_DB_PATH", str(tmp_path / "tracker.db"))
    readiness_store.init_case_db(readiness_store.case_vault_path("alpha"))
    database.lock_vault()
    database.unlock_vault("settings-test-password", config.TRACKER_DB_PATH)
    app = AppTest.from_file(os.path.join(ROOT, "pages", "9_Settings.py"), default_timeout=60)
    app.session_state["_vault_unlocked"] = True
    app.session_state["runtime_override"] = runtime_mode.OVERRIDE_DESKTOP
    app.session_state["runtime_override_explicit"] = True
    if case:
        app.session_state["_active_case"] = case
    app.run()
    database.lock_vault()
    assert not app.exception
    assert any("Master password set: **yes**" in m.value for m in app.markdown)
    captions = " ".join(c.value for c in app.caption)
    assert "installation workspace only" in captions
    assert ("not scheduled for case vaults" in captions) is bool(case)


# 5 -- non-ASCII API keys
def test_non_ascii_api_keys_are_compared_not_crashed_on(monkeypatch):
    client = TestClient(api_main.app, raise_server_exceptions=False)
    path = "/api/optout/brokers"
    monkeypatch.setenv("API_KEY", "plain-key")
    assert client.get(path, headers={"X-API-Key": "clé".encode()}).status_code == 401
    monkeypatch.setenv("API_KEY", "clé")
    assert client.get(path, headers={"X-API-Key": "wrong"}).status_code == 401
    assert client.get(path, headers={"X-API-Key": "clé".encode()}).status_code == 200


# 6 -- batch mode search links
def test_batch_mode_links_to_each_brokers_search(monkeypatch):
    app = _app(LETTERS, monkeypatch).run()
    app.toggle[0].set_value(True).run()
    assert not app.exception
    links = {e.proto.label: e.proto.url for e in app.get("link_button")}
    assert links == {"Search Spokeo": "https://www.spokeo.com/", "Search MyLife": "https://www.mylife.com/"}
    assert any("No search link on file for NoLink" in c.value for c in app.caption)


# 7 + 8 -- every store recovers when its file is replaced mid-process
STORES = {
    "requests": lambda db: tracker.add_request(db, "Spokeo", "Email", 45),
    "review_items": lambda db: review_queue.add_item(db, "Spokeo", "optout", review_queue.CAPTCHA),
    "case_broker_status": readiness_store.init_case_db,
}
OLD_SCHEMAS = {
    "requests": "CREATE TABLE requests (id INTEGER PRIMARY KEY, broker_name TEXT, channel TEXT, "
                "date_sent TEXT, response_window_days INTEGER, status TEXT, notes TEXT)",
    "review_items": "CREATE TABLE review_items (id INTEGER PRIMARY KEY, target TEXT, task_type TEXT, "
                    "reason TEXT, note TEXT, status TEXT, created_at TEXT, resolved_at TEXT)",
    "case_broker_status": "CREATE TABLE case_broker_status (id INTEGER PRIMARY KEY, broker_slug TEXT, "
                          "status TEXT, listing_url TEXT, listing_hash TEXT, sent_at TEXT, due_at TEXT, "
                          "last_checked_at TEXT, blocker_reason TEXT, updated_at TEXT)",
}


@pytest.mark.parametrize("table", STORES)
@pytest.mark.parametrize("replacement", ["unrelated", "older"])
def test_store_recovers_after_live_file_swap(tmp_path, table, replacement):
    path = tmp_path / "vault.db"
    STORES[table](str(path))
    with sqlite3.connect(path) as conn:
        expected = {r[1] for r in conn.execute(f"PRAGMA table_info({table})")}
    conn.close()

    swap = tmp_path / "swap.db"
    with sqlite3.connect(swap) as conn:
        conn.execute("CREATE TABLE other (id INTEGER)" if replacement == "unrelated" else OLD_SCHEMAS[table])
    conn.close()
    os.replace(swap, path)

    STORES[table](str(path))
    with sqlite3.connect(path) as conn:
        assert {r[1] for r in conn.execute(f"PRAGMA table_info({table})")} == expected
    conn.close()
