"""Append-only, zero-PII playbook of broker and OSINT workflow outcomes.

Entries record what worked, failed, or blocked. The sanitizer rejects
emails, phone numbers, SSNs, and street-address patterns before any write.
"""
from __future__ import annotations

import csv
import json
import re
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

import config

LEDGER_PATH = Path(config._ROOT) / "data" / "playbook_ledger.jsonl"

VALID_OUTCOMES = {"WORKED", "FAILED", "BLOCKED"}
VALID_BLOCKERS = {"CAPTCHA", "SELECTOR_DRIFT", "CA_AUTH", "UNRESPONSIVE", "NONE"}

_EMAIL_RE = re.compile(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", re.I)
_PHONE_RE = re.compile(
    r"(?:\+?1[-.\s]?)?(?:\(?\d{3}\)?[-.\s]?)\d{3}[-.\s]?\d{4}\b"
)
_SSN_RE = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")
_STREET_RE = re.compile(
    r"\b\d{1,6}\s+[A-Za-z0-9.'-]+\s+"
    r"(?:street|st|avenue|ave|road|rd|boulevard|blvd|lane|ln|drive|dr|court|ct|way)\b",
    re.I,
)

_PII_PATTERNS = (
    ("email", _EMAIL_RE),
    ("phone", _PHONE_RE),
    ("ssn", _SSN_RE),
    ("street_address", _STREET_RE),
)


def _iter_strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for item in value.values():
            yield from _iter_strings(item)
    elif isinstance(value, (list, tuple)):
        for item in value:
            yield from _iter_strings(item)


def reject_pii(entry: dict) -> None:
    """Raise ValueError if any field looks like client PII."""
    for text in _iter_strings(entry):
        for label, pattern in _PII_PATTERNS:
            if pattern.search(text):
                raise ValueError(f"playbook entry rejected: {label} pattern")


METHODS = ("manual_email_draft", "manual_form", "playwright_locator")


def broker_slugs():
    with (Path(config._ROOT) / config.BROKERS_CSV_PATH).open(encoding="utf-8-sig") as source:
        return sorted({re.sub(r"[^a-z0-9]+", "_", row["broker_name"].lower()).strip("_")
                       for row in csv.DictReader(source) if row.get("broker_name")})


def _normalize_entry(entry: dict) -> dict:
    outcome = str(entry.get("outcome") or "").strip().upper()
    blocker = str(entry.get("blocker_code") or "NONE").strip().upper()
    if outcome not in VALID_OUTCOMES:
        raise ValueError(f"outcome must be one of {sorted(VALID_OUTCOMES)}")
    if blocker not in VALID_BLOCKERS:
        raise ValueError(f"blocker_code must be one of {sorted(VALID_BLOCKERS)}")
    cleaned = {
        "ts": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "broker_slug": str(entry.get("broker_slug") or "").strip(),
        "method_or_tool": str(entry.get("method_or_tool") or "").strip(),
        "outcome": outcome,
        "blocker_code": blocker,
        "note": str(entry.get("note") or "").strip(),
        "app_commit": str(entry.get("app_commit") or "").strip(),
    }
    if not cleaned["broker_slug"] or not cleaned["method_or_tool"]:
        raise ValueError("broker_slug and method_or_tool are required")
    reject_pii(cleaned)
    if cleaned["note"] or cleaned["broker_slug"] not in broker_slugs() or cleaned["method_or_tool"] not in METHODS:
        raise ValueError("Use catalog brokers and predefined methods only. Free text is disabled.")
    if not re.fullmatch(r"(?:[a-f0-9]{7,40})?", cleaned["app_commit"]):
        raise ValueError("Invalid commit")
    return cleaned


def append_playbook_entry(entry: dict, path: str | Path | None = None) -> dict:
    """Validate and append one zero-PII playbook row."""
    cleaned = _normalize_entry(entry)
    target = Path(path) if path is not None else LEDGER_PATH
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(cleaned, ensure_ascii=True) + "\n")
    return cleaned


def load_playbook(path: str | Path | None = None) -> list[dict]:
    target = Path(path) if path is not None else LEDGER_PATH
    if not target.exists():
        return []
    rows = []
    for line in target.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        rows.append(json.loads(line))
    return rows


def summarize_playbook(path: str | Path | None = None) -> dict:
    """Rank successful methods, failing blockers, and resistant brokers."""
    rows = load_playbook(path)
    method_stats = defaultdict(lambda: {"worked": 0, "failed": 0, "blocked": 0, "total": 0})
    blocker_counts = Counter()
    broker_fail = Counter()
    broker_total = Counter()

    for row in rows:
        method = row.get("method_or_tool") or "unknown"
        outcome = row.get("outcome")
        broker = row.get("broker_slug") or "unknown"
        method_stats[method]["total"] += 1
        broker_total[broker] += 1
        if outcome == "WORKED":
            method_stats[method]["worked"] += 1
        elif outcome == "FAILED":
            method_stats[method]["failed"] += 1
            broker_fail[broker] += 1
        elif outcome == "BLOCKED":
            method_stats[method]["blocked"] += 1
            broker_fail[broker] += 1
        if outcome in {"FAILED", "BLOCKED"}:
            blocker_counts[row.get("blocker_code") or "NONE"] += 1

    success_rank = sorted(
        (
            {
                "method_or_tool": method,
                "worked": stats["worked"],
                "total": stats["total"],
                "success_rate": (stats["worked"] / stats["total"]) if stats["total"] else 0.0,
            }
            for method, stats in method_stats.items()
        ),
        key=lambda item: (item["success_rate"], item["worked"], item["method_or_tool"]),
        reverse=True,
    )
    resistant = sorted(
        (
            {
                "broker_slug": broker,
                "failed_or_blocked": broker_fail[broker],
                "total": broker_total[broker],
            }
            for broker in broker_total
            if broker_fail[broker]
        ),
        key=lambda item: (item["failed_or_blocked"], item["broker_slug"]),
        reverse=True,
    )
    return {
        "entries": len(rows),
        "highest_success_methods": success_rank,
        "top_failing_blockers": [
            {"blocker_code": code, "count": count}
            for code, count in blocker_counts.most_common()
        ],
        "resistant_brokers": resistant,
    }
