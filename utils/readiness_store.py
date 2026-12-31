"""
Per-case readiness ledger, 45-day statutory clocks, and action-needed feed.

Each client case lives in its own isolated directory:
    data/cases/<case_id>/vault.db
    data/cases/<case_id>/review_queue.db

In hosted demo mode, per-session temp directories isolate each visitor's
synthetic Case A and Case B fixtures from every other visitor.
"""
from __future__ import annotations

import hashlib
import re
import tempfile
from contextlib import contextmanager
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import config
import runtime_mode

VALID_STATUSES = (
    "FOUND",
    "DRAFT_PENDING",
    "SENT_WAITING",
    "NEEDS_MANUAL",
    "CLEARED",
    "RELISTED",
)

BADGE_NEUTRAL = "neutral"
BADGE_AMBER = "amber"
BADGE_RED = "red"

BLIND_BLAST_MESSAGE = (
    "Verify an active listing first. Sovereign Engine does not send blind "
    "opt-outs that expose client PII to brokers that do not hold it."
)

_CASE_ID_RE = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}$")

_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS case_broker_status (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    broker_slug       TEXT NOT NULL,
    status            TEXT NOT NULL CHECK (status IN (
                          'FOUND',
                          'DRAFT_PENDING',
                          'SENT_WAITING',
                          'NEEDS_MANUAL',
                          'CLEARED',
                          'RELISTED'
                      )),
    listing_url       TEXT,
    listing_hash      TEXT,
    exposed_fields    TEXT,
    staff_verified_match INTEGER NOT NULL DEFAULT 0,
    sent_at           TEXT,
    due_at            TEXT,
    last_checked_at   TEXT,
    blocker_reason    TEXT,
    prior_listing_hash TEXT,
    prior_checked_at  TEXT,
    updated_at        TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_broker_status_due
    ON case_broker_status(status, due_at);
"""


def validate_case_id(case_id: str) -> str:
    """Validate and return a safe case_id slug (no path traversal)."""
    cleaned = (case_id or "").strip()
    if not _CASE_ID_RE.match(cleaned):
        raise ValueError(
            f"Invalid case_id {case_id!r}. Must be 1-64 alphanumeric, '-' or '_' characters."
        )
    return cleaned


def case_dir(case_id: str, base_dir: str | Path | None = None) -> Path:
    """Return the isolated directory for `case_id`."""
    safe_id = validate_case_id(case_id)
    if base_dir is not None:
        return Path(base_dir) / "data" / "cases" / safe_id
    if runtime_mode.is_demo_mode():
        stem = Path(runtime_mode.db_path()).stem
        return Path(tempfile.gettempdir()) / f"{stem}_cases" / safe_id
    return Path(config._ROOT) / "data" / "cases" / safe_id


def case_vault_path(case_id: str, base_dir: str | Path | None = None) -> str:
    """Return `data/cases/<case_id>/vault.db`."""
    return str(case_dir(case_id, base_dir=base_dir) / "vault.db")


def case_review_queue_path(case_id: str, base_dir: str | Path | None = None) -> str:
    """Return `data/cases/<case_id>/review_queue.db`."""
    return str(case_dir(case_id, base_dir=base_dir) / "review_queue.db")


def list_local_cases(base_dir: str | Path | None = None) -> list[str]:
    """Return sorted case IDs that have an initialized vault.db in local mode."""
    root = (Path(base_dir) if base_dir is not None else Path(config._ROOT)) / "data" / "cases"
    if not root.exists():
        return []
    return sorted(
        p.name for p in root.iterdir()
        if p.is_dir() and not p.is_symlink() and (p / "vault.db").is_file() and not (p / "vault.db").is_symlink() and _CASE_ID_RE.match(p.name)
    )


_MIGRATED_COLUMNS = {
    "prior_listing_hash", "prior_checked_at", "exposed_fields", "staff_verified_match",
}


def _init_schema(conn) -> None:
    conn.executescript(_SCHEMA_SQL)
    existing_cols = {
        row["name"] for row in conn.execute("PRAGMA table_info(case_broker_status)")
    }
    if "prior_listing_hash" not in existing_cols:
        conn.execute("ALTER TABLE case_broker_status ADD COLUMN prior_listing_hash TEXT")
    if "prior_checked_at" not in existing_cols:
        conn.execute("ALTER TABLE case_broker_status ADD COLUMN prior_checked_at TEXT")
    if "exposed_fields" not in existing_cols:
        conn.execute("ALTER TABLE case_broker_status ADD COLUMN exposed_fields TEXT")
    if "staff_verified_match" not in existing_cols:
        conn.execute(
            "ALTER TABLE case_broker_status ADD COLUMN staff_verified_match INTEGER NOT NULL DEFAULT 0"
        )


@contextmanager
def _connect(db_path: str):
    """One place that opens, creates or migrates, and always closes the connection."""
    import database

    with database.connect_store(db_path, "case_broker_status", _MIGRATED_COLUMNS, _init_schema) as conn:
        yield conn


def init_case_db(db_path: str) -> None:
    """Initialize the case_broker_status table and indexes in `db_path`."""
    with _connect(db_path):
        pass


def listing_is_verified(
    listing_url: str | None = None,
    staff_verified_match: bool = False,
) -> bool:
    """True only when a person confirmed the match.

    A URL is supporting evidence, never confirmation: a valid URL alone does
    not qualify, and a malformed one disqualifies a confirmed match.
    """
    from validators import is_valid_url
    if listing_url is not None and not isinstance(listing_url, str):
        return False
    url = (listing_url or "").strip()
    return staff_verified_match is True and (not url or is_valid_url(url))


def require_verified_listing(
    listing_url: str | None = None,
    staff_verified_match: bool = False,
) -> None:
    """Block draft packets that would blast PII at an unverified broker."""
    if not listing_is_verified(listing_url, staff_verified_match):
        raise ValueError(BLIND_BLAST_MESSAGE)


def parse_exposed_fields(raw) -> list[str]:
    """Normalize exposed-field storage into a distinct list of field names."""
    if raw is None or raw == "":
        return []
    if isinstance(raw, (list, tuple)):
        values = raw
    else:
        text = str(raw).strip()
        if text.startswith("["):
            try:
                import json
                values = json.loads(text)
            except Exception:
                values = [part.strip() for part in text.split(",")]
        else:
            values = [part.strip() for part in text.split(",")]
    seen = []
    for value in values:
        name = str(value).strip()
        if name and name not in seen:
            seen.append(name)
    return seen


def format_scope_label(distinct_brokers: int, exposed_fields: int, unknown: int = 0) -> str:
    """Honest scope line: sources stay separate from field counts."""
    broker_word = "broker" if distinct_brokers == 1 else "brokers"
    field_word = "field" if exposed_fields == 1 else "fields"
    label = f"{distinct_brokers} {broker_word} · {exposed_fields} {field_word}"
    return f"{label} · {unknown} with unknown field counts" if unknown else label


def compute_listing_hash(normalized_text: str) -> str:
    """Compute SHA-256 hex digest of normalized listing text."""
    collapsed = " ".join((normalized_text or "").split()).lower()
    return hashlib.sha256(collapsed.encode("utf-8")).hexdigest()


def _parse_iso_date(value: str) -> date:
    raw = (value or "").strip()
    if "T" in raw:
        raw = raw.split("T", 1)[0]
    return date.fromisoformat(raw[:10])


def compute_due_at(
    sent_at: str,
    window_days: int = config.CCPA_RESPONSE_WINDOW_DAYS,
) -> str:
    """Compute ISO-8601 date (`YYYY-MM-DD`) `window_days` after `sent_at`."""
    sent_date = _parse_iso_date(sent_at)
    return (sent_date + timedelta(days=window_days)).isoformat()


def compute_days_remaining(due_at: str, today: date | None = None) -> int:
    """Days remaining until `due_at` relative to `today` (defaults to date.today())."""
    ref_today = today or date.today()
    due_date = _parse_iso_date(due_at)
    return (due_date - ref_today).days


def format_clock_badge(due_at: str | None, today: date | None = None) -> tuple[str, str]:
    """Return `(tier, label)` for a 45-day statutory clock badge.

    Tiers:
        - `neutral`: > 10 days left ("32 days remaining")
        - `amber`:   1-10 days left ("Due in 6 days")
        - `red`:     <= 0 days left ("Overdue by 3 days — prepare follow-up")
    """
    if not due_at:
        return (BADGE_NEUTRAL, "No deadline set")
    remaining = compute_days_remaining(due_at, today=today)
    if remaining > 10:
        return (BADGE_NEUTRAL, f"{remaining} days remaining")
    if remaining >= 1:
        day_word = "day" if remaining == 1 else "days"
        return (BADGE_AMBER, f"Due in {remaining} {day_word}")
    if remaining == 0:
        return (BADGE_RED, "Due today — prepare follow-up")
    overdue_days = abs(remaining)
    day_word = "day" if overdue_days == 1 else "days"
    return (BADGE_RED, f"Overdue by {overdue_days} {day_word} — prepare follow-up")


def upsert_broker_status(
    db_path: str,
    broker_slug: str,
    status: str,
    *,
    listing_url: str | None = None,
    listing_hash: str | None = None,
    sent_at: str | None = None,
    due_at: str | None = None,
    last_checked_at: str | None = None,
    blocker_reason: str | None = None,
    exposed_fields=None,
    staff_verified_match: bool | None = None,
) -> int:
    """Insert or update a broker status row for this case."""
    if status not in VALID_STATUSES:
        raise ValueError(f"Invalid broker status {status!r}. Must be one of {VALID_STATUSES}.")
    computed_due = due_at
    if sent_at and not computed_due:
        computed_due = compute_due_at(sent_at)
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    fields_json = None
    if exposed_fields is not None:
        import json
        fields_json = json.dumps(parse_exposed_fields(exposed_fields))

    with _connect(db_path) as conn:
        existing = conn.execute(
            "SELECT * FROM case_broker_status WHERE broker_slug = ? ORDER BY id DESC LIMIT 1",
            (broker_slug,),
        ).fetchone()
        if existing is None:
            cur = conn.execute(
                """
                INSERT INTO case_broker_status (
                    broker_slug, status, listing_url, listing_hash,
                    sent_at, due_at, last_checked_at, blocker_reason, updated_at,
                    exposed_fields, staff_verified_match
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    broker_slug, status, listing_url, listing_hash,
                    sent_at, computed_due, last_checked_at, blocker_reason, now_iso,
                    fields_json, 1 if staff_verified_match else 0,
                ),
            )
            conn.commit()
            return int(cur.lastrowid)

        changed = any(value is not None and value != existing[key]
                      for key, value in (("listing_url", listing_url), ("listing_hash", listing_hash)))
        if changed:
            fields_json = fields_json or "[]"
            listing_hash = listing_hash or ""
            listing_url = listing_url or ""
        if staff_verified_match is None:
            staff_verified_match = not changed and bool(existing["staff_verified_match"])
        conn.execute(
            """
            UPDATE case_broker_status
            SET status = ?,
                listing_url = COALESCE(?, listing_url),
                listing_hash = COALESCE(?, listing_hash),
                sent_at = COALESCE(?, sent_at),
                due_at = COALESCE(?, due_at),
                last_checked_at = COALESCE(?, last_checked_at),
                blocker_reason = ?,
                updated_at = ?,
                exposed_fields = COALESCE(?, exposed_fields),
                staff_verified_match = ?
            WHERE id = ?
            """,
            (
                status, listing_url, listing_hash,
                sent_at, computed_due, last_checked_at, blocker_reason, now_iso,
                fields_json, 1 if staff_verified_match else 0,
                existing["id"],
            ),
        )
        conn.commit()
        return int(existing["id"])


