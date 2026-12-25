# Reqwatch — Design

> **Author:** Adam El Harouchi · **Reviewer:** Claude Code · **Status:** DRAFT. Adam skipped the review on 2026-12-23 and asked for the build to start.
>
> **Decided** = Adam chose it. **Draft** = Claude wrote it from Adam's decisions and Adam still has to approve it. `TODO-ADAM` = something only Adam can finish.

---

## Known constraints (facts, not decisions)

| Constraint | Fact |
|---|---|
| Greenhouse | `GET boards-api.greenhouse.io/v1/boards/{token}/jobs`. No auth. The list includes `first_published`. |
| Lever | `GET api.lever.co/v0/postings/{site}?mode=json`. No auth. Some sites on `api.eu.lever.co`. Site names are case-sensitive. The list includes `createdAt` only. |
| Ashby | `GET api.ashbyhq.com/posting-api/job-board/{name}`. No auth. The list includes `publishedAt`. |
| Resend free plan | 100 emails/day, 3,000/month. Without a verified domain, `onboarding@resend.dev` reaches the account owner only. Idempotency keys last 24 hours; reusing one with different content returns 409. |
| GitHub Actions | Runs can be delayed, worst at `:00`. Schedules in a public repo stop after 60 days without repo activity. Runners keep nothing between runs. |
| GitHub Pages | Static files only. Free for public repos. |
| Neon free Postgres | Sleeps after 5 min idle. Use the pooled connection with `prepare_threshold=None`. |
| Budget | ≤ $5/week |

**Dates (decided):** ingest live by Thursday, Dec 24, 2026. Ship Sunday, Dec 27, 2026, after 72 hours of hourly runs. If the ingest goes live late, the ship date moves by the same number of days. These replace the dates in `docs/sessions.md`.

## What this version is

A pipeline in GitHub Actions that emails Adam twice a day. There is no web app, so no sign-up, confirm, preferences or unsubscribe pages, and no click redirect.

**Boxes that will not be met:** 25 confirmed subscribers, 10 unique clickers, feedback from 3 users, and a LinkedIn post with real user numbers. The cause is the sending domain (§6.1) and the missing web app (§8.1). Every Engineering box can still be met.

---

## §1 Users and success · Status: ☐

1. **Decided — users:** AEH (Adam), OB, NS and YC. All four want new grad Data & Analytics jobs.
   - **Decided 2026-12-23:** Adam's filter also takes MID, so titles with no level word ("Data Analyst") are sent. Accepted cost: some will ask for experience.
2. **Decided — today:** Adam checks career pages by hand and sees a job about a week after it goes up.
3. **Decided — promise:** "Hear about new jobs at your target companies within a day, not a week." **Worst email:** the same job again.
   - Known tension: labelled reposts are still sent (§4.2), so a reader can see a job twice.
4. **Decided — invites:** none this round. Email reaches only Adam, so OB, NS and YC join once there is a verified domain.
5. **Decided — success:** the user boxes are reported as not met, with the cause. **Active user** = someone who applied to at least one job found through Reqwatch in the last 7 days, noted by hand.

---

## §2 Sources and ingestion · Status: ☐

