"""Tests for SE-P1-04: Per-Case Readiness Card, 45-Day Statutory Clocks & Action-Needed Feed."""
from __future__ import annotations

import os
import sys
from datetime import date

import pytest
from streamlit.testing.v1 import AppTest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
APP_PATH = os.path.join(ROOT, "app.py")
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
UTILS_DIR = os.path.join(ROOT, "utils")
if UTILS_DIR not in sys.path:
    sys.path.insert(0, UTILS_DIR)

import config  # noqa: E402
import database  # noqa: E402
import readiness_store  # noqa: E402
import runtime_mode  # noqa: E402
import usage_metrics  # noqa: E402


# ---------------------------------------------------------------------------
# 1. Clock math & badge thresholds
# ---------------------------------------------------------------------------

def test_clock_math_45_days_and_badges(tmp_path):
    db = readiness_store.case_vault_path("case_clock", base_dir=tmp_path)
    readiness_store.upsert_broker_status(
        db,
        "spokeo",
        "SENT_WAITING",
        sent_at="2026-11-01",
    )
    rows = readiness_store.get_broker_statuses(db)
    assert len(rows) == 1
    assert rows[0]["due_at"] == "2026-12-16"

    # > 10 days left -> Neutral
    tier_neutral, label_neutral = readiness_store.format_clock_badge(
        "2026-12-16", today=date(2026, 11, 14)
    )
    assert tier_neutral == readiness_store.BADGE_NEUTRAL
    assert "32 days remaining" in label_neutral

    # 1-10 days left -> Amber ("Due in 6 days")
    tier_amber, label_amber = readiness_store.format_clock_badge(
        "2026-12-16", today=date(2026, 12, 10)
    )
    assert tier_amber == readiness_store.BADGE_AMBER
    assert "Due in 6 days" in label_amber

    # <= 0 days left -> Red ("Overdue by 3 days — prepare follow-up")
    tier_red, label_red = readiness_store.format_clock_badge(
        "2026-12-16", today=date(2026, 12, 19)
    )
    assert tier_red == readiness_store.BADGE_RED
    assert "Overdue by 3 days" in label_red


# ---------------------------------------------------------------------------
# 2. Feed ordering & 5-row cap
# ---------------------------------------------------------------------------

def test_feed_ordering_overdue_and_relisted_above_draft_pending(tmp_path):
    db = readiness_store.case_vault_path("case_order", base_dir=tmp_path)
    today = date(2026, 12, 19)

    readiness_store.upsert_broker_status(db, "radaris", "DRAFT_PENDING")
    readiness_store.upsert_broker_status(db, "mylife", "NEEDS_MANUAL", blocker_reason="CAPTCHA_STOP")
    readiness_store.upsert_broker_status(
        db, "spokeo", "SENT_WAITING", sent_at="2026-11-12"  # due 2026-12-27 (8d left)
    )
    readiness_store.upsert_broker_status(db, "beenverified", "RELISTED")
    readiness_store.upsert_broker_status(
        db, "whitepages", "SENT_WAITING", sent_at="2026-11-01"  # due 2026-12-16 (-3d)
    )
    readiness_store.upsert_broker_status(db, "intelius", "DRAFT_PENDING")

    feed = readiness_store.get_action_needed_feed(db, today=today, limit=5)
    assert len(feed) == 5

    slugs = [item["broker_slug"] for item in feed]
    assert slugs[0] == "whitepages"    # overdue SENT_WAITING
    assert slugs[1] == "beenverified"  # RELISTED
    assert slugs[2] == "spokeo"        # expiring SENT_WAITING
    assert slugs[3] == "mylife"        # NEEDS_MANUAL
    assert slugs[4] in ("intelius", "radaris")  # DRAFT_PENDING


# ---------------------------------------------------------------------------
# 3. Re-exposure detection preserves prior hash & timestamp
# ---------------------------------------------------------------------------

