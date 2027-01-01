# Sovereign Engine architecture map

Sovereign Engine is a local-first privacy casework tool. An operator records an identity, reviews public exposure, drafts statutory deletion letters, tracks response clocks, and stores evidence on the machine that runs the app. Correspondence stops at drafts. The API and the UI do not send mail or submit broker opt-outs.

This map describes the tree as it stands after the architecture review on 1 January 2027. The older one-page note in `docs/ARCHITECTURE.md` remains the short summary.

## Entry points

| Entry | How it starts | Role |
|---|---|---|
| `app.py` | `python -m streamlit run app.py` | Primary operator UI. Vault gate, sidebar tools, campaign tracker, letter workflow. |
| `pages/*.py` | Streamlit multipage routes | Vault, Scanner, Queue, Evidence, Removals, Verification, Reports, OSINT Footprint, Settings, OSINT Toolkit, Admin, Playbook Radar. Each page calls `components.page_shell.setup()`. |
| `frontend/app.py` | `streamlit run frontend/app.py` | Separate exposure-desk UI that talks to the FastAPI service. Default backend URL is `http://127.0.0.1:8000`. |
| `api/main.py` | `uvicorn api.main:app` | Discovery, scoring, letter drafting, dry-run opt-out fill, review queue. Drafts only. |
| `sovereign_engine.py` / `main.py` / `sovereign-engine` | CLI | `--username`, `--domain`, or `--agent-stats`. |
| `agent_recon.py` | cron / manual | Re-checks campaign profile URLs and records whether a listing still resolves. |
| `start.sh` | local two-process launch | API on `127.0.0.1:8000` and Streamlit on `127.0.0.1:8501`. |
| `Dockerfile` + `docker-compose.yml` | containers | Image default CMD is the API. Compose runs API plus `app.py`. |
| `render.yaml` | Render blueprint | Hosted demo: Streamlit, `SOVEREIGN_ENGINE_DEMO_MODE=true`, health check `/_stcore/health`. |

Python 3.12 is the documented local runtime. The Docker image currently uses `python:3.11-slim`.

## Runtime shapes

`utils/runtime_mode.py` decides storage and feature gates.

- **Local install.** Durable SQLite under `data/`. Master-password vault gate. Optional per-case vaults at `data/cases/<case_id>/vault.db`.
- **Hosted / demo.** `SOVEREIGN_ENGINE_DEMO_MODE`, Streamlit Community Cloud, or `/mount/src`. Each browser session gets its own temp SQLite file, review queue, and evidence directory. Live scanning, headed Chrome, and facial recognition stay off.
- **Cloud vs desktop override.** The sidebar can describe the online or desktop shape. That switch does not turn demo storage on or off.

Every durable store is supposed to go through `runtime_mode.db_path()` (or the matching queue / evidence accessors) so demo visitors cannot share one file.

## Data flow

```text
Operator catalogs and local files
  data/brokers.csv
  data/broker_probes.json
  data/sites-unified.json          (optional, gitignored)
  data/osint_catalog.json          (starts empty)
  data/platform_privacy_contacts.json
        |
        v
Ingestion / readers
  broker_probe, site_registry, osint_catalog, privacy_contacts
        |
        v
Discovery
  recon_engine, footprint_scanner, broker_probe, email/holehe scanners,
  OSINT adapters, infra_checker
        |
        v
Scoring and casework
  identity_graph -> remediation / letter_compiler / jurisdiction_router
  tracker + campaign_manager + readiness_store + review_queue
        |
        v
Storage
  data/sovereign_engine_tracker.db     profile, tracker, campaigns, ledger tables
  data/sovereign_engine_review_queue.db
  data/sovereign_engine_usage_metrics.db
  data/cases/<id>/vault.db             optional isolated case
  data/evidence/                       hashed screenshots
  vault.salt / vault.verifier / .env   key material, gitignored
        |
        v
UI / API / exports
  app.py, pages/, frontend/app.py, api/main.py
  JSON / CSV / PDF / ICS / audit ZIP
```