1. **Decided — companies:** Claude suggested 70 with working boards; Adam cuts the list to about 50. `TODO-ADAM` — cut `config/companies.yaml`. Tokens are checked with `python -m reqwatch.companies verify`. Until the cut, all 70 are read.
2. **Fields, checked against real responses on 2026-12-23** (Stripe 726 jobs, Palantir 315, Ramp 178; each field was present on every job):

   | | Greenhouse | Lever | Ashby |
   |---|---|---|---|
   | Posting ID | `id` | `id` | `id` |
   | Title | `title` | `text` | `title` |
   | Location | `location.name` | `categories.allLocations` | `location` + `secondaryLocations` |
   | Publish time | `first_published` | `createdAt` (ms; creation, not publishing) | `publishedAt` |
   | URL | `absolute_url` | `hostedUrl` | `jobUrl` |

   One real record each, long fields left out:
   ```json
   {"id": 8138044, "internal_job_id": 3522152, "title": "Account Executive, AI Sales", "location": {"name": "San Francisco, CA"}, "first_published": "2026-09-18T13:27:51-04:00", "updated_at": "2026-12-15T17:31:45-05:00", "absolute_url": "https://stripe.com/jobs/search?gh_jid=8138044"}
   {"id": "6ed76ce8-4156-4b60-b120-403538bd66cd", "text": "Administrative Business Partner", "categories": {"location": "Singapore, Singapore", "allLocations": ["Singapore, Singapore"]}, "createdAt": 1786469891368, "workplaceType": "hybrid", "hostedUrl": "https://jobs.lever.co/palantir/6ed76ce8-4156-4b60-b120-403538bd66cd"}
   {"id": "a6f959cb-1076-40d5-bfd1-7293cc77826b", "title": "Paid Growth Lead, International", "location": "London, UK", "secondaryLocations": [], "publishedAt": "2026-12-19T06:47:34.720+00:00", "isRemote": false, "jobUrl": "https://jobs.ashbyhq.com/ramp/a6f959cb-1076-40d5-bfd1-7293cc77826b"}
   ```
   - **Decided — use of the publish time:** save it, report the median gap from published to first seen on the stats page (§7), and print it in emails when a job was already more than 24 hours old when first seen (§6.6).
3. **Requests:** one list request per company per run, at most 1 per second, 20 s timeout. 50 companies × 24 runs = **1,200 requests/day**, and a run spends at least 50 seconds fetching. No per-job requests are needed, because every list has a date.
4. **Decided — 0 jobs after a run with 1 or more:** treat it as a failed fetch. 404, 5xx and timeouts are handled the same way: record the failure and change nothing for that company.
   - Accepted cost: a company that really closes every job stays open until cleared by hand.
   - Known gap: a partial response (3 jobs of 40) is not caught.
5. **Decided — closed:** a posting missing from 3 successful runs in a row is closed.

---

## §3 Data model · Status: ☐

