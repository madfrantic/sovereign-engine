"""Playbook and Tool Radar — local clinic learning, hidden on the hosted demo."""
from components import page_shell

page_shell.setup("Playbook & Tool Radar", "📡")

import streamlit as st

import osint_watchlist
import playbook_store
import runtime_mode

if runtime_mode.is_demo_mode() or not osint_watchlist.watchlist_visible():
    st.info("Playbook and Tool Radar stay on the local clinic install.")
    st.stop()

st.title("📡 Playbook & Tool Radar")
st.caption(
    "Local-only notes on broker workflow friction and OSINT tool limits. "
    "Entries must stay free of client names, emails, phones, and addresses."
)

st.subheader("OSINT tool radar")
watchlist = osint_watchlist.load_watchlist()
st.dataframe(
    [
        {
            "Tool": row["name"],
            "Category": row["category"],
            "Status": row["status"],
            "Last reviewed": row["last_reviewed"],
            "Limits": "; ".join(row.get("known_limits") or []),
        }
        for row in watchlist["tools"]
    ],
    hide_index=True,
    width="stretch",
)

st.subheader("Playbook summary")
summary = playbook_store.summarize_playbook()
st.metric("Logged outcomes", summary["entries"])

left, mid, right = st.columns(3)
with left:
    st.markdown("**Highest-success methods**")
    if summary["highest_success_methods"]:
        st.dataframe(summary["highest_success_methods"], hide_index=True, width="stretch")
    else:
        st.caption("No playbook rows yet.")
with mid:
    st.markdown("**Top failing blockers**")
    if summary["top_failing_blockers"]:
        st.dataframe(summary["top_failing_blockers"], hide_index=True, width="stretch")
    else:
        st.caption("No failed or blocked rows yet.")
with right:
    st.markdown("**Resistant brokers**")
    if summary["resistant_brokers"]:
        st.dataframe(summary["resistant_brokers"], hide_index=True, width="stretch")
    else:
        st.caption("No resistant brokers logged yet.")