A broker letter is drafted only after a person confirms the listing matches the subject. A URL alone is not treated as confirmation.

## Modules

### Root

| Module | What it does |
|---|---|
| `config.py` | Product strings, rooted file paths, statutory 45-day window, demo profile, theme tokens used by PDF export. |
| `app.py` | Streamlit home: unlock, case picker, nav, tracker, exports, optional background scheduler. |
| `sovereign_engine.py` | CLI scan and ledger stats. |
| `agent_recon.py` | Background campaign URL verifier. |
| `main.py` | Compatibility wrapper around the CLI. |

### `api/`

| Module | What it does |
|---|---|
| `api/main.py` | FastAPI routes, job store, API-key middleware, bind-host safety check. |
| `api/models.py` | Pydantic request bounds for scans, remediation, and opt-out fills. |

### `utils/` — storage and identity

| Module | What it does |
|---|---|
| `database.py` | Target profile CRUD, Fernet encryption, master-password vault, legacy key rotation. |
| `runtime_mode.py` | Demo vs local paths, cloud detection, feature gates. |
| `tracker.py` | Logged deletion requests and overdue math. |
| `campaign_manager.py` | Delisting campaign state machine and derived 45-day clocks. |
| `broker_ledger.py` | Agent profiles, brokers, scans, removals, evidence, activity. |
| `review_queue.py` | Human work the automation refused to finish. |
| `readiness_store.py` | Per-case readiness, listing verification, 45-day clocks. |
| `exposure_store.py` | Self-search answers and staleness. |
| `discovered_accounts.py` | Footprint hits persisted locally. |
| `profile_state.py` | Streamlit session profile helpers. |
| `usage_metrics.py` | Allowlisted event counters, no typed PII. |
| `client_context.py` | Visitor IP / connection description. |
| `admin_auth.py` | Owner-console key check. |

### `utils/` — discovery and brokers

| Module | What it does |
|---|---|
| `site_registry.py` | Loads the operator site list from `data/sites-unified.json`. Empty install returns no sites. |
| `wmn_dataset.py` | Local site-definition cache helpers. Does not download a third-party list. |
| `recon_engine.py` | Async handle probes against the site registry. |
| `footprint_scanner.py` / `footprint_matrix.py` | Broader footprint sweep and presentation matrix. |
| `broker_probe.py` | Broker registry merge and manual/query probes. Contacts come from `data/brokers.csv`. |
| `data_broker_scanner.py` | Thin facade over broker probes. |
| `broker_freshness.py` | `last_verified` staleness for broker contact rows. |
| `privacy_contacts.py` | Resolve a platform privacy email or DSAR URL. |
| `email_scanner.py` / `holehe_scanner.py` | Email exposure checks. |
| `google_dork.py` | Builds search URLs; does not submit removals. |
| `infra_checker.py` | DNS, RDAP, TLS for confirmed hosts. |
| `identity_graph.py` / `metadata_extractor.py` | Score account rows against seed identity. |
| `osint_aggregator.py` and `utils/osint/*` | GitHub, SEC, FEC, CourtListener, infrastructure lookups. |
| `osint_catalog.py` / `osint_watchlist.py` | Operator catalog and local watchlist. |
| `yandex_osint.py` | Optional reverse-image helper. |
| `facial_recognition.py` | Optional local face match; disabled in demo mode. |
| `spokeo_automation.py` | Headed Chrome search; human closes the window. Wait loop uses Playwright timeouts, not `time.sleep()`. |
| `optout_engine.py` | Dry-run form fill and evidence hashing. `dry_run=False` is refused. |
| `agent_engines.py` / `agent_scheduler.py` | Scan / verify jobs. No unattended submission. |
| `recon_worker.py` | HEAD-check campaign URLs. Only 404/410 count as removed. |

