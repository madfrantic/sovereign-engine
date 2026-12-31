"""Count hosted public sessions once and exclude identified owner sessions."""
import streamlit as st

import admin_auth
import config
import runtime_mode
from utils import usage_metrics


def record(*, public_page=True):
    if not runtime_mode.is_demo_mode():
        return
    state = st.session_state
    previous = state.get("_visit_counter_state")
    if previous == "owner":
        return
    if admin_auth.is_authenticated(state):
        if previous == "counted":
            usage_metrics.record_event(config.USAGE_METRICS_DB_PATH, usage_metrics.PUBLIC_VISIT, -1)
        state["_visit_counter_state"] = "owner"
    elif public_page and previous is None:
        usage_metrics.record_event(config.USAGE_METRICS_DB_PATH, usage_metrics.PUBLIC_VISIT)
        state["_visit_counter_state"] = "counted"