def mark_sent(
    db_path: str,
    broker_slug: str,
    sent_at: str | None = None,
) -> int:
    """Mark a broker request as manually sent by staff and compute its 45-day due_at."""
    sent_date = sent_at or date.today().isoformat()
    due_date = compute_due_at(sent_date)
    return upsert_broker_status(
        db_path,
        broker_slug,
        "SENT_WAITING",
        sent_at=sent_date,
        due_at=due_date,
        blocker_reason=None,
    )


def reverify_cleared_broker(
    db_path: str,
    broker_slug: str,
    new_listing_hash: str,
    *,
    identifiers_match: bool = True,
    checked_at: str | None = None,
) -> dict:
    """Re-verify a CLEARED broker listing.

    If `identifiers_match` is True and `new_listing_hash` differs from the
    stored `listing_hash`, flips `status` to `'RELISTED'` while preserving
    `prior_listing_hash` and `prior_checked_at`.
    """
    now_iso = checked_at or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    with _connect(db_path) as conn:
        row = conn.execute(
            "SELECT * FROM case_broker_status WHERE broker_slug = ? ORDER BY id DESC LIMIT 1",
            (broker_slug,),
        ).fetchone()
        if row is None:
            raise KeyError(f"No broker status row found for {broker_slug!r}.")

        prior_hash = row["listing_hash"]
        prior_checked = row["last_checked_at"]
        changed = (
            row["status"] == "CLEARED"
            and identifiers_match
            and bool(new_listing_hash)
            and new_listing_hash != prior_hash
        )
        if changed:
            conn.execute(
                """
                UPDATE case_broker_status
                SET status = 'RELISTED',
                    staff_verified_match = 0, exposed_fields = NULL,
                    prior_listing_hash = ?,
                    prior_checked_at = ?,
                    listing_hash = ?,
                    last_checked_at = ?,
                    updated_at = ?
                WHERE id = ?
                """,
                (prior_hash, prior_checked, new_listing_hash, now_iso, now_iso, row["id"]),
            )
        else:
            conn.execute(
                """
                UPDATE case_broker_status
                SET last_checked_at = ?,
                    updated_at = ?
                WHERE id = ?
                """,
                (now_iso, now_iso, row["id"]),
            )
        conn.commit()
        updated = conn.execute(
            "SELECT * FROM case_broker_status WHERE id = ?",
            (row["id"],),
        ).fetchone()
        return dict(updated)


