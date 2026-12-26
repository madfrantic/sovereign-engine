"""
Per-case Exposure Readiness Card, 45-day statutory clocks, and Action Needed feed.

Read-only summary + direct links to Draft/Queue tabs. Live opt-out submission
remains disabled; staff review drafts or mark requests sent locally.
"""
from __future__ import annotations

from datetime import date

import streamlit as st

import config
import readiness_store
import runtime_mode
import usage_metrics

_MODE_LETTERS = "✉️ Data Broker Deletion"
_MODE_TRACKER = "📬 Opt-Out Tracker"

_BADGE_STYLES = {
    readiness_store.BADGE_NEUTRAL: ("#1D2E4A", "#E8E2D4", "#8A7328"),
    readiness_store.BADGE_AMBER: ("#3B2E10", "#FBBF24", "#D4AF37"),
    readiness_store.BADGE_RED: ("#3B1219", "#FF6B6B", "#FF3B30"),
}


def _switch_to(mode_value: str) -> None:
    st.session_state.pending_nav = mode_value
    st.rerun()


def _badge_html(tier: str, label: str) -> str:
    bg, fg, border = _BADGE_STYLES.get(
        tier, _BADGE_STYLES[readiness_store.BADGE_NEUTRAL]
    )
    return (
        f'<span style="display:inline-block;padding:2px 8px;border-radius:4px;'
        f'font-size:0.82rem;font-weight:600;background:{bg};color:{fg};'
        f'border:1px solid {border};">{label}</span>'
    )


def _record_aggregate_alerts(case_id: str, summary: dict) -> None:
    """Increment zero-PII aggregate counters once per session/case."""
    seen_overdue = st.session_state.setdefault("_rc_overdue_counted", set())
    if any(c["days_remaining"] <= 0 for c in summary["clocks"]) and case_id not in seen_overdue:
        usage_metrics.record_event(config.USAGE_METRICS_DB_PATH, usage_metrics.FOLLOWUP_MISSED)
        seen_overdue.add(case_id)

    seen_relisted = st.session_state.setdefault("_rc_relisted_counted", set())
    if summary["relisted"] > 0 and case_id not in seen_relisted:
        usage_metrics.record_event(config.USAGE_METRICS_DB_PATH, usage_metrics.HANDOFF_REOPENED)
        seen_relisted.add(case_id)


def render(
    *,
    case_id: str | None = None,
    vault_db_path: str | None = None,
    today: date | None = None,
) -> None:
    """Render the per-case Readiness Card, 45-day clocks, and Action Needed feed.

    In hosted demo mode, renders against isolated synthetic Case A / Case B
    fixtures. In local mode, stays hidden unless an active case vault exists.
    """
    is_demo = runtime_mode.is_demo_mode()

    if vault_db_path is not None:
        active_case_id = case_id or "custom"
        active_db_path = vault_db_path
    elif is_demo:
        cases = readiness_store.seed_synthetic_cases(today=today)
        options = list(cases.keys())
        active_case_id = st.selectbox(
            "Active Case (Synthetic Demo)",
            options=options,
            format_func=lambda cid: readiness_store.DEMO_CASE_LABELS.get(cid, cid),
            key="readiness_case_id",
        )
        active_db_path = cases[active_case_id]
    else:
        local_cases = readiness_store.list_local_cases()
        if not local_cases:
            return
        if case_id and case_id in local_cases:
            active_case_id = case_id
        else:
            active_case_id = st.selectbox(
                "Active Case Vault",
                options=local_cases,
                key="readiness_case_id",
            )
        active_db_path = readiness_store.case_vault_path(active_case_id)

    summary = readiness_store.get_readiness_summary(active_db_path, today=today)
    feed = readiness_store.get_action_needed_feed(active_db_path, today=today, limit=5)
    _record_aggregate_alerts(active_case_id, summary)

    with st.container(border=True):
        st.markdown("#### 🛡️ Exposure Readiness")
        if is_demo:
            st.caption("Synthetic clinic case fixture — isolated per browser session.")
        else:
            st.caption(f"Case `{active_case_id}` — local SQLite vault.")

        st.caption(summary.get("scope_label") or "0 brokers · 0 fields")
        st.markdown("##### Scope & Limits")
        st.caption(
            "In scope: people-search and public-record broker drafts + 45-day follow-up tracking. "
            "Out of scope (manual/counsel): credit bureaus (Equifax/Experian/TransUnion), "
            "ad/health-inference networks, dark web, and NY Clean Slate (CPL 160.57) legal eligibility."
        )

        # A. 4-Stage Exposure Readiness Card
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Listings Found", summary["found"])
        c2.metric("Drafts Pending Review", summary["draft_pending"])
        c3.metric("Sent · 45-Day Clock Running", summary["sent_waiting"])
        c4.metric(
            "Cleared / Escalated",
            f"{summary['cleared']} / {summary['escalated']}",
            help=f"Cleared: {summary['cleared']} · Manual: {summary['needs_manual']} · Relisted: {summary['relisted']}",
        )

        # B. Statutory 45-Day Clock Badges
        if summary["clocks"]:
            st.markdown("##### ⏱️ 45-Day Statutory Clocks")
            for clock in summary["clocks"]:
                broker_label = clock["broker_slug"].replace("_", " ").replace("-", " ").title()
                badge = _badge_html(clock["badge_tier"], clock["badge_label"])
                st.markdown(
                    f"**{broker_label}** (due {clock['due_at']}) &nbsp; {badge}",
                    unsafe_allow_html=True,
                )

        # C. Plain-English Action Needed Feed (max 5 rows)
        st.markdown("##### 📋 Action Needed")
        if not feed:
            st.caption("No broker items currently require staff review or follow-up.")
        else:
            for idx, item in enumerate(feed):
                col_msg, col_btn = st.columns([4, 1.6])
                col_msg.markdown(
                    f"{_badge_html(item['badge_tier'], item['badge_label'])} &nbsp; {item['message']}",
                    unsafe_allow_html=True,
                )
                if item["status"] == "DRAFT_PENDING":
                    btn_col1, btn_col2 = col_btn.columns(2)
                    if btn_col1.button(
                        "Review Draft",
                        key=f"rc_review_{active_case_id}_{item['broker_slug']}_{idx}",
                        use_container_width=True,
                    ):
                        _switch_to(_MODE_LETTERS)
                    if btn_col2.button(
                        "Mark Sent",
                        key=f"rc_sent_{active_case_id}_{item['broker_slug']}_{idx}",
                        use_container_width=True,
                    ):
                        readiness_store.mark_sent(
                            active_db_path,
                            item["broker_slug"],
                            sent_at=(today or date.today()).isoformat(),
                        )
                        usage_metrics.record_event(
                            config.USAGE_METRICS_DB_PATH,
                            usage_metrics.MINUTES_TO_REVIEWED_REQUEST,
                        )
                        st.rerun()
                else:
                    if col_btn.button(
                        "Review Draft",
                        key=f"rc_open_{active_case_id}_{item['broker_slug']}_{idx}",
                        use_container_width=True,
                    ):
                        _switch_to(_MODE_LETTERS if item["status"] != "SENT_WAITING" else _MODE_TRACKER)

        st.caption(
            "Live auto-submission is disabled — staff review drafts and mark requests sent manually. "
            "Data-broker removal status is separate from NY Clean Slate (CPL § 160.57) sealing eligibility."
        )
