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

brokers = playbook_store.broker_slugs()
if brokers:
    with st.form("record_outcome"):
        st.subheader("Record a workflow outcome")
        broker = st.selectbox("Broker", brokers)
        method = st.selectbox("Method", playbook_store.METHODS)
        outcome = st.selectbox("Outcome", sorted(playbook_store.VALID_OUTCOMES))
        blocker = st.selectbox("Blocker", ["NONE", *sorted(playbook_store.VALID_BLOCKERS - {"NONE"})])
        if st.form_submit_button("Save outcome"):
            playbook_store.append_playbook_entry(dict(
                broker_slug=broker, method_or_tool=method, outcome=outcome, blocker_code=blocker))
            st.success("Outcome saved.")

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
