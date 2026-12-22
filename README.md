# Sovereign Engine

Sovereign Engine is a local workspace for reviewing personal exposure, preparing deletion requests, tracking deadlines and recording evidence. The Streamlit application opens a local PII vault. FastAPI exposes the review service. The pinned implementation uses SQLite for its ledger.

## Local setup

Use Python 3.12. From the repository root run

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-dev.txt
cp .env.example .env
python -m streamlit run app.py
```

Set the secrets described in the environment template before using real records. Set SOVEREIGN_ENGINE_OPERATOR_CONTACT to supply an operator contact. Run the suite with `python -m pytest -q`.

Use `./sovereign-engine --agent-stats` to read local ledger counts.

## Files and workflows

- `app.py`, `pages/` and `components/` provide the local operator interface.
- `api/` serves requests. `utils/` contains the ledger, deadline calculations, vault and evidence hashing.
- `utils/statutory_letters/` holds the Jinja2 templates used to prepare draft correspondence.
- `data/brokers.csv` holds contact details. Probe settings in `data/broker_probes.json` start in manual mode.
- `data/osint_catalog.json` starts empty. Add records to its tools array with a name, URL, source and categories to review them locally.

## Scope

The workflows cover California deletion requests, California DROP and New York record-sealing review under CPL § 160.57. Use the workspace for your own records or with the subject’s authorization. Review the evidence, recipient and statutory basis before signing or submitting correspondence. Keep personally identifying data and vault secrets out of version control.
