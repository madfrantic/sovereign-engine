# Sovereign Engine handoff

## 1. Main goal

Rebuild the local application from pinned commit c8b7dd16abe44e169f2d631e1db91d2be02c6327 with its own identity and operator-controlled catalogs.

## 2. Where things stand

The source export excludes untracked files. The owner authorized reuse of the identified application ports. The ledger uses SQLite. The release baseline is 1,040 passed, 0 failed, 3 skipped on master.

## 3. Key files

The CLI lives in `sovereign_engine.py`. Operator settings live in `config.py`. Tool records live in `data/osint_catalog.json`. The broker registry and probe defaults live in `data/brokers.csv` and `data/broker_probes.json`.

## 4. What changed

Retired the comparison subsystem, pitch site, legacy artwork, external catalog contents and upstream importers. Local readers support an empty installation. Broker challenge routing uses local probe metadata. The December review deck and product roadmap describe the proposed clinic pilot.

Under New York CPL § 160.57, eligible convictions are automatically sealed. The records still exist, statutory exclusions apply, and law enforcement and other authorized parties retain access in specified circumstances. November 16, 2027 is the court rollout deadline. Counsel makes individual eligibility judgments. [New York Courts](https://www.nycourts.gov/cleanslate)

For a California deletion request submitted by an authorized agent, a business may require proof of signed permission and may ask the client to verify their identity or confirm the authorization directly. [California DOJ](https://oag.ca.gov/privacy/ccpa)

Broker work ends with a human-reviewed draft. Live submission is disabled. Staff verify each site’s terms and stop at challenges.

The proposed paid pilot offers one supported annual seat per clinic for one workflow: verify a listing, draft the request, record approval, and reopen the follow-up. Onboard with synthetic cases. Before live use, demonstrate that switching clients isolates each client’s SQLite records, evidence and exports. Track staff minutes per reviewed request and missed follow-ups.

## 5. Failed approaches

**FAILED — DO NOT REPEAT**. Local-socket restrictions stalled the in-process API test client. Use the isolated test environment with local socket support. The old attribution test assumed a bundled provider. The API now returns the local document's attribution with an operator fallback.

## 6. Next steps

1. Review the remaining runtime and fixture addresses in the verification inventory.
2. John Cuentas confirmed that he monitors the fellowship inbox. Use John Cuentas as the sender display name for borisruski7@gmail.com.
3. Supply local site definitions if exercising registry-dependent integration tests.
