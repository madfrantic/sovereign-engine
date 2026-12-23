# Sovereign Engine

Caseworkers and individuals can use Sovereign Engine as a local workspace for reviewing personal exposure, preparing deletion requests, tracking deadlines and recording evidence. The Streamlit application opens a local PII vault. FastAPI exposes the review service. SQLite stores the local vault and ledger. Playwright supports browser-assisted tasks, and CAPTCHA challenges can be queued for manual review. Jinja2 renders demand letters for an operator to review.

## Local setup

Use Python 3.12. From the repository root run

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-dev.txt
cp -n .env.example .env
python -m streamlit run app.py
```

Set the secrets described in the environment template before using real records. John Cuentas monitors the fellowship inbox. Use sender display name John Cuentas for borisruski7@gmail.com. Override it through `SOVEREIGN_ENGINE_OPERATOR_CONTACT` in the environment. Run the suite with `python -m pytest -q`. The release baseline is 1,035 passed, 0 failed, 3 skipped.

Use `./sovereign-engine --agent-stats` to read local ledger counts.

## Files and workflows

- `app.py`, `pages/` and `components/` provide the local operator interface.
- `api/` serves requests. `utils/` contains the ledger, deadline calculations, vault and evidence hashing.
- `utils/statutory_letters/` holds the Jinja2 templates used to prepare draft correspondence.
- `data/brokers.csv` holds contact details. Probe settings in `data/broker_probes.json` start in manual mode.
- `data/osint_catalog.json` starts empty. Add records to its tools array with a name, URL, source and categories to review them locally.

## Scope

The workflows cover California deletion requests, California DROP and New York record-sealing review under CPL § 160.57. Use the workspace for your own records or with the subject’s authorization. Review the evidence, recipient and statutory basis before signing or submitting correspondence. Keep personally identifying data and vault secrets out of version control.

Under New York CPL § 160.57, eligible convictions are automatically sealed. The records still exist, statutory exclusions apply, and law enforcement and other authorized parties retain access in specified circumstances. November 16, 2027 is the court rollout deadline. Counsel makes individual eligibility judgments. [New York Courts](https://www.nycourts.gov/cleanslate)

For a California deletion request submitted by an authorized agent, a business may require proof of signed permission and may ask the client to verify their identity or confirm the authorization directly. [California DOJ](https://oag.ca.gov/privacy/ccpa)

Broker work ends with a human-reviewed draft. Live submission is disabled. Staff verify each site’s terms and stop at challenges.

## Clinic pilot

The proposed paid pilot offers one supported annual seat per clinic for one workflow: verify a listing, draft the request, record approval, and reopen the follow-up. Onboard with synthetic cases. Before live use, demonstrate that switching clients isolates each client’s SQLite records, evidence and exports. Track staff minutes per reviewed request and missed follow-ups.
