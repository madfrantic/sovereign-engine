# Product roadmap after December 23

The proposed pilot serves New York legal aid clinics and reentry organizations. Keep identifiable case records on clinic-controlled devices. Use synthetic cases for demos, training and support.

## P0 · Weeks 1–2

Package a wheel and a zero-terminal desktop launcher. Guide a first-time operator through creating a vault key, locking the local vault and reopening it. Offer a synthetic demonstration before asking for client information. Show which case and broker a CAPTCHA interrupted, what the operator must do, and where to resume. Acceptance requires a new user to complete the demo, close the application and resume the correct manual task after restarting.

## P1 · Weeks 3–6

Give each case a separate local SQLite vault. Test switching between two synthetic clients and confirm that search, evidence and exports contain only the selected case. Produce a PDF summary and a CSV audit trail with a digest that can be checked after transfer. Sign broker-rule manifests, reject unverified updates and retain the last verified rules. Document retention, recovery, authorization and the limits of the screening guidance in the operator manual.

## P2 · Pilot and revenue

Recruit three to five New York clinics or reentry organizations for a supervised pilot. Test annual per-seat or per-clinic licensing with onboarding and support. Track setup completion, case mix-ups, unresolved challenges and staff time per reviewed case using aggregate counts. Evaluate a flat individual desktop license after the clinic pilot. Consider PostgreSQL only if measured concurrent access needs justify a separately approved architecture review. Keep cloud PII storage outside pilot scope.

## Counsel and operations review

Before live cases, ask counsel to review unauthorized-practice-of-law boundaries, screening and referral language, and documentation for CCPA authorized-agent requests. Review each broker’s terms and rate limits, define when staff must stop, and test that a challenge returns control to the operator. Require human review before sending a demand. Have clinic staff verify local access, backup and disposal procedures with synthetic records.