### `utils/` — letters, law, export

| Module | What it does |
|---|---|
| `letter_compiler.py` | Jinja render of statutory templates; filesystem-safe letter filenames. |
| `jurisdiction_router.py` | CCPA / GDPR / NY / generic template choice. |
| `remediation.py` | Compliance report and draft payloads with `requires_human_signoff`. |
| `mailto_builder.py` | Local mailto links for the operator to send. |
| `ny_sealing.py` | NY CPL sealing screens and draft motion text. |
| `audit_packager.py` | In-memory audit ZIP. |
| `data_export.py` / `pdf_generator.py` / `calendar_export.py` | JSON, CSV, PDF, ICS. |
| `playbook_store.py` | Local playbook ledger with PII-pattern rejection. |
| `validators.py` | Email and URL checks. |
| `applog.py` | Rotating local log. |
| `statutory_letters/*.j2` | CCPA, GDPR, generic, NY hybrid, platform erasure drafts. |

### UI packages

| Path | What it does |
|---|---|
| `components/vault_gate.py` | Master-password gate. Demo mode skips it. |
| `components/case_picker.py` | Switch installation workspace vs `data/cases/<id>/`. |
| `components/letters.py` | Confirm listing, draft, review, ZIP download. |
| `components/dashboard.py`, `master.py`, `results.py`, `footprint.py` | Home, dossier, broker results, footprint. |
| `components/nav.py`, `page_shell.py`, `theme.py` | Multipage chrome and stylesheet. |
| `components/admin_dashboard.py` | Owner console behind `SOVEREIGN_ENGINE_ADMIN_KEY`. |
| `pages/1_Vault.py` … `pages/12_Playbook_Radar.py` | Casework pages listed above. |
| `site/` | Static pitch page and deck PDF. |

`importers/` is not in this tree. `HANDOFF.md` records that upstream importers were retired. Broker contacts are the six rows in `data/brokers.csv`. Probe definitions in `data/broker_probes.json` ship in `manual` mode.

## External dependencies

### Python packages

Declared in `requirements.txt`: Streamlit, pandas, Jinja2, Playwright, icalendar, python-dotenv, cryptography, reportlab, fpdf2, requests, aiohttp, aiohttp-socks, APScheduler, FastAPI, uvicorn, pydantic, dnspython, python-whois.

Dev extras: pytest, httpx2.

### Local databases and files

- SQLite files listed in the data-flow section. All `*.db` files are gitignored.
- `.env` holds `ENCRYPTION_KEY` and optional `API_KEY` / admin key. Gitignored.
- Evidence PNGs under `data/evidence/` or a demo temp directory. Gitignored.

### Network services the running app may contact

These are operator-initiated or scan-initiated. Tests block AF_INET sockets.

| Dependency | Used by | Notes |
|---|---|---|
| Broker sites named in `data/brokers.csv` (Spokeo, MyLife, WhitePages, BeenVerified, TruePeopleSearch, Nuwber) | Manual search links, optional Spokeo Chrome flow, recon HEAD checks | Live opt-out submission is disabled. Probes default to manual. |
| Sites listed in an operator `data/sites-unified.json` | Handle scans | Clean checkout has an empty registry; `/api/scan` returns 503 until a local file exists. |
| Public OSINT APIs (GitHub, SEC, FEC, CourtListener, DNS/RDAP) | Dossier tools | Optional, identifier-bearing requests. |
| `ipinfo.io` | Approximate location, off by default | Sends the visitor IP when enabled. |
| California DROP (`privacy.ca.gov`) | UI link | External government service; the app does not file DROP requests. |

### Data-broker ingestion audit

The attached review of `gary23w/f-ck_data_brokers` is an upstream evaluation, not a description of this repository. This tree does not vendor that project, does not ship its mail/MCP/send runtime, and does not import its 1,000+ broker bundle. `data/brokers.csv` is a six-row local contact list. The audit's recommendation — offline reference data only, no live sender — matches the safety boundary already encoded here: drafts stay local, and a person submits.

