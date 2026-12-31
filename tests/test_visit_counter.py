from types import SimpleNamespace

import admin_auth
import config
import runtime_mode
import usage_metrics
from utils import usage_metrics as visit_metrics
from components import visit_counter


def test_public_visits_exclude_owner_and_reruns(monkeypatch, tmp_path):
    db = str(tmp_path / "usage.db")
    monkeypatch.setattr(config, "USAGE_METRICS_DB_PATH", db)
    monkeypatch.setenv(admin_auth.ADMIN_KEY_ENV, "synthetic-owner-key")
    monkeypatch.setenv(runtime_mode.DEMO_ENV_VAR, "1")
    # A running Streamlit process may still have the pre-counter module cached.
    monkeypatch.delattr(usage_metrics, "PUBLIC_VISIT")
    monkeypatch.setattr(usage_metrics, "EVENTS", tuple(e for e in usage_metrics.EVENTS if e != "public_visit"))
    session = SimpleNamespace(session_state={})
    monkeypatch.setattr(visit_counter, "st", session)
    visit_counter.record(public_page=False)
    assert not usage_metrics.get_counts(db)
    for _ in range(2):
        visit_counter.record()
    assert usage_metrics.get_counts(db)[visit_metrics.PUBLIC_VISIT] == 1
    session.session_state = {}
    visit_counter.record()
    assert usage_metrics.get_counts(db)[visit_metrics.PUBLIC_VISIT] == 2
    session.session_state[admin_auth.AUTHENTICATED_KEY] = True
    visit_counter.record(public_page=False)
    visit_counter.record()
    admin_auth.sign_out(session.session_state)
    visit_counter.record()
    assert usage_metrics.get_counts(db)[visit_metrics.PUBLIC_VISIT] == 1
    session.session_state = {admin_auth.AUTHENTICATED_KEY: True}
    visit_counter.record()
    monkeypatch.setenv(runtime_mode.DEMO_ENV_VAR, "0")
    session.session_state = {}
    visit_counter.record()
    assert usage_metrics.get_counts(db)[visit_metrics.PUBLIC_VISIT] == 1
