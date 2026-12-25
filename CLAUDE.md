# Reqwatch — CLAUDE.md

## Purpose
Reqwatch watches the public job boards of about 50 target companies on Greenhouse, Lever and Ashby. Every hour it does steps 1–4; step 5 runs twice a day:
1. pulls every open posting through each platform's public JSON API,
2. normalizes the three formats into one schema,
3. dedupes reposts (the same job republished under a new ID),
4. classifies each posting by role family and level using rules,
5. emails each subscriber the new postings that match their filters, at 09:30 and 16:30 Eastern, grouped by company.

The core of the product is the **first-seen timestamp**. Applying early matters, so every posting carries `Spotted 47 min ago`, and the system measures its own alert latency.

**Demo moment (under 60 seconds):** start one ingest run → a digest arrives in Adam's inbox with new postings → open one → the stats page on GitHub Pages shows the updated numbers.

**Portfolio line:** "I built a multi-source ingestion pipeline with dedupe, idempotent sends and measured alert latency."

**Level:** aimed at L5 (real users); the user boxes won't be met in this version (DESIGN.md §1). **Ingest live by:** Thursday, December 24, 2026. **Ship:** Sunday, December 27, 2026, after 72 hours of hourly runs. If ingest is late, the ship date moves with it.

---

## Collaboration mode (read first, every session)

> **Override by Adam, 2026-12-23:** skip the design review and build. Section approvals, `docs/tasks.md` approval and explain-back questions do not block implementation. Where DESIGN.md has a draft, build the draft.

Adam makes every design decision. Claude asks, writes the answers down, reviews, then implements.

