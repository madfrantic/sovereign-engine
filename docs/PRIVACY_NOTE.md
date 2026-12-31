# Privacy and data minimization

*Draft, 29 December 2026. Applies to the local install. Needs legal review before publication.*

**In short:** your case records are stored on your computer. We do not run a server that receives them. Some optional lookups contact outside services, and any request you send necessarily gives information to its recipient.

## What is stored, and where

Sovereign Engine keeps its records in SQLite database files in the `data/` folder of your install. Evidence screenshots and exports are ordinary files that you control.

| Stored locally | Encrypted by the app? |
|---|---|
| Name, email, phone, city, state, ZIP codes, and identity fields saved in the Vault | Yes |
| Birth year, Vault profile names, and related people with their shared addresses, phone numbers and accounts | **No** |
| Listing URLs, discovered usernames and accounts, broker status, dates and notes | **No** |
| Evidence screenshots and exported ZIP or PDF files | **No** |

Your master password derives the encryption key. We do not store the password and cannot recover it. Because encryption covers selected fields and not the whole database, use full-disk encryption and a separate account on any shared computer.

## What we do not collect

We do not receive your case records, letters, evidence or master password. The app sends us no usage analytics. It keeps simple event counts, such as letters generated, on your computer.

If you buy a plan or contact support, we and our payment provider will hold the details needed for that transaction or conversation. Please never send us real case data in a support request.

## What leaves your computer

- **Scans.** Username, email and domain checks send those identifiers to the sites being checked. This can include adult and dating sites. Those sites also see your IP address.
- **Approximate location.** If you tick "Reveal approximate network location", your IP address is sent to ipinfo.io. It is off by default.
- **Requests you send.** A deletion request gives its recipient the details in the letter. You send it yourself. The app does not submit broker requests for you.

The hosted demo is different: it runs on a shared server with sample data. Do not enter real personal information there.

## Why we require a verified listing first

A deletion request contains the details a broker needs to find you, usually your name, location and email. Sending one to a broker that has no record of you could give it information it did not have. We therefore will not draft a broker letter until you confirm that a listing matches. A URL alone is not enough.

1. **Find** the listing on the broker's site.
2. **Confirm** that it is about you, or about someone who has authorized you to act. Record its URL if there is one.
3. **Review** the draft and remove anything the broker does not need.
4. **Send** it yourself and log the date.

This check relies on your judgment. The software does not independently prove that a listing is yours. It also means a broker may hold data about you that has no public listing. California residents can address registered brokers together, at no cost, through the state's [DROP platform](https://privacy.ca.gov/drop/).

## Keeping and deleting data

- Notes on completed requests are cleared 30 days after completion, the next time you open the request tracker. Other request records remain until you delete them.
- Deleting a Vault profile removes its encrypted fields. Recorded scans and removals are kept.
- To remove everything, delete the install folder, your exports and any backups. Ordinary deletion may leave recoverable traces on a disk, which is another reason to use full-disk encryption.

Questions: *no privacy contact address has been set up yet. Add one before publishing this note.*