1. **Draft — tables.** Descriptions are not stored.
   ```sql
   CREATE TABLE companies (
     id             integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
     name           text NOT NULL,
     ats            text NOT NULL CHECK (ats IN ('greenhouse', 'lever', 'ashby')),
     token          text NOT NULL,
     region         text NOT NULL DEFAULT 'us' CHECK (region IN ('us', 'eu')),
     last_job_count integer,            -- from the last successful fetch; drives the 0-jobs guard
     baseline_at    timestamptz,        -- first successful fetch; NULL means the next one is the first run
     UNIQUE (ats, token)
   );

   CREATE TABLE runs (
     id               bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
     started_at       timestamptz NOT NULL,
     finished_at      timestamptz,
     status           text NOT NULL DEFAULT 'running' CHECK (status IN ('running', 'ok', 'partial', 'failed')),
     company_failures jsonb NOT NULL DEFAULT '{}'   -- company id -> reason
   );

   CREATE TABLE postings (
     id                bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
     company_id        integer NOT NULL REFERENCES companies,
     external_id       text NOT NULL,
     title             text NOT NULL,
     title_normalized  text NOT NULL,
     url               text NOT NULL,
     location_raw      text NOT NULL,
     location_key      text NOT NULL,       -- cleaned raw string, used only by the repost rule
     location_buckets  text[] NOT NULL CHECK (cardinality(location_buckets) > 0),
     family            text NOT NULL,
     level             text NOT NULL,
     published_at      timestamptz,
     first_seen_at     timestamptz NOT NULL,
     first_seen_run_id bigint NOT NULL REFERENCES runs,
     last_seen_at      timestamptz NOT NULL,
     missed_runs       integer NOT NULL DEFAULT 0,
     closed_at         timestamptz,
     is_baseline       boolean NOT NULL DEFAULT false,  -- true = already old on the company's first run, never sent
     repost_of         bigint REFERENCES postings,
     UNIQUE (company_id, external_id)
   );
   CREATE INDEX postings_first_seen ON postings (first_seen_at);
   CREATE INDEX postings_repost_key ON postings (company_id, title_normalized, location_key);

   CREATE TABLE subscribers (
     id              integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
     email           text UNIQUE,           -- cleared on unsubscribe
     email_hash      text NOT NULL UNIQUE,  -- HMAC-SHA256 with a key from Actions secrets
     confirmed_at    timestamptz,
     unsubscribed_at timestamptz,
     CHECK ((unsubscribed_at IS NULL) = (email IS NOT NULL))
   );

   CREATE TABLE filters (
     subscriber_id integer PRIMARY KEY REFERENCES subscribers,
     families      text[] NOT NULL,
     levels        text[] NOT NULL,
     buckets       text[] NOT NULL
   );

   CREATE TABLE sends (
     id              bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
     subscriber_id   integer NOT NULL REFERENCES subscribers,
     digest_date     date NOT NULL,         -- Eastern time
     slot            text NOT NULL CHECK (slot IN ('09:30', '16:30')),
     idempotency_key text NOT NULL UNIQUE,
     window_end      timestamptz NOT NULL,  -- the next digest starts here
     posting_ids     bigint[] NOT NULL,
     subject         text NOT NULL,
     html_body       text NOT NULL,
     text_body       text NOT NULL,
     status          text NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'sent', 'dropped', 'empty')),
     created_at      timestamptz NOT NULL,
     sent_at         timestamptz,
     CHECK ((status = 'sent') = (sent_at IS NOT NULL)),
     UNIQUE (subscriber_id, digest_date, slot)
   );

   CREATE TABLE clicks (                    -- stays empty until there is a web app
     id            bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
     subscriber_id integer NOT NULL REFERENCES subscribers,
     posting_id    bigint NOT NULL REFERENCES postings,
     clicked_at    timestamptz NOT NULL
   );
   ```
2. **Draft — the upsert.** `UNIQUE (company_id, external_id)` is what makes ingest safe to repeat. `first_seen_at`, `first_seen_run_id`, `is_baseline` and `repost_of` are not in the update list, so they never change.
   ```sql
   INSERT INTO postings (company_id, external_id, title, title_normalized, url, location_raw, location_key,
                         location_buckets, family, level, published_at, first_seen_at, first_seen_run_id,
                         last_seen_at, is_baseline, repost_of)
   VALUES (%(company_id)s, %(external_id)s, %(title)s, %(title_normalized)s, %(url)s, %(location_raw)s, %(location_key)s,
           %(location_buckets)s, %(family)s, %(level)s, %(published_at)s, %(run_started_at)s, %(run_id)s,
           %(run_started_at)s, %(is_baseline)s, %(repost_of)s)
   ON CONFLICT (company_id, external_id) DO UPDATE SET
     title = EXCLUDED.title, title_normalized = EXCLUDED.title_normalized, url = EXCLUDED.url,
     location_raw = EXCLUDED.location_raw, location_key = EXCLUDED.location_key,
     location_buckets = EXCLUDED.location_buckets, family = EXCLUDED.family, level = EXCLUDED.level,
     published_at = EXCLUDED.published_at, last_seen_at = EXCLUDED.last_seen_at,
     missed_runs = 0, closed_at = NULL;
   ```
3. **Decided — `first_seen_at`:** the start time of the run that first saw this posting ID. Nothing changes it: not an edit, not closing and coming back, not a repost.
   - **Decided — first run for a company:** only jobs published in the last 48 hours can be sent. Older ones are saved with `is_baseline = true` and never sent. The same rule applies when a company is added later.
   - It measures when Reqwatch saw the job, not when the company published it. §7 reports both gaps.