def get_broker_statuses(db_path: str) -> list[dict]:
    """Return all broker status rows for the case."""
    with _connect(db_path) as conn:
        rows = conn.execute(
            "SELECT * FROM case_broker_status ORDER BY updated_at DESC, id DESC"
        ).fetchall()
    return [dict(r) for r in rows]


def get_readiness_summary(db_path: str, today: date | None = None) -> dict:
    """Return 4-stage KPI counters and clock badges for `db_path`."""
    rows = get_broker_statuses(db_path)
    counts = {s: 0 for s in VALID_STATUSES}
    clocks = []
    for row in rows:
        counts[row["status"]] = counts.get(row["status"], 0) + 1
        if row["status"] == "SENT_WAITING" and row.get("due_at"):
            tier, label = format_clock_badge(row["due_at"], today=today)
            clocks.append({
                "broker_slug": row["broker_slug"],
                "due_at": row["due_at"],
                "days_remaining": compute_days_remaining(row["due_at"], today=today),
                "badge_tier": tier,
                "badge_label": label,
            })

    clocks.sort(key=lambda c: c["days_remaining"])
    escalated = counts["NEEDS_MANUAL"] + counts["RELISTED"]
    distinct_brokers = len({row["broker_slug"] for row in rows if row.get("broker_slug")})
    exposed_fields = 0
    unknown = 0
    for row in rows:
        fields = parse_exposed_fields(row.get("exposed_fields"))
        exposed_fields += len(fields)
        unknown += int(not fields)
    return {
        "found": counts["FOUND"],
        "draft_pending": counts["DRAFT_PENDING"],
        "sent_waiting": counts["SENT_WAITING"],
        "cleared": counts["CLEARED"],
        "needs_manual": counts["NEEDS_MANUAL"],
        "relisted": counts["RELISTED"],
        "escalated": escalated,
        "clocks": clocks,
        "total": len(rows),
        "distinct_brokers": distinct_brokers,
        "exposed_fields": exposed_fields,
        "unknown_field_counts": unknown,
        "scope_label": format_scope_label(distinct_brokers, exposed_fields, unknown),
    }


