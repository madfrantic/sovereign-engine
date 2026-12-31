"""Select local storage before any case data or download widget is loaded."""
import streamlit as st

import readiness_store
import runtime_mode


def activate(state, case_id):
    if state.get("_active_case") == case_id:
        return
    # Discard even unrecognized widget keys, including uploaded files and drafts.
    keep = {"_vault_unlocked", "_usage_session_counted", "runtime_override",
            "runtime_override_explicit", "_runtime_startup_default_applied"}
    for key in list(state):
        if key not in keep:
            del state[key]
    state["_active_case"] = case_id


def _changed():
    activate(st.session_state, st.session_state["_case_picker"] or None)


def render():
    if runtime_mode.is_demo_mode():
        return
    cases = readiness_store.list_local_cases()
    active = st.session_state.get("_active_case")
    if active and active not in cases:
        activate(st.session_state, None)
        st.rerun()
    if cases:
        options = ["", *cases]
        st.sidebar.selectbox(
            "Active Case Vault", options, index=options.index(active or ""),
            format_func=lambda cid: cid or "Installation workspace",
            key="_case_picker", on_change=_changed,
        )
