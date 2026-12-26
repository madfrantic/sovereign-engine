# Competitive and buyer-trust notes

For clinic directors evaluating Sovereign Engine as a local casework aid. These notes describe product boundaries. They are not a sales claim and not legal advice.

## 1. Search and verify first

Staff confirm an active listing, or record an explicit staff-verified match, before Sovereign Engine generates a broker draft packet. The clinic does not send blind opt-outs that would expose client PII to brokers that do not hold the record.

## 2. Distinct-source reporting

Summaries keep **distinct brokers / sources** separate from **exposed fields**. One Spokeo listing with seven fields is reported as `1 broker · 7 fields`, not as seven removals.

## 3. Local SQLite custody

Casework stays in local SQLite on the clinic machine. There is no annual consumer lock-in and no scraping-parent conflict: the hosted demo is synthetic and session-scoped, and live broker auto-submission stays off.

## 4. Honest statutory boundaries

US privacy duties are a patchwork. Broker drafts and 45-day follow-up tracking are separate from NY Clean Slate (CPL § 160.57) sealing eligibility. Credit bureaus, ad or health-inference networks, and dark-web sources stay out of scope for this workspace and go to manual or counsel review.

Counsel reviews eligibility and correspondence. Drafts are for staff review.
