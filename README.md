# Reqwatch

[![ci](https://github.com/adam-elharouchi/reqwatch/actions/workflows/ci.yml/badge.svg)](https://github.com/adam-elharouchi/reqwatch/actions/workflows/ci.yml)

Reqwatch reads the public job boards of 70 companies every hour, records when it first saw each
job, and emails the new ones that match a filter at 09:30 and 16:30 Eastern.

[<img src="docs/images/demo.gif" width="720" alt="Demo: the board of new jobs flips into place, a run reads 70 job boards in 77 seconds, and a slider shows when each job would be emailed">](https://adam-elharouchi.github.io/reqwatch/)

*The live site and a real run on December 24, 2026. The run is sped up.*

Applying early matters, so every job in the email says how long ago it was found:

```
Data Analyst, New Grad
Boston, MA
Spotted 47 min ago, at 08:53 ET
```

<img src="docs/images/digest.png" width="320" alt="A digest email with four sample job postings, grouped by company">

*Sample data. Real digests look the same.*

**Live:** [adam-elharouchi.github.io/reqwatch](https://adam-elharouchi.github.io/reqwatch/), rebuilt every hour with the newest jobs.

## How it works

```mermaid
flowchart LR
  boards["Job boards<br>Greenhouse, Lever, Ashby"] --> ingest["Hourly ingest<br>GitHub Actions"]
  ingest --> db[("Postgres")]
  db --> digest["Match and build digest"]
  digest --> resend["Resend"] --> inbox["Inbox"]
  db --> stats["Landing page<br>GitHub Pages"]
```

- **One format from three.** Each board has its own adapter. Everything after it works on one `Posting` type.
- **The first-seen time never changes.** Not when a job is edited, closes and comes back, or is republished under a new ID.
- **A broken board is not a closed board.** A timeout, an error, or 0 jobs where there were some changes nothing for that company. A job closes only after 3 successful reads in a row without it.
- **Reposts are labelled.** Same company, title and location as a job that just disappeared, under a new ID: it's sent with a `Repost` tag.
- **No double emails.** The finished email is saved before it's sent. After a crash, the next run repeats the same request with the same idempotency key, so Resend delivers it once.

## Run it

You need Python 3.13 and Docker. No accounts or keys.

```bash
docker compose up -d --wait db
python3.13 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env
python -m reqwatch.db.migrate
python -m reqwatch.ingest --once --no-email   # about 2 minutes: one request per second
python -m reqwatch.digest --preview           # writes preview/digest.html
python -m reqwatch.stats site                 # writes site/index.html
```

Change what the digest includes in [`config/subscribers.yaml`](config/subscribers.yaml), and the companies in [`config/companies.yaml`](config/companies.yaml).

| Command | What it does |
|---|---|
| `python -m reqwatch.companies verify` | Check that every company's board still answers |
| `python -m reqwatch.ingest --once --dry-run` | Read every board and print counts, without saving |
| `python -m reqwatch.eval` | Score the classifier on 100 labeled titles |
| `pytest` | Run the tests; the database ones need the Postgres container |
| `npm install && npm run shots` | Check the landing page, then screenshot it and the email |

## Switch on the hourly job and email

1. Create a [Neon](https://neon.tech) Postgres 17 project and a [Resend](https://resend.com) API key.
2. Add these repository secrets: `DATABASE_URL` (Neon's pooled connection string), `RESEND_API_KEY`, `EMAIL_HASH_KEY` (`openssl rand -hex 32`, with a backup) and `ADMIN_EMAIL` (the address on the Resend account).
3. Enable the `ingest` workflow and run it once.

## Data and privacy

- Reads only the public JSON feeds that companies publish through Greenhouse, Lever and Ashby. One request per company per run, at most one per second. No scraping, no logins.
- Stores job titles, locations, links and dates. Job descriptions are not stored.
- Stores a subscriber's address, filters and what was sent to them. After an unsubscribe only a keyed hash of the address is kept, so it can't be added again.
- No tracking pixels and no click tracking. The landing page shows totals and public postings, never anyone’s filter.

## Known limits

- Only the owner can receive email until there's a verified domain, a confirmation link and one-click unsubscribe.
- Jobs are sorted by title alone. Titles with no level word, like "Data Analyst", count as mid-level.
- The 100 eval titles were labeled by the same author as the rules, so the score is optimistic.
- A board that returns only part of its jobs isn't detected.
- Lever gives a creation date, not a publish date, so its discovery delay is less exact.

## Design

[DESIGN.md](DESIGN.md) has the decisions and [docs/classify.md](docs/classify.md) the title rules. Decision records:
[reposts](docs/adr/0001-repost-rule.md) ·
[sending domain](docs/adr/0002-sending-domain.md) ·
[cadence](docs/adr/0003-delivery-cadence.md) ·
[hosting](docs/adr/0004-hosting.md) ·
[unsubscribe data](docs/adr/0005-unsubscribe-data.md) ·
[consent by hand](docs/adr/0006-manual-consent.md)