4. **Decided — unsubscribe → ADR-0005:** clear the address, keep a **keyed** hash and `unsubscribed_at` so the person can't be re-added. Filters and send history stay. Losing or changing the key breaks the match, so it must be backed up.

---

## §4 Normalize, dedupe, classify · Status: ☐

1. **Draft — `Posting` fields:**

   | Field | Type | | Field | Type |
   |---|---|---|---|---|
   | `ats` | str | | `location_key` | str |
   | `company_token` | str | | `location_buckets` | tuple[str, ...] |
   | `external_id` | str | | `family` | str |
   | `title` | str | | `level` | str |
   | `title_normalized` | str | | `published_at` | datetime (UTC) or None |
   | `url` | str (absolute) | | `location_raw` | str |

   Several raw locations are joined with ` | `. Remote is the `REMOTE_US` bucket, not a separate field.
2. **Decided — reposts → ADR-0001:** a new ID is `REPOSTED` when an earlier posting has the same company, normalized title and cleaned raw location, and was either closed in the last 30 days or is missing from the current run. It gets its own row and `first_seen_at`, and it is sent with the label.
   - A failed fetch never counts as missing.
   - Two postings that are open together are never reposts of each other. Stripe had 11 such pairs on 2026-12-23, only 1 of them sharing an `internal_job_id`.
   - Accepted costs: `Boston, MA` and `Boston, Massachusetts` don't match, and two different jobs with one title in one city can be paired.
   - **Decided — error rate:** check every repost the t0/t1 fixtures produce by hand, record the rate in ADR-0001, then set the limit.
3. **Decided — families:** Data & Analytics, Strategy & Operations, Finance, Product. Everything else is OTHER. **Levels:** Intern, New grad, Mid, Senior. "Associate" means New grad. A title with no level word is Mid.
   - **Draft:** Claude wrote the keyword rules in `docs/classify.md`.
   - **Draft — 5 titles likely to go wrong,** all real:

     | Title | Why |
     |---|---|
     | Internal Audit - Operational Audit Lead, EMEA | "Internal" starts with "intern" |
     | Finance and Strategy Data Analyst | Three families in one title |
     | Account Executive, Product Sales (Data) | A sales job that mentions Product and Data |
     | Deployment Strategist | Sounds like strategy; at Palantir it works with customers on software |
     | Fraud Operations Associate | New grad by rule, but may ask for experience |
4. **Decided — location buckets:** BOSTON, NYC, SF_BAY, DC, CHICAGO, SEATTLE, OTHER_US, REMOTE_US, NON_US. A posting can hold several, and it matches when any of them is in the reader's filter.
   - **Decided — unmapped places** ("N/A", an unlisted city) go to UNKNOWN. Nobody can filter on it, and each new string is written to the run log so it can be mapped.
   - **Draft — Cloudflare** writes "Hybrid" as the location and lists the cities in a custom field, "Job Posting Location". That field is used when a Greenhouse job has it, as `Austin, TX (Hybrid)`.
   - `Boston, MA` → BOSTON · `Remote - US` → REMOTE_US · `NYC / SF` → NYC, SF_BAY · `Hybrid (Cambridge)` → BOSTON (draft; Cambridge, UK needs its own rule).
5. **Decided — eval:** family and level are scored separately, and CI fails if either is below 90%.
   - **Draft:** Claude labeled the 100 titles in `tests/eval/titles.json` before writing the rules, but had already seen the titles. The score (99% family, 100% level) is therefore too kind. On 100 fresh titles, Claude disagreed with about 10 families and 1 level. Labels checked by Adam would make this a real test.

---

## §5 Matching and delivery · Status: ☐

