# Safety boundaries

Sovereign Engine handles personal data and produces draft legal correspondence.
The following areas require manual review before a change is accepted:

- statutory request text and jurisdiction routing;
- response-deadline calculations;
- database schema or encryption/key-derivation changes;
- logging changes that could capture personal data;
- browser automation that could submit an opt-out request;
- any path that changes an unknown verification result into a negative result.

## Automation limits

Automation may discover public signals, create drafts, calculate review dates,
capture evidence, and prepare exports. Correspondence stops at drafts and local exports. Automated emails and
automated opt-out submissions are prohibited. The operator submits separately
through the recipient’s designated channel.

## Verified listings

A broker letter requires a person's explicit confirmation that the listing
matches the subject. A URL alone never qualifies, including one found by an
automated search. Unconfirmed brokers are never marked ready to send.

## Data handling

- Case data is stored on the operator’s machine. Encryption at rest is partial: the app encrypts name, email, phone, city, state, ZIP codes and identity fields saved in the Vault. It does **not** encrypt birth year, Vault profile names, related people and their shared details, listing URLs, discovered accounts, notes, evidence files or exports. Use full-disk encryption. Treat local databases, evidence files and exported packets as sensitive.
- Username, email and domain scans send the identifier being checked to third-party sites, which can include adult and dating sites. Run them only for yourself or an authorized subject.
- [PRIVACY_NOTE.md](PRIVACY_NOTE.md) has the full disclosure.
- Runtime databases, keys, logs, screenshots, and evidence are excluded from Git.
- Demo mode uses synthetic data and per-session temporary storage.
- Network-dependent tests use mocks rather than live identities or broker sites.

## Required verification

Run the complete test suite after changes to application code. Legal templates,
deadline rules, encryption behavior, and schema changes also require a human
review independent of the automated tests.