def generate_draft_packet(
    broker_name: str,
    target_profile: dict,
    listing_url: str | None = None,
    *,
    staff_verified_match: bool = False,
    template_type: str = "ccpa_deletion",
    current_date: str | None = None,
) -> str:
    """Compile a staff-review draft only after a listing is verified."""
    require_verified_listing(listing_url, staff_verified_match)
    from letter_compiler import compile_demand_letter

    return compile_demand_letter(
        broker_name,
        target_profile,
        record_url=listing_url,
        template_type=template_type,
        current_date=current_date,
        staff_verified_match=staff_verified_match,
    )


def _display_broker_name(slug: str) -> str:
    return (slug or "").replace("_", " ").replace("-", " ").title()


def _format_manual_reason(blocker_reason: str | None) -> str:
    if blocker_reason == "CAPTCHA_STOP":
        return "stopped at CAPTCHA."
    if blocker_reason == "CA_AUTH_REQUIRED":
        return "requires signed CA agent permission."
    return "stopped at CAPTCHA / requires signed CA agent permission."


def get_action_needed_feed(
    db_path: str,
    *,
    today: date | None = None,
    limit: int = 5,
) -> list[dict]:
    """Return up to `limit` plain-English action-needed items sorted by urgency.

    Ordering:
        0. Overdue SENT_WAITING (days_remaining <= 0)
        1. RELISTED
        2. Expiring SENT_WAITING (1 <= days_remaining <= 10)
        3. NEEDS_MANUAL
        4. DRAFT_PENDING
    """
    rows = get_broker_statuses(db_path)
    items: list[tuple[tuple, dict]] = []

    for row in rows:
        status = row["status"]
        broker = _display_broker_name(row["broker_slug"])
        if status == "SENT_WAITING" and row.get("due_at"):
            rem = compute_days_remaining(row["due_at"], today=today)
            tier, badge_label = format_clock_badge(row["due_at"], today=today)
            if rem <= 0:
                if rem == 0:
                    msg = f"{broker}: 45-day window expires today — prepare follow-up."
                else:
                    msg = (
                        f"{broker}: 45-day window overdue by {abs(rem)} "
                        f"{'day' if abs(rem) == 1 else 'days'} — prepare follow-up."
                    )
                sort_key = (0, rem, row["broker_slug"])
            elif rem <= 10:
                msg = (
                    f"{broker}: 45-day window expires in {rem} "
                    f"{'day' if rem == 1 else 'days'} — prepare follow-up."
                )
                sort_key = (2, rem, row["broker_slug"])
            else:
                continue
            items.append((sort_key, {
                "broker_slug": row["broker_slug"],
                "broker_name": broker,
                "status": status,
                "message": msg,
                "badge_tier": tier,
                "badge_label": badge_label,
                "due_at": row["due_at"],
                "days_remaining": rem,
                "action_type": "follow_up",
            }))
        elif status == "RELISTED":
            items.append(((1, 0, row["broker_slug"]), {
                "broker_slug": row["broker_slug"],
                "broker_name": broker,
                "status": status,
                "message": f"{broker}: profile hash changed after clearance — re-verify listing.",
                "badge_tier": BADGE_RED,
                "badge_label": "Relisted",
                "due_at": row.get("due_at"),
                "days_remaining": None,
                "action_type": "reverify",
            }))
        elif status == "NEEDS_MANUAL":
            reason_text = _format_manual_reason(row.get("blocker_reason"))
            items.append(((3, 0, row["broker_slug"]), {
                "broker_slug": row["broker_slug"],
                "broker_name": broker,
                "status": status,
                "message": f"{broker}: {reason_text}",
                "badge_tier": BADGE_AMBER,
                "badge_label": row.get("blocker_reason") or "Manual review",
                "due_at": row.get("due_at"),
                "days_remaining": None,
                "action_type": "manual",
            }))
        elif status == "DRAFT_PENDING":
            items.append(((4, 0, row["broker_slug"]), {
                "broker_slug": row["broker_slug"],
                "broker_name": broker,
                "status": status,
                "message": f"{broker}: draft ready for staff sign-off.",
                "badge_tier": BADGE_NEUTRAL,
                "badge_label": "Draft pending",
                "due_at": row.get("due_at"),
                "days_remaining": None,
                "action_type": "review_draft",
            }))

    items.sort(key=lambda pair: pair[0])
    return [item for _, item in items[:limit]]


