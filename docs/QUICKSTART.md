# Sovereign Engine quickstart

Find where data brokers list you, draft deletion requests, and track the replies, with your records kept on your own computer.

**Before you start:** the app drafts letters and you send them. It cannot guarantee deletion, and it is not legal advice. California residents should also consider the state's free [DROP platform](https://privacy.ca.gov/drop/).

## 1. Install

You need Python 3.12, Git, and access to the pilot repository. On Linux or macOS:

```sh
git clone https://github.com/madfrantic/sovereign-engine.git
cd sovereign-engine
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-dev.txt
chmod 700 data
```

## 2. Start

```sh
python -m streamlit run app.py --server.address=127.0.0.1
```

Open <http://localhost:8501>. Keep the address setting: it stops other devices on your network from reaching the app. Press `Ctrl+C` to stop.

## 3. Set your master password

Choose a long, unique password and save it in a password manager. **It cannot be recovered.** Some information, including listing URLs, notes and evidence files, is not encrypted by the app, so turn on full-disk encryption too.

## 4. Complete one request

Practice with made-up details first.

1. **Fill in Identity Profile** with only the details you need.
2. **Find your listing** on one broker's site. The current catalog covers Spokeo, MyLife, WhitePages, BeenVerified, TruePeopleSearch and Nuwber.
3. **Confirm the match** in **Data Broker Deletion**. Add the listing URL if there is one. No letter is drafted until you confirm.
4. **Review the letter.** Check the recipient, the law cited and every personal detail.
5. **Send it yourself**, then log it so that the app can track the response date.
6. **Save the audit ZIP** before you close the session or switch cases.
7. **Check the listing again** after the broker replies, and periodically after that. Listings can return.

Optional scans send the username or email you enter to many outside sites, including adult and dating sites. Read the [privacy note](PRIVACY_NOTE.md) before running one.

## 5. Back up or remove your data

Stop the app first. To back up, copy the whole `data/` folder **and** the `.env` file, if there is one, to an encrypted drive. Both can be needed to read your records. To remove everything, delete the project folder, your exports and your backups.

## Pilot sites

- Use synthetic cases until you have confirmed that switching cases keeps each client's records, evidence and exports separate.
- Get written authorization from each client. The master password is shared across the install, so it does not separate staff members.
- Run it on a staff computer, not a public server.

## If something goes wrong

| Problem | Try |
|---|---|
| `python3.12` not found | Install Python 3.12, then repeat step 1 |
| Port 8501 is in use | Add `--server.port=8502` and open that port |
| A scan is slow or blocked | Wait, then check by hand. Blocked does not mean "not listed" |
| You want to check the install | Run `python -m pytest -q`. Expect no failures; a few tests may be skipped |

When reporting a bug, include the steps, the error and your version (`git rev-parse --short HEAD`). **Never include real personal information.** Report it in the pilot repository's [issue tracker](https://github.com/madfrantic/sovereign-engine/issues).
