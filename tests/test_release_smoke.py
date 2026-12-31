"""Minimal release smoke-test suite: scan -> opt-out packet -> receipt export."""
import csv
import io
import json
import zipfile

import pytest

import audit_packager
import discovered_accounts
import exposure_store
import identity_graph
import letter_compiler
import optout_engine
import playbook_store
import remediation
import tracker
import sovereign_engine


def test_smoke_scan_to_optout_packet_to_receipt_export(tmp_path):
    """End-to-end smoke test for scan -> opt-out packet -> receipt export."""
    db_path = str(tmp_path / "smoke_vault.db")
    profile = {
        "name": "Alex Rivera",
        "email": "alex.rivera@example.invalid",
        "location": "Los Angeles, CA",
        "state": "CA",
        "country": "US",
    }

    # 1. Scan & Identity Scoring
    scan_rows = [
        {
            "platform": "GitHub",
            "handle": "arivera-smoke",
            "category": "coding",
            "url": "https://github.com/arivera-smoke",
            "verdict": identity_graph.CONFIRMED,
            "http_status": 200,
            "metadata": {
                "name": "Alex Rivera",
                "location": "Los Angeles, CA",
                "email": "alex.rivera@example.invalid",
            },
        }
    ]
    graph = identity_graph.build_from_scan(
        scan_rows,
        [],
        seed_handles=["arivera-smoke"],
        seed_emails=[profile["email"]],
        seed_names=[profile["name"]],
        seed_locations=[profile["location"]],
    )
    scored = graph.score()
    assert scored["accounts"], "Expected at least one scored account from scan"

    discovered_accounts.save_discoveries(
        db_path,
        [
            {
                "platform": "GitHub",
                "category": "coding",
                "target_identifier": "arivera-smoke",
                "profile_url": "https://github.com/arivera-smoke",
                "confidence": "High",
                "status": "Active",
            }
        ],
    )
    exposure_store.record_check(db_path, "broker:Spokeo", "Found exposure")

    # 2. Opt-out Packet (Human Validation Zone: draft only, never auto-submit)
    live_refusal = optout_engine.execute_optout(
        "example",
        {"first_name": "Alex", "last_name": "Rivera", "state": "CA"},
        "proxy@example.invalid",
        dry_run=False,
    )
    assert live_refusal["status"] == "error"

    record_url = "https://www.spokeo.com/Alex-Rivera/Los-Angeles-CA/p123456"
    letter_text = letter_compiler.compile_demand_letter(
        "Spokeo",
        profile,
        record_url=record_url,
        template_type="ccpa_deletion",
        current_date="December 29, 2026",
        staff_verified_match=True,
    )
    assert "Alex Rivera" in letter_text
    assert record_url in letter_text
    assert "1798.105" in letter_text

    compliance_report = remediation.build_compliance_report(
        scored,
        broker_rows=[],
        profile=profile,
        contacts={},
        min_confidence=0.0,
    )
    assert "remediation" in compliance_report

    tracker.add_request(db_path, "Spokeo", "Email", 45, notes="")
    logged_requests = tracker.get_all_requests(db_path)
    assert len(logged_requests) == 1

    # 3. Receipt / Audit-Trail Export
    archive_bytes = audit_packager.build_audit_package(
        requests=logged_requests,
        discovered=discovered_accounts.get_all(db_path),
        exposure_checks=exposure_store.get_all_checks(db_path),
        target_profile=profile,
        record_url=record_url,
        broker_template_types={"Spokeo": "ccpa_deletion"},
        broker_evidence={"Spokeo": {"url": record_url, "verified": True, "reviewed_text": letter_text}},
    )
    assert archive_bytes, "Audit package ZIP should not be empty"

    with zipfile.ZipFile(io.BytesIO(archive_bytes), "r") as zf:
        names = set(zf.namelist())
        assert audit_packager.SUMMARY_NAME in names
        assert audit_packager.VERIFICATION_NAME in names
        assert audit_packager.README_NAME in names
        assert f"{audit_packager.DEMANDS_DIR}/spokeo_demand.txt" in names

        summary = json.loads(zf.read(audit_packager.SUMMARY_NAME).decode("utf-8"))
        assert summary["totals"]["requests_logged"] == 1
        assert summary["blocked_unverified_brokers"] == []

        exported_letter = zf.read(f"{audit_packager.DEMANDS_DIR}/spokeo_demand.txt").decode("utf-8")
        assert exported_letter == letter_text

        csv_rows = list(csv.reader(io.StringIO(zf.read(audit_packager.VERIFICATION_NAME).decode("utf-8"))))
        assert len(csv_rows) == 2
        assert csv_rows[1][0] == "GitHub"


def test_smoke_playbook_rejects_pii_and_cli_parser_smoke(tmp_path):
    """Verify playbook PII sanitizer and CLI argument parser."""
    with pytest.raises(ValueError, match="playbook entry rejected"):
        playbook_store.append_playbook_entry(
            {
                "broker_slug": "spokeo",
                "method_or_tool": "manual_email_draft",
                "outcome": "WORKED",
                "blocker_code": "NONE",
                "note": "user@example.com",
            },
            path=tmp_path / "playbook.jsonl",
        )

    parser = sovereign_engine.build_parser()
    args = parser.parse_args(["--agent-stats"])
    assert args.agent_stats is True
