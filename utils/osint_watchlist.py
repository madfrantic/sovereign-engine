"""Local-only OSINT and privacy tool radar.

The watchlist is an offline JSON cache. It never fetches a remote feed
and it stays hidden on the hosted demo so that build remains synthetic.
"""
from __future__ import annotations

import json
from pathlib import Path

import config
import runtime_mode

WATCHLIST_PATH = Path(config._ROOT) / "data" / "osint_tool_watchlist.json"
REQUIRED_FIELDS = (
    "tool_id",
    "name",
    "category",
    "status",
    "local_only",
    "last_reviewed",
    "capabilities",
    "known_limits",
)
VALID_STATUSES = {"active", "watching", "deprecated"}


def watchlist_visible() -> bool:
    """Hosted demo sessions do not see the local tool radar."""
    return not runtime_mode.is_demo_mode()


def load_watchlist(path: str | Path | None = None) -> dict:
    """Load and validate the offline watchlist. No network I/O."""
    target = Path(path) if path is not None else WATCHLIST_PATH
    payload = json.loads(target.read_text(encoding="utf-8"))
    tools = payload.get("tools")
    if not isinstance(tools, list):
        raise ValueError("osint_tool_watchlist.json must contain a tools list")
    cleaned = []
    for index, row in enumerate(tools):
        missing = [field for field in REQUIRED_FIELDS if field not in row]
        if missing:
            raise ValueError(f"watchlist entry {index} missing {missing}")
        if row["status"] not in VALID_STATUSES:
            raise ValueError(f"invalid status {row['status']!r} for {row['tool_id']}")
        if row.get("local_only") is not True:
            raise ValueError(f"{row['tool_id']} must be local_only=true")
        cleaned.append(row)
    payload["tools"] = cleaned
    payload["local_only"] = True
    return payload


def tools_by_status(path: str | Path | None = None) -> dict[str, list[dict]]:
    grouped = {status: [] for status in sorted(VALID_STATUSES)}
    for row in load_watchlist(path)["tools"]:
        grouped[row["status"]].append(row)
    return grouped