def test_reexposure_detection_preserves_prior_hash_and_timestamp(tmp_path):
    db = readiness_store.case_vault_path("case_relist", base_dir=tmp_path)
    old_hash = readiness_store.compute_listing_hash("Jordan Vale Sacramento CA 95814")
    old_ts = "2026-11-15T10:00:00Z"

    readiness_store.upsert_broker_status(
        db,
        "spokeo",
        "CLEARED",
        listing_hash=old_hash,
        last_checked_at=old_ts,
    )

    new_hash = readiness_store.compute_listing_hash("Jordan Vale Sacramento CA 95814 Relisted")
    updated = readiness_store.reverify_cleared_broker(
        db,
        "spokeo",
        new_hash,
        identifiers_match=True,
        checked_at="2026-12-20T09:30:00Z",
    )

    assert updated["status"] == "RELISTED"
    assert updated["listing_hash"] == new_hash
    assert updated["last_checked_at"] == "2026-12-20T09:30:00Z"
    assert updated["prior_listing_hash"] == old_hash
    assert updated["prior_checked_at"] == old_ts


# ---------------------------------------------------------------------------
# 4. Case isolation & path safety
# ---------------------------------------------------------------------------

def test_case_isolation_between_case_a_and_case_b(tmp_path):
    cases = readiness_store.seed_synthetic_cases(base_dir=tmp_path, today=date(2026, 12, 19))
    case_a_db = cases["case_a"]
    case_b_db = cases["case_b"]

    assert case_a_db != case_b_db
    assert readiness_store.case_review_queue_path("case_a", base_dir=tmp_path) != (
        readiness_store.case_review_queue_path("case_b", base_dir=tmp_path)
    )

    a_summary = readiness_store.get_readiness_summary(case_a_db, today=date(2026, 12, 19))
    b_summary = readiness_store.get_readiness_summary(case_b_db, today=date(2026, 12, 19))

    assert a_summary["relisted"] == 1
    assert b_summary["relisted"] == 0
    assert a_summary["needs_manual"] == 1
    assert b_summary["needs_manual"] == 0

    a_slugs = {item["broker_slug"] for item in readiness_store.get_action_needed_feed(case_a_db, today=date(2026, 12, 19))}
    b_slugs = {item["broker_slug"] for item in readiness_store.get_action_needed_feed(case_b_db, today=date(2026, 12, 19))}
    assert a_slugs.isdisjoint(b_slugs)


def test_case_id_rejects_path_traversal():
    with pytest.raises(ValueError):
        readiness_store.validate_case_id("../etc/passwd")
    with pytest.raises(ValueError):
        readiness_store.validate_case_id("case/a")


# ---------------------------------------------------------------------------
# 5. Guardrails & UI Render (Demo Case A -> Case B switching)
# ---------------------------------------------------------------------------

def test_guardrails_forbidden_copy_absent():
    from pathlib import Path

    for rel in ("components/readiness_card.py", "utils/readiness_store.py"):
        text = (Path(ROOT) / rel).read_text().lower()
        for forbidden in ("100% removed", "guaranteed", "legally binding"):
            assert forbidden not in text, f"Forbidden phrase {forbidden!r} found in {rel}"


def test_app_render_demo_case_switching_isolated(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "TRACKER_DB_PATH", str(tmp_path / "tracker.db"))
    monkeypatch.setattr(config, "USAGE_METRICS_DB_PATH", str(tmp_path / "usage.db"))
    monkeypatch.setenv("SOVEREIGN_ENGINE_DEMO_MODE", "1")
    runtime_mode.reset_fallback_db_path()
    database.lock_vault()

    app = AppTest.from_file(APP_PATH, default_timeout=60)
    app.run()
    assert not app.exception

    # Case A is selected by default in demo mode
    assert app.selectbox(key="readiness_case_id").value == "case_a"
    markdown_a = "\n".join(m.value for m in app.markdown)
    assert "Whitepages" in markdown_a
    assert "Intelius" not in markdown_a

    # Switch to Case B -> Case A's brokers disappear
    app.selectbox(key="readiness_case_id").set_value("case_b").run()
    assert not app.exception
    markdown_b = "\n".join(m.value for m in app.markdown)
    assert "Peoplefinder" in markdown_b
    assert "Whitepages" not in markdown_b
    assert "Beenverified" not in markdown_b

    # Verify zero PII in usage_metrics
    counts = usage_metrics.get_counts(str(tmp_path / "usage.db"))
    assert set(counts.keys()).issubset(set(usage_metrics.EVENTS))