## Dependency diagram

```mermaid
flowchart TB
  subgraph entry [Entry points]
    UI["app.py + pages/"]
    FE["frontend/app.py"]
    API["api/main.py"]
    CLI["sovereign_engine.py"]
    RECON["agent_recon.py"]
  end

  subgraph catalogs [Local catalogs]
    CSV["data/brokers.csv"]
    PROBES["data/broker_probes.json"]
    SITES["data/sites-unified.json"]
    CAT["data/osint_catalog.json"]
  end

  subgraph discover [Discovery]
    SR["site_registry"]
    BP["broker_probe"]
    RE["recon_engine"]
    OS["osint adapters"]
    INF["infra_checker"]
  end

  subgraph casework [Casework]
    IG["identity_graph"]
    REM["remediation / letter_compiler"]
    TR["tracker / campaign_manager"]
    RQ["review_queue"]
    RS["readiness_store"]
  end

  subgraph store [Storage]
    DB["SQLite vault / tracker / ledger"]
    EV["evidence files + SHA256"]
    KEY["vault salt + .env key"]
  end

  UI --> DB
  UI --> TR
  UI --> REM
  FE --> API
  API --> SR
  API --> RE
  API --> BP
  API --> IG
  API --> REM
  API --> RQ
  CLI --> SR
  CLI --> RE
  CLI --> INF
  RECON --> TR
  CSV --> BP
  PROBES --> BP
  SITES --> SR
  CAT --> OS
  SR --> RE
  RE --> IG
  BP --> REM
  IG --> REM
  REM --> TR
  TR --> DB
  RQ --> DB
  RS --> DB
  REM --> EV
  DB --> KEY
```

## Test coverage picture

CI (`.github/workflows/test.yml`) runs `pytest tests/ -v` on Python 3.12.

Local baseline on this review, after the bug-fix commit:

- **1,109 passed, 3 skipped**
- 50 `tests/test_*.py` files, about 11,800 lines of tests against about 37,000 lines of Python
- The 3 skips are OSINT Footprint page tests that need a built `data/sites-unified.json`, which a clean checkout does not ship

Coverage is densest around the Human Validation Zone: deadline math, demo/local DB routing, letter rendering, vault encryption, API key checks, and evidence hashing. Representative files:

| Area | Tests |
|---|---|
| API seam, auth, jobs | `test_api.py`, `test_release_hardening.py`, `test_ultrareview_regressions.py` |
| Vault, encryption, journal mode | `test_database.py`, `test_broker_agent.py` |
| Tracker / campaigns / readiness | `test_tracker.py`, `test_campaign_manager.py`, `test_readiness_card.py` |
| Demo isolation | `test_runtime_mode.py` |
| Letters, jurisdiction, NY sealing | `test_letter_compiler.py`, `test_jurisdiction_router.py`, `test_ny_sealing.py` |
| Broker probe, recon, opt-out dry run | `test_data_broker_scanner.py`, `test_recon_worker.py`, `test_optout_engine.py` |
| UI render | `test_app_render.py`, `test_agent_pages.py`, `test_admin_console.py` |
| Confirmed review regressions | `test_confirmed_regressions.py` |

What the suite does not prove: live broker interoperability, real Chrome against Spokeo, Render boot, or that a hosted temp file is deleted when a tab closes. Network calls are mocked or blocked. Ruff reports a large style backlog; it is not a CI gate. A cheap mypy pass on core modules only flagged missing dict annotations in `api/main.py`.

## Safety boundaries that shape the map

From `docs/SAFETY_BOUNDARIES.md`:

- No automated email and no automated opt-out submission
- Listing verification is a human step
- Encryption covers selected vault fields, not the whole database
- Demo mode uses synthetic data and per-session files
- Schema, deadline, template, logging, and browser-submit changes need human review
