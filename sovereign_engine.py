"""Command-line entrypoint for local compliance scans."""
from __future__ import annotations

import argparse
import asyncio
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
UTILS = ROOT / "utils"
if str(UTILS) not in sys.path:
    sys.path.insert(0, str(UTILS))

import infra_checker
import site_registry


def _positive_int(value: str) -> int:
    try:
        parsed = int(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"invalid integer value: {value!r}") from exc
    if parsed < 1:
        raise argparse.ArgumentTypeError("must be >= 1")
    return parsed


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="sovereign-engine", description="Review public exposure for an authorized subject or inspect local broker-agent activity.")
    target = parser.add_mutually_exclusive_group(required=True)
    target.add_argument("--username", help="Username to scan across the site registry.")
    target.add_argument("--domain", help="Domain to inspect with DNS, RDAP, and TLS checks.")
    # chino/GLM.py had a CLI fallback that printed the agent dashboard when
    # PySide6 was missing. The Qt layer is gone, but reading campaign state
    # without starting a Streamlit server is independently useful, so the
    # verb survives its original reason for existing.
    target.add_argument("--agent-stats", action="store_true",
                        help="Print broker-agent ledger counts and exit.")
    parser.add_argument("--email", default="", help="Optional email identity seed.")
    parser.add_argument("--name", default="", help="Optional name identity seed.")
    parser.add_argument("--output", type=Path, help="Write JSON to this file instead of stdout.")
    parser.add_argument("--max-sites", type=_positive_int, default=100,
                        help="Maximum number of sites to probe (must be >= 1).")
    return parser


async def run(args: argparse.Namespace) -> dict:
    if args.agent_stats:
        import broker_ledger
        import config as app_config
        import review_queue

        db_path = app_config.LEDGER_DB_PATH
        broker_ledger.init_ledger(db_path)
        return {
            "ledger": broker_ledger.get_dashboard_stats(db_path),
            "review_queue": review_queue.stats(app_config.REVIEW_QUEUE_DB_PATH),
            "scheduled_tasks": broker_ledger.get_scheduled_tasks(db_path),
        }

    if args.domain:
        return {"target": {"domain": args.domain}, "infrastructure": await infra_checker.check_hosts([args.domain])}

    registry, status = site_registry.ensure_registry(str(ROOT / "data"), False)
    sites = site_registry.select_sites(registry, account=args.username)[:args.max_sites]
    import recon_engine
    rows = await recon_engine.scan(args.username, sites)
    return {
        "target": {"username": args.username, "name": args.name, "email": args.email},
        "scan": {"registry_status": status, "sites_selected": len(sites)},
        "findings": rows,
    }


def main() -> int:
    args = build_parser().parse_args()
    try:
        payload = asyncio.run(run(args))
        rendered = json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True)
        if args.output:
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(rendered + "\n", encoding="utf-8")
        else:
            print(rendered)
    except Exception as exc:  # noqa: BLE001
        print(json.dumps({"error": f"{type(exc).__name__}: {exc}"}), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())