# ---------------------------------------------------------------------------
# Synthetic Case A / Case B fixtures (hosted demo & isolation tests)
# ---------------------------------------------------------------------------

DEMO_CASE_LABELS = {
    "case_a": "Case A — Jordan Vale (Synthetic)",
    "case_b": "Case B — Elena Vance (Synthetic)",
}


def seed_synthetic_cases(
    base_dir: str | Path | None = None,
    today: date | None = None,
) -> dict[str, str]:
    """Seed isolated synthetic Case A and Case B vaults and return {case_id: vault_db_path}."""
    ref_today = today or date.today()
    case_a_db = case_vault_path("case_a", base_dir=base_dir)
    case_b_db = case_vault_path("case_b", base_dir=base_dir)

    if not get_broker_statuses(case_a_db):
        upsert_broker_status(
            case_a_db, "spokeo", "SENT_WAITING",
            listing_url="https://www.spokeo.com/Jordan-Vale/demo",
            listing_hash=compute_listing_hash("Jordan Vale Sacramento CA 95814"),
            sent_at=(ref_today - timedelta(days=39)).isoformat(),
            exposed_fields=["name", "address", "phone", "email", "age", "relatives", "listing_url"],
        )
        upsert_broker_status(
            case_a_db, "whitepages", "SENT_WAITING",
            listing_url="https://www.whitepages.com/name/Jordan-Vale/demo",
            listing_hash=compute_listing_hash("Jordan Vale 95814"),
            sent_at=(ref_today - timedelta(days=48)).isoformat(),
        )
        upsert_broker_status(
            case_a_db, "beenverified", "RELISTED",
            listing_url="https://www.beenverified.com/people/jordan-vale/demo",
            listing_hash=compute_listing_hash("Jordan Vale Sacramento CA updated"),
            last_checked_at=ref_today.isoformat(),
        )
        upsert_broker_status(
            case_a_db, "mylife", "NEEDS_MANUAL",
            listing_url="https://www.mylife.com/jordan-vale/demo",
            blocker_reason="CA_AUTH_REQUIRED",
        )
        upsert_broker_status(
            case_a_db, "radaris", "DRAFT_PENDING",
            listing_url="https://radaris.com/p/Jordan/Vale/demo",
        )
        upsert_broker_status(
            case_a_db, "truepeoplesearch", "FOUND",
            listing_url="https://www.truepeoplesearch.com/find/jordan-vale",
        )
        upsert_broker_status(
            case_a_db, "fastpeoplesearch", "CLEARED",
            listing_hash=compute_listing_hash("Jordan Vale cleared"),
            last_checked_at=(ref_today - timedelta(days=5)).isoformat(),
        )

    if not get_broker_statuses(case_b_db):
        upsert_broker_status(
            case_b_db, "intelius", "SENT_WAITING",
            listing_url="https://www.intelius.com/people-search/elena-vance/demo",
            sent_at=(ref_today - timedelta(days=13)).isoformat(),
        )
        upsert_broker_status(
            case_b_db, "peoplefinder", "DRAFT_PENDING",
            listing_url="https://www.peoplefinder.com/elena-vance/demo",
        )
        upsert_broker_status(
            case_b_db, "ussearch", "CLEARED",
            listing_hash=compute_listing_hash("Elena Vance cleared"),
            last_checked_at=(ref_today - timedelta(days=2)).isoformat(),
        )

    return {"case_a": case_a_db, "case_b": case_b_db}