1. **Decided — filters:** family, level, location bucket.
2. **Decided — cadence → ADR-0003:** 09:30 and 16:30 Eastern. One reader × 2 = 2 emails/day, against a limit of 90. With 40 readers it would be 80 a day plus confirmations, which goes over on a launch day.
3. **Decided — new for a reader:** first seen since their previous digest. The first digest looks back 48 hours. If nothing matches, nothing is sent.
   - **Draft:** a digest time with no matches is saved as an `empty` row. Otherwise a job found at 11:00 would go out at once under the 09:30 heading.
   - **Draft:** a job that closed before the digest is left out.
4. **Decided — limit:** 25 postings, grouped by company, newest first within each.
   - **Draft:** when more than 25 match, keep the 25 newest and then group them. The rest are not carried over.

---

## §6 Email · Status: ☐

1. **Decided — domain → ADR-0002:** none. Send from `onboarding@resend.dev`, which reaches only Adam.
2. **Decided — consent → ADR-0006:** `config/subscribers.yaml` holds the filters and `confirmed_at`, filled in by hand after the person says yes. Anyone without `confirmed_at` gets nothing. **Draft:** the address is written as `$ADMIN_EMAIL` and read from the environment, so it isn't published. A second entry is refused.
   - For a later web app: confirm links last 48 hours, preference links 90 days, unsubscribe links never expire.
3. **Decided — crash safety:** save a `pending` row with the finished email, call Resend with a key made from subscriber + date + slot, then mark it `sent`. The next hourly run retries a `pending` row with the same key and content, so Resend drops the duplicate.
   - **Decided:** a row still `pending` after 24 hours becomes `dropped` and is never sent, because Resend has forgotten the key. That digest's postings are lost.
   - **Draft:** if Resend says the key was already used for a different email, the row is dropped at once, because retrying can't work.
