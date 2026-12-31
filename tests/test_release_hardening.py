"""Targeted regression tests for P1/P2 release hardening fixes."""
import asyncio
import json
import sqlite3
import sys
import types
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient

import api.main as api_main
import demo_data
import optout_engine
import readiness_store
import review_queue
import sovereign_engine
import spokeo_automation
import tracker


def test_sqlite_wal_and_ddl_once_guard(tmp_path, monkeypatch):
    """Stores enable WAL and skip schema work once the table is current."""
    tracker_db = str(tmp_path / "tracker.db")
    tracker.add_request(tracker_db, "Spokeo", "Email", 45)
    with sqlite3.connect(tracker_db) as conn:
        mode = conn.execute("PRAGMA journal_mode;").fetchone()[0]
    assert mode.lower() == "wal"

    readiness_db = str(tmp_path / "readiness.db")
    readiness_store.init_case_db(readiness_db)

    rq_db = str(tmp_path / "review.db")
    review_queue.add_item(rq_db, "Spokeo", "optout", review_queue.CAPTCHA)

    for store in (tracker, readiness_store, review_queue):
        monkeypatch.setattr(store, "_init_schema", MagicMock(side_effect=AssertionError("redundant DDL")))
    tracker.get_all_requests(tracker_db)
    readiness_store.init_case_db(readiness_db)
    review_queue.add_item(rq_db, "MyLife", "optout", review_queue.CAPTCHA)
    monkeypatch.undo()

    demo_db = str(tmp_path / "demo.db")
    summary = demo_data.seed_demo_campaign(demo_db)
    assert summary["requests"] > 0


def test_api_error_sanitization_review_503_and_reaper(monkeypatch):
    """API sanitizes 500/502 errors, maps ValueError to 503, and spares running jobs."""
    monkeypatch.delenv("API_KEY", raising=False)
    client = TestClient(api_main.app)

    # /api/sites?refresh=true sanitizes internal exception message
    monkeypatch.setattr(
        api_main.site_registry,
        "ensure_registry",
        lambda *args, **kwargs: (_ for _ in ()).throw(RuntimeError("secret-token-leak")),
    )
    resp = client.get("/api/sites?refresh=true")
    assert resp.status_code == 502
    assert resp.json()["detail"] == "registry refresh failed"
    assert "secret-token-leak" not in resp.text

    # /api/review and /api/review/{id}/resolve map ValueError to 503
    monkeypatch.setattr(
        api_main,
        "current_review_queue_db",
        lambda: (_ for _ in ()).throw(ValueError("Case storage unavailable")),
    )
    assert client.get("/api/review").status_code == 503
    assert client.post("/api/review/1/resolve").status_code == 503

    # _reap_jobs skips STATUS_RUNNING even when over MAX_JOBS
    jobs = {}
    for i in range(api_main.MAX_JOBS + 5):
        jobs[f"run_{i}"] = {"status": api_main.STATUS_RUNNING, "_created": float(i)}
    jobs["done_old"] = {"status": api_main.STATUS_DONE, "_created": -1.0}
    api_main._reap_jobs(jobs)
    assert "done_old" not in jobs
    assert all(k in jobs for k in jobs if k.startswith("run_"))


def test_api_key_compare_digest(monkeypatch):
    """require_api_key enforces X-API-Key via constant-time comparison."""
    monkeypatch.setenv("API_KEY", "top-secret-key")
    client = TestClient(api_main.app)
    assert client.get("/api/optout/brokers").status_code == 401
    assert client.get("/api/optout/brokers", headers={"X-API-Key": "wrong"}).status_code == 401
    assert client.get("/api/optout/brokers", headers={"X-API-Key": "top-secret-key"}).status_code == 200


def test_spokeo_automation_missing_search_box_waits_for_the_human(monkeypatch):
    """Missing search input keeps Chrome open, tells the user, and still captures."""
    fake_page = MagicMock()
    fake_page.query_selector.return_value = None
    fake_page.url = "https://www.spokeo.com/"
    events = []

    def wait(ms):
        # URL changes only reach the sync API while a Playwright call runs.
        if "warned" in events:
            events.append("waited")
            if events.count("waited") == 1:
                fake_page.url = "https://www.spokeo.com/Alex-Rivera/p1"
            else:
                fake_page.is_closed.return_value = True
                raise RuntimeError("page closed")

    fake_page.wait_for_timeout.side_effect = wait
    fake_btn = MagicMock()
    fake_btn.count.return_value = 0
    fake_page.locator.return_value.get_by_text.return_value = fake_btn

    fake_browser = MagicMock()
    fake_browser.is_connected.return_value = True
    fake_browser.new_page.return_value = fake_page

    fake_p = MagicMock()
    fake_p.chromium.launch.return_value = fake_browser
    fake_cm = MagicMock()
    fake_cm.__enter__.return_value = fake_p
    fake_cm.__exit__.return_value = False

    monkeypatch.setattr(spokeo_automation, "sync_playwright", lambda: fake_cm)
    result = spokeo_automation.run_search_and_wait(
        "Alex Rivera", "Los Angeles, CA", on_manual_search=lambda: events.append("warned"))
    assert events == ["warned", "waited", "waited"]
    assert result == {"outcome": "closed", "record_url": "https://www.spokeo.com/Alex-Rivera/p1"}
    fake_page.locator.assert_called_with("button, [role='button']")
    fake_browser.close.assert_called_once()


def test_optout_engine_uses_wait_for_selector_and_playwright_timeout(monkeypatch):
    """ExampleBrokerAutomator waits for firstName selector and handles Playwright TimeoutError."""
    class FakePlaywrightTimeout(Exception):
        pass

    fake_pw_sync = types.ModuleType("playwright.sync_api")
    fake_pw_sync.TimeoutError = FakePlaywrightTimeout
    fake_pw_pkg = types.ModuleType("playwright")
    fake_pw_pkg.sync_api = fake_pw_sync
    monkeypatch.setitem(sys.modules, "playwright", fake_pw_pkg)
    monkeypatch.setitem(sys.modules, "playwright.sync_api", fake_pw_sync)

    fake_page = MagicMock()
    fake_page.get_by_text.return_value.click.side_effect = FakePlaywrightTimeout("no popup")

    automator = optout_engine.ExampleBrokerAutomator(
        {"first_name": "Alex", "last_name": "Rivera"},
        "proxy@example.invalid",
    )
    res = automator.run(fake_page)
    assert res["status"] == "simulated_success"
    fake_page.wait_for_selector.assert_called_once_with("input[name='firstName']", timeout=5000)


def test_cli_max_sites_validation_and_clean_error(monkeypatch, capsys):
    """CLI rejects --max-sites < 1 and returns clean JSON error on runtime failure."""
    parser = sovereign_engine.build_parser()
    with pytest.raises(SystemExit) as exc_info:
        parser.parse_args(["--username", "alice", "--max-sites", "0"])
    assert exc_info.value.code == 2
    capsys.readouterr()

    async def boom(_args):
        raise RuntimeError("boom-cli")

    monkeypatch.setattr(sys, "argv", ["sovereign-engine", "--agent-stats"])
    monkeypatch.setattr(sovereign_engine, "run", boom)
    rc = sovereign_engine.main()
    assert rc == 1
    err = json.loads(capsys.readouterr().err)
    assert "boom-cli" in err["error"]
