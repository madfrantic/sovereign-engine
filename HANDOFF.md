# Sovereign Engine handoff

## 1. Main goal

Rebuild the local application from pinned commit c8b7dd16abe44e169f2d631e1db91d2be02c6327 with its own identity and operator-controlled catalogs.

## 2. Where things stand

The source export excludes untracked files. The owner authorized reuse of the identified application ports. The ledger uses SQLite. The release baseline is 1,035 passed, 0 failed, 3 skipped on master.

## 3. Key files

The CLI lives in `sovereign_engine.py`. Operator settings live in `config.py`. Tool records live in `data/osint_catalog.json`. The broker registry and probe defaults live in `data/brokers.csv` and `data/broker_probes.json`.

## 4. What changed

Retired the comparison subsystem, pitch site, legacy artwork, external catalog contents and upstream importers. Local readers support an empty installation. Broker challenge routing uses local probe metadata. The December review deck and product roadmap describe the proposed clinic pilot.

## 5. Failed approaches

**FAILED — DO NOT REPEAT**. Local-socket restrictions stalled the in-process API test client. Use the isolated test environment with local socket support. The old attribution test assumed a bundled provider. The API now returns the local document's attribution with an operator fallback.

## 6. Next steps

1. Review the remaining runtime and fixture addresses in the verification inventory.
2. Confirm that the configured operator contact, borisruski7@gmail.com, is appropriate for the installation.
3. Supply local site definitions if exercising registry-dependent integration tests.
