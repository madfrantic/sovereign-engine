# Sovereign Engine clinic review

## 1. Sovereign Engine

A local privacy workspace for legal aid clinics and reentry organizations.

An advisor can review a listing with a client, prepare a request and keep the follow-up record on the clinic’s machine.

## 2. Two records, two decisions

A court record and a broker listing need separate review.

Counsel assesses the court record. For a broker listing, staff verify the match, confirm the client’s authorization and record the next action.

## 3. The New York timeline

November 16, 2027 is the court system’s implementation deadline.

Under CPL § 160.57, eligible convictions can be sealed. The record continues to exist. Statutory exclusions apply, and law enforcement and other authorized parties retain access in specified circumstances.

[New York Courts](https://www.nycourts.gov/cleanslate) [CPL § 160.57](https://www.nysenate.gov/legislation/laws/CPL/160.57)

## 4. From listing to follow-up

Start with a verified listing and finish with a dated case note.

Review the broker’s contact details. Prepare a draft with a Jinja2 template. A person reviews the recipient and signs off. Track the response deadline and retain evidence for the next appointment.

## 5. Inside the workstation

Python, FastAPI and Streamlit share a local SQLite ledger and encrypted PII vault.

Playwright supports browser workflows. A CAPTCHA calls for human review. A recorded SHA-256 digest lets staff check whether a saved evidence file has changed.

## 6. What staff can test today

Use synthetic records to walk through intake, drafting and evidence review.

The current master suite passed 1,040 tests with zero failures and three registry-dependent skips. Clinic-specific case isolation and a zero-terminal launcher are proposed sprint work.

## 7. A clinic-led pilot

Recruit three to five New York legal aid or reentry organizations.

Test an annual clinic or per-seat license with support. Measure time to prepare a reviewed request, open follow-ups at handoff and staff support needs. A flat desktop license is a secondary option.

## 8. NYCEDC fellowship request

Introduce us to budget holders at three to five New York legal aid clinics or reentry organizations.

We want to learn whether each clinic would pay for one supported annual seat. With a synthetic case, staff can compare time per reviewed request and missed follow-ups against their current process.

John Cuentas · borisruski7@gmail.com
