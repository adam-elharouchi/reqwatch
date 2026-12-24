# ADR-0004: Run everything in GitHub Actions with Neon, and no web app

- **Status:** Proposed
- **Date:** 2026-12-23
- **Author:** Adam El Harouchi (drafted by Claude from Adam's answers, not yet approved)
- **DESIGN.md section:** §8.1

## Context
The pipeline needs a schedule, a database that survives between runs, and somewhere to show results. Actions runners keep nothing between runs, so `first_seen_at` needs outside storage. The budget is $5 a week.

## Options considered
### Option A: Actions + Neon + Render
- How it works: Render serves a Flask app.
- Pros: sign-up, clicks and a live stats page.
- Cons: a sleeping service takes about a minute to wake; three services to set up.
- Cost: $0

### Option B: Actions + Neon, no web app
- How it works: all work runs in Actions; stats go to GitHub Pages.
- Pros: fewest moving parts.
- Cons: no sign-up, preferences, unsubscribe page or click counting.
- Cost: $0

### Option C: Actions + SQLite in the repo
- How it works: commit the database file on each run.
- Pros: no database service.
- Cons: breaks the Postgres stack; two runs can overwrite each other.
- Cost: $0

## Decision
We chose **Option B**. The pipeline is this project's main difficulty, and only Adam can receive email (ADR-0002), so public pages would have no users yet.

## Consequences
- What gets easier: no web service to keep awake or secure.
- What gets harder: clicks can't be counted, and consent and unsubscribing are done by hand (ADR-0006).
- What we're explicitly accepting as a risk: if Actions stops scheduling, nothing goes red; only the last-run time shows it.

## How we'd know this was wrong
The gap check fails more than once in a week, or a second reader needs to sign up.