### Who writes what
| Adam owns | Claude writes (only after Adam approves the relevant DESIGN.md section) |
|---|---|
| Every decision in `DESIGN.md`; approval of every section | Implementation code |
| Approval of every ADR in `docs/adr/` (Claude drafts them from Adam's answers) | Tests, fixture loader, CI config |
| Approval of the SQL schema (Claude drafts it) | Refactors Adam asks for |
| Classification rules (`docs/classify.md`) | Templates and CSS from the approved spec |
| The final cut of `config/companies.yaml` (Claude suggests companies) | README prose, which Adam edits |
| Hand labels in `tests/eval/titles.json` (100 titles) | |
| Approval of every word of user-facing copy (Claude drafts it) | |

### Plan Mode review protocol
- **Do not propose an architecture.** Read `DESIGN.md` and review it.
- Ask **one question at a time**, at most 3 per round, then wait.
- Every question targets one of: correctness, failure modes, email deliverability, data integrity, user privacy/consent, testability, or the ship date.
- Challenge **at least one decision in every section**. Make Adam defend it.
- **Never answer your own question.** If Adam says "I don't know", give 2–3 options with concrete trade-offs and **no recommendation**. Adam picks one and Claude drafts the ADR for approval.
- Mark sections explicitly: `§4 Email: APPROVED`. Write no code for a section until it's approved.
- When every section is approved, generate `docs/tasks.md`: an ordered task list where each task has an acceptance check and a time estimate and cites its DESIGN.md section.

### During implementation
- Before writing non-trivial code, state which DESIGN.md section it implements.
- If the code needs a decision DESIGN.md doesn't cover, **stop and ask**.
- If implementation reveals a design flaw, stop and explain. Adam updates DESIGN.md or writes an ADR before work continues.

### Explain-back (the start of every session after Session 1)
3 questions on the previous session's code, mixing "what happens when…", "why does this line…" and "how would you test…". Write no new code until all 3 are answered correctly in Adam's own words.

---

## Tech stack (pin these exact versions)

No web app in this version (ADR-0004). This project's difficulty is the pipeline and email.

| Package | Version | Role |
|---|---|---|
| Python | 3.13 | Runtime |
| flask | 3.1.3 | Later: only when there is a web app |
| gunicorn | 27.0.1 | Later: only when there is a web app |
| psycopg[binary] | 3.3.9 | Postgres driver. Plain SQL, no ORM. `prepare_threshold=None` on pooled connections. |
| httpx | 0.29.0 | Job-board clients and Resend REST calls (no Resend SDK) |
| pyyaml | 6.0.5 | `config/companies.yaml` |
| python-dotenv | 1.2.4 | Local env vars |
| pytest | 9.2.0 | Tests |
| ruff | 0.17.6 | Lint + format |
| @playwright/test (Node 22) | 1.65.1 | Screenshot loop only (`npm run shots`) |

Signed tokens (`itsdangerous`) are for the later web app only.
Database: Postgres 17, locally via `docker compose`, hosted on Neon (ADR-0004).
Migrations: numbered plain-SQL files applied by `python -m reqwatch.db.migrate`.

---

## Starting folder layout (DESIGN.md may change it; if it does, update this section)
```
reqwatch/
├── CLAUDE.md
├── DESIGN.md                     # Adam decides, Claude writes down
├── README.md
├── docker-compose.yml
├── config/companies.yaml         # name, ats, token, (region for Lever EU)
├── config/subscribers.yaml       # one entry; the address itself comes from ADMIN_EMAIL (ADR-0006)
├── docs/
│   ├── adr/
│   ├── classify.md               # rules; draft by Claude
│   └── tasks.md                  # generated from approved DESIGN.md
├── reqwatch/
│   ├── config.py
│   ├── sources/                  # base.py (interface), client.py (rate limit), greenhouse.py, lever.py, ashby.py
│   ├── fetch.py                  # reads boards one by one; one failure never stops the rest
│   ├── companies.py              # `verify` command
│   ├── normalize.py              # raw → Posting (pure)
│   ├── locations.py              # raw location → buckets (pure)
│   ├── dedupe.py                 # repost detection (pure)
│   ├── classify.py               # title → family, level (pure)
│   ├── ingest.py                 # one run: fetch → normalize → upsert → mark closed
│   ├── store.py                  # saves a run: new, changed, closed, reposted
│   ├── subscribers.py            # consent file → database, unsubscribe
│   ├── match.py                  # subscriber filters × new postings (pure)
│   ├── digest/                   # slots.py, build.py, render.py (pure), send.py, deliver.py
│   ├── db/                       # migrations/, migrate.py, queries
│   ├── stats.py                  # numbers and newest jobs for the public page
│   ├── page.py                   # fills in the public page (pure)
│   ├── web/                      # page.html, static/ (CSS, JS, fonts); no web app in this version
│   └── eval.py                   # classifier accuracy against titles.json
├── tests/
│   ├── unit/
│   ├── contract/                 # each adapter against a saved response
│   ├── integration/              # needs postgres (Session 2)
│   ├── fixtures/boards/          # real JSON responses, 2 snapshots per ATS (t0, t1)
│   └── eval/titles.json          # 100 hand-labeled titles
├── tests/visual/                 # playwright shots
└── .github/workflows/{ci.yml, ingest.yml}
```

---

## Commands
```bash
docker compose up -d db
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
python -m reqwatch.db.migrate
python -m reqwatch.companies verify          # every token in companies.yaml returns 200 + ≥0 jobs
python -m reqwatch.ingest --once             # one full run: save, then send any due digest
python -m reqwatch.ingest --once --dry-run   # fetch + report, no writes, no email
python -m reqwatch.ingest --once --no-email  # save, never send
python -m reqwatch.digest --preview          # write the last 48 h as a digest to preview/, send nothing
python -m reqwatch.digest --to-self          # send the due digest now, without a new ingest
python -m reqwatch.subscribers unsubscribe ADDRESS
python -m reqwatch.stats site                # build the public page into site/
python -m reqwatch.eval                      # classifier accuracy vs titles.json
# flask --app reqwatch.web.app run --port 5002   # not in this version
pytest
ruff check . && ruff format --check .
npm run shots                                # check the page, then screenshots/{390,1440}-site.png, {390,640}-digest.png
```
CI runs on every push: ruff, pytest (Postgres service container), and `python -m reqwatch.eval` (family and level scored separately; fails if either is below 90%). CI makes zero network calls; adapters are tested against committed fixtures.

---

## Non-negotiable external rules
- **Polite fetching.** One shared HTTP client for all job-board APIs: `User-Agent: Reqwatch/1.0 (<Adam's email>)`, at most 1 request per second, 20 s timeout. One list request per company per run. Never fetch HTML career pages, only the public JSON APIs.
- **No LinkedIn, Indeed, Handshake or anything behind a login.**
- **Email budget.** Resend's free plan allows 100 emails/day and 3,000/month, counting confirmations. The sender refuses to send once the day's count reaches `EMAIL_DAILY_CAP` (default 90) and logs the skipped sends. Never retry a send without an idempotency key.
- **Sending domain.** Resend only delivers to other people from a verified domain. This version uses `onboarding@resend.dev`, which reaches Adam only (ADR-0002).
- **Consent.** Nobody gets a digest without `confirmed_at`. While Adam is the only reader, it is filled in by hand and unsubscribing uses a `mailto:` address in the footer and the `List-Unsubscribe` header (ADR-0006). **Required before a second subscriber:** a clicked confirmation link, and one-click unsubscribe that takes effect immediately with no login.
- **Privacy.** Store only an email address, filters, and send events. After an unsubscribe, keep only a keyed hash of the address (ADR-0005). The public page shows totals and public job postings, never a filter and never an address. Never log full addresses; log a hash. Never commit anyone's address but Adam's.
- **Secrets** live in env vars only. `.env` is gitignored; `.env.example` is committed.

---

## Design system (read before writing any template)

### The anchor
**Site = the arrivals board at an airport** (Adam, 2026-12-24: no newspaper look, be creative). A new job landing is an arrival. Orange field, pale sky, dark split-flap board of real jobs. Board tiles always fold like the real thing (`web/static/flaps.js`): the top half falls over the hinge and the letters step through in order. Three adjectives: **bright, exact, awake.**
**Email = the same board, in an inbox.** Orange page, dark board, flap-style times, jobs grouped by company. The plain-text part must read well on its own.

### Tokens (`reqwatch/web/static/tokens.css`)
The file is the source of truth. Roles: `--color-field` (windsock orange), `--color-paper-2` (sky), `--color-paper` (page), `--color-ink` (text and board), `--color-flap` / `--color-flap-ink` (board cells). Spacing uses `--space-*`; corners are square.

Faces: B612 for everything, B612 Mono for flaps, figures and code, self-hosted from `@fontsource` with no Google Fonts request. **Email exception:** email clients don't load web fonts, so email uses Verdana and a monospace stack, tables, inline styles and hex colours only.

### Listing format (email)
```
Example Co
Data Analyst, New Grad
Boston, MA
Spotted 47 min ago, at 08:53 ET
Data & analytics, new grad. Via Greenhouse.
```
The subject names the companies: `2 new jobs: Lyft and OpenAI`. Postings older than 24 h when sent have dimmed times. Reposts carry a `Repost` tag. A job already more than 24 h old when first seen also shows its publish date. A day with no matches sends nothing; never send an empty digest.

### Pages
- **Landing page** (static, GitHub Pages, rebuilt every run): the 8 newest jobs across all companies, a slider that answers "when would I hear?", every company, three guarantees, the log (postings seen, last run, both medians, digests sent, confirmed subscribers), setup commands. Never show a subscriber's filter or matches.
- Later, with a web app: `/`, `/confirm/<token>`, `/prefs/<token>`, `/unsubscribe/<token>`. One column, one action each.

### Copy voice
Site: plain sentence case, short. Email: the same voice, `3 new jobs landed`. No exclamation marks, no "🚀", no "We're excited".

### BANNED — do not produce any of these
- Inter, Roboto, Arial, system-ui or Poppins as a visible typeface on the site
- Gradients; purple/indigo; dark-mode "SaaS" hero sections
- Rounded cards, drop shadows, `border-radius` > 0
- Charts, KPI tiles, dashboards. The log is one figure and a table.
- Newspaper styling on the site or in email: cream paper, serifs, small caps, datelines
- Emoji, icon libraries, spinners, toasts, modals
- Tracking pixels and third-party analytics scripts
- Centered body text; gray-50/slate backgrounds

### Screenshot critique loop (mandatory after any template change)
`npm run shots` → open every PNG → write exactly 3 ranked issues against the anchor, BANNED list and spacing scale → fix → re-run → only then report done. Digest emails are checked by rendering the HTML to a file and screenshotting it at 390 and 640 px.

---

## Coding conventions
- **Python:** type hints everywhere. `sources/*` only fetch and return raw dicts. `normalize`, `dedupe`, `classify`, `match` and `digest/build` are pure functions with no DB and no network. All SQL is parameterized.
- Every adapter implements the same interface and has a contract test against its committed fixture: required fields present, timestamps timezone-aware UTC, URLs absolute.
- Every bug fix comes with a test that fails before the fix.
- Commit at every session checkpoint, e.g. `session-2: double opt-in + first real digest`.

---

## Definition of done (Sunday)
**Engineering**
- [ ] `DESIGN.md` decided by Adam, every section APPROVED; at least 4 ADRs approved and committed
- [ ] Classifier ≥ 90% for family and ≥ 90% for level on 100 hand-labeled titles, enforced in CI
- [ ] Running ingest twice on the same fixture snapshot creates zero new postings and sends zero emails (integration test)
- [ ] The t0 → t1 fixture pair produces exactly the expected new, closed and reposted sets (integration test)
- [ ] A crash between "send" and "record sent" never double-sends to a subscriber (idempotency test)
- [ ] Unconfirmed addresses never receive a digest; unsubscribed addresses never receive anything (tests)
- [ ] Daily email cap enforced (test)
- [ ] Hourly scheduled ingest running on `main` for ≥ 72 h with a visible last-run status; CI green
- [ ] README: demo GIF, architecture diagram, links to DESIGN.md and ADRs, commands, a data-sources and privacy note

**Users (the L5 gate)** — not reachable in this version; report as not met, with the cause (DESIGN.md §1)
- [ ] ≥ 25 confirmed subscribers who are not Adam
- [ ] ≥ 10 unique subscribers clicked at least one posting (from our own click redirect, not opens)
- [ ] Median alert latency (email sent − first seen) reported on the stats page with the real number (this one can be met)
- [ ] Feedback from ≥ 3 users written into the retro
- [ ] LinkedIn post drafted with the real numbers

## Stretch, in this order (only after every box above is checked)
1. Weekly "who's hiring" summary line in the digest: companies with the most new postings matching your filters
2. MCP server over the posting history (reusing the Week 2 pattern): `new_postings(family, level, since)`

## Do NOT build
- Scraping HTML career pages, LinkedIn or any logged-in source
- Workday, iCIMS, Taleo or any ATS beyond Greenhouse, Lever and Ashby
- Applying to jobs, resume parsing or resume matching
- LLM classification (rules only, per `docs/classify.md`), unless the eval sits below 90% after the rules pass, and then only with an ADR
- Passwords or OAuth: when there is a web app, email + signed links only
- SMS, push, Slack or Discord alerts
- A posting search UI or browsing the full database on the site
- Mobile app, browser extension
- Admin panel (use SQL)