4. **Decided — unsubscribe → ADR-0006:** a `mailto:` address in the `List-Unsubscribe` header and the footer, handled by hand. A later web app uses a POST header plus a link to a one-button form.
5. **Decided — school mail:** before inviting anyone, send a digest to Adam's own school address and check where it lands. Needs a verified domain. It covers one school on one day.
6. **Draft — wording** (example jobs are made up; restyled 2026-12-24 to match the site's arrivals board):
   ```
   Subject: 2 new jobs: Example Co and Sample Inc

   2 new jobs landed
   Reqwatch, Monday, December 28, 09:30 ET


   Example Co
   Data Analyst, New Grad
   Boston, MA
   Spotted 47 min ago, at 08:53 ET
   Data & analytics, new grad. Via Greenhouse.
   https://example.com/jobs/1


   Sample Inc
   Analytics Associate (repost)
   Remote - US
   Spotted 3 h ago, at 06:40 ET
   Data & analytics, new grad. Published Dec 21. Via Ashby.
   https://example.com/jobs/2


   You get this because you signed up for Reqwatch.
   Unsubscribe: mailto:<Adam's email>?subject=UNSUBSCRIBE
   ```

---

## §7 Measurement · Status: ☐

1. **Decided — clicks:** not counted. Links go straight to the job. The `clicks` table stays empty.
2. **Why not opens:** Apple Mail Privacy Protection loads images whether or not anyone reads the email.
3. **Decided — two medians, no target:**
   - Alert latency: sent − first seen, over the last 7 days.
   - Discovery delay: first seen − published, without first-run postings. Lever only gives a creation date, so its part is less exact.
4. **Decided — public page:** a static page on GitHub Pages, rebuilt every run: companies tracked, postings seen, confirmed subscribers, digests sent, both medians, last run. Totals only, never split by subscriber, filter or family.
   - **Changed 2026-12-24:** it is now a landing page styled as an airport arrivals board. It also shows the newest job from each of 8 companies. These are public postings picked across all companies, never by a subscriber's filter.

---

## §8 Hosting, scheduling and cost · Status: ☐

1. **Decided → ADR-0004:** GitHub Actions runs everything, Neon holds the data, GitHub Pages shows the stats.
   - **Draft:** one hourly workflow at `:33`, so digests leave minutes after 09:30 and 16:30. After each ingest it checks, in Eastern time, whether the 09:30 or 16:30 digest is due and not yet created. A late run still sends it, and daylight saving needs no change.
2. **Sleeping service:** does not apply without a web app.
3. **Decided — missed runs:** each run compares now with the previous run. If the gap is over 3 hours it finishes, then fails so Actions shows red. If the schedule stops completely nothing goes red; only the last-run time on the stats page shows it.
4. **Cost:** $0/week.

---

## §9 Testing · Status: ☐

1. **Unit:** normalize, dedupe, classify, match, digest build, location buckets, rate limit, first-run rule.
2. **Integration (Postgres):**
   - **I1** ingest the same snapshot twice: no new postings, no emails.
   - **I2** ingest t0 once, then t1 three times: exactly the expected new, closed and reposted postings. The expected lists are written by hand before the test is run. t0 is 2026-12-23 19:00 and t1 is 2026-12-24 21:31: 1 new, 5 closed, 0 reposted, all at Stripe. Because that day had no repost, a second test makes three edits to t0, one of them a repost.
   - **I3** crash after Resend accepts: the retry uses the same key and content, and one email is delivered. A row older than 24 hours is dropped.
   - **I4** no `confirmed_at`, or unsubscribed: nothing is sent.
   - **Cap** sending stops at `EMAIL_DAILY_CAP` and logs what was skipped.
3. **Contract:** one test per job board against a saved response.
4. **CI:** ruff, pytest and the eval, with no network. Checks against the live job boards are run by hand.

---

## §10 Failure modes · Status: ☐

**Draft.**

| Failure | How you detect it | What the reader sees | Recovery |
|---|---|---|---|
| Board returns 0 jobs, 404, 5xx or times out | `company_failures` on the run | That company is missing from the digest | Next successful run |
| Partial response (3 jobs of 40) | Not detected | Nothing. Missing jobs close after 3 runs, then reopen with their old `first_seen_at`, so they aren't sent again | Automatic when the board recovers |
| Runs stop | Next run fails on the 3-hour gap; otherwise only the last-run time | Late or missing digest | Start a run by hand |
| Crash around the Resend call | `pending` row | One email, up to an hour late | Next run retries |
| Resend down for 24 hours | `dropped` row | That digest never arrives | None; those postings are lost |
| Repost rule wrong | Hand check of fixtures | A new job labelled REPOSTED | Tighten the rule in ADR-0001 |
| Classifier wrong | Eval in CI | Jobs at the wrong level or family | Adam edits `docs/classify.md` |
| Unmapped location | Run log | The job reaches nobody | Add the mapping |
| Hash key lost | Unsubscribed test fails | An unsubscribed person could be re-added | Restore the key from backup |

---

## §11 Cut list · Status: ☐

**Decided — order:**
1. Stretch goals
2. Stats page
3. Repost rule
4. Twice daily becomes once daily
5. Closed detection
6. Fewer companies

**Never cut:** the hourly ingest, `first_seen_at`, and one digest in Adam's inbox.

**Decided — if the ingest isn't live by Thursday night, Dec 24:** the ship date moves. The 72 hours don't shrink.

---

## Open questions from the skipped review

The build follows the current rule in each case.

1. **Too few matches (§1).** On 2026-12-23 a rough keyword check of 20,465 open jobs found 9 new grad Data & Analytics jobs, none published in the last 7 days. **Answered 2026-12-23:** Adam's filter now includes MID.
2. **Dead boards (§2).** Nothing reports a board that fails for days. Current rule: its jobs stay open.
3. **Late matches (§3).** A job that only matches after a rule is fixed is never sent. Current rule: "new" depends only on `first_seen_at`.

---

## ADRs

Drafts in `docs/adr/`, waiting for Adam's approval: 0001 reposts · 0002 sending domain · 0003 cadence · 0004 hosting · 0005 unsubscribe data · 0006 consent and unsubscribe by hand.
