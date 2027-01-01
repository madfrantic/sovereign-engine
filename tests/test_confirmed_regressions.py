"""Regressions for defects confirmed during the architecture-map review."""
import sqlite3
import stat
from pathlib import Path

import pytest
from cryptography.fernet import Fernet

import api.main as api_main
import broker_probe
import config
import database
import letter_compiler
import runtime_mode
import site_registry
import tracker


def test_tracker_survives_a_malformed_sent_date(tmp_path):
    db_path = str(tmp_path / "tracker.db")
    tracker.add_request(db_path, "Spokeo", "Email", 45)
    with sqlite3.connect(db_path) as conn:
        conn.execute("UPDATE requests SET date_sent = 'not-a-date'")
        conn.commit()

    rows = tracker.get_all_requests(db_path)
    assert len(rows) == 1
    assert rows[0]["deadline"] == ""
    assert rows[0]["days_remaining"] is None
    assert rows[0]["is_overdue"] is False


def test_select_sites_keeps_operator_rows_without_a_source_label():
    registry = {
        "sites": [
            {"name": "LocalOnly", "cat": "social"},
            {"name": "Tagged", "cat": "social", "source": "local"},
            {"name": "WMN", "cat": "social", "source": "whatsmyname"},
        ]
    }
    names = {site["name"] for site in site_registry.select_sites(registry)}
    assert names == {"LocalOnly", "Tagged", "WMN"}


def test_broker_contacts_load_when_cwd_is_not_the_repo_root(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    contacts = broker_probe.load_broker_contacts()
    assert "spokeo" in contacts
    assert Path(config.BROKERS_CSV_PATH).is_file()


def test_plaintext_profile_rows_are_encrypted_on_init(tmp_path, monkeypatch):
    key = Fernet.generate_key()
    monkeypatch.setenv("ENCRYPTION_KEY", key.decode())
    monkeypatch.setattr(database, "_CIPHER", None)
    db_path = str(tmp_path / "profile.db")
    database.init_db(db_path)
    with sqlite3.connect(db_path) as conn:
        conn.execute(
            "INSERT INTO target_profile (first_name, last_name, email_address) "
            "VALUES ('Alice', 'Example', 'alice@example.com')"
        )
        conn.commit()

    database.init_db(db_path)

    with sqlite3.connect(db_path) as conn:
        raw = conn.execute("SELECT first_name FROM target_profile").fetchone()[0]
    assert raw != "Alice"
    assert raw.startswith("gAAAAA")
    assert database.get_latest_target_profile(db_path)["first_name"] == "Alice"


def test_failed_fernet_decrypt_does_not_return_ciphertext(monkeypatch):
    monkeypatch.setenv("ENCRYPTION_KEY", Fernet.generate_key().decode())
    monkeypatch.setattr(database, "_CIPHER", None)
    token = "gAAAAABnot-a-valid-fernet-token-value"
    assert database._decrypt(token) == ""
    assert database._decrypt("Alice") == "Alice"


def test_malformed_salt_does_not_lock_an_existing_vault(tmp_path):
    db_path = str(tmp_path / "vault.db")
    database.unlock_vault("correct-horse", db_path)
    database.lock_vault()
    (tmp_path / "vault.salt").write_bytes(b"short")
    with pytest.raises(ValueError, match="malformed"):
        database.unlock_vault("correct-horse", db_path)
    assert (tmp_path / "vault.salt").read_bytes() == b"short"


def test_legacy_key_rotation_reencrypts_profile_rows(tmp_path, monkeypatch):
    old_key = Fernet.generate_key()
    new_key = Fernet.generate_key()
    env_path = tmp_path / ".env"
    env_path.write_text(f"ENCRYPTION_KEY={old_key.decode()}\n", encoding="utf-8")
    monkeypatch.setenv("SOVEREIGN_ENGINE_ENV_FILE", str(env_path))
    monkeypatch.setenv("ENCRYPTION_KEY", old_key.decode())
    monkeypatch.setattr(database, "_CIPHER", None)

    db_path = str(tmp_path / "profile.db")
    database.init_db(db_path)
    database.insert_target_profile(db_path, {"first_name": "Jane", "last_name": "Doe"})

    database.rotate_legacy_key(new_key, db_path)

    monkeypatch.setenv("ENCRYPTION_KEY", new_key.decode())
    monkeypatch.setattr(database, "_CIPHER", None)
    profile = database.get_latest_target_profile(db_path)
    assert profile["first_name"] == "Jane"
    assert f"ENCRYPTION_KEY={new_key.decode()}" in env_path.read_text(encoding="utf-8")
    assert stat.S_IMODE(env_path.stat().st_mode) == 0o600


def test_batch_letter_zip_names_are_filesystem_safe():
    assert letter_compiler.letter_filename("../../../tmp/evil") == "tmp_evil_demand.txt"
    source = Path(__file__).resolve().parents[1] / "components" / "letters.py"
    assert "letter_filename(broker_name)" in source.read_text(encoding="utf-8")


def test_frontend_defaults_to_the_documented_api_port():
    source = Path(__file__).resolve().parents[1] / "frontend" / "app.py"
    text = source.read_text(encoding="utf-8")
    assert 'API_DEFAULT = "http://127.0.0.1:8000"' in text
    assert "X-API-Key" in text


def test_api_bind_host_reads_uvicorn_host_flag(monkeypatch):
    monkeypatch.delenv("SOVEREIGN_ENGINE_API_HOST", raising=False)
    monkeypatch.setattr(api_main.sys, "argv", ["uvicorn", "api.main:app", "--host", "0.0.0.0"])
    assert api_main.api_bind_host() == "0.0.0.0"
    monkeypatch.delenv("API_KEY", raising=False)
    with pytest.raises(RuntimeError, match="API_KEY"):
        api_main.assert_safe_bind()


def test_demo_session_database_is_owner_only(monkeypatch):
    monkeypatch.setenv(runtime_mode.DEMO_ENV_VAR, "true")
    runtime_mode.reset_fallback_db_path()
    path = runtime_mode.db_path()
    try:
        assert Path(path).is_file()
        assert stat.S_IMODE(Path(path).stat().st_mode) == 0o600
    finally:
        Path(path).unlink(missing_ok=True)
        runtime_mode.reset_fallback_db_path()


def test_config_theme_matches_the_live_light_palette():
    assert config.THEME_BASE == "light"
    assert config.PRIMARY_COLOR == "#111214"
    assert config.BACKGROUND_COLOR == "#F7F6F2"
