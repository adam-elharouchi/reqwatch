# ADR-0001: Mark a new ID as a repost when company, title and location match a recently gone posting

- **Status:** Proposed
- **Date:** 2026-12-23
- **Author:** Adam El Harouchi (drafted by Claude from Adam's answers, not yet approved)
- **DESIGN.md section:** §4.2

## Context
Companies close a job and publish it again under a new ID. Without a rule, readers see it as new, and "the same job again" is the worst email Adam named. A posting only closes after 3 missed runs, so a rule that waits for closing would miss jobs republished within the same hour. Buckets can't be the location key either, because every unlisted US city, such as Denver and Austin, shares OTHER_US.

## Options considered
### Option A: Match closed postings only
- How it works: the earlier posting must already be closed, within 30 days.
- Pros: simple; the old job is certainly gone.
- Cons: misses jobs republished within about 3 hours.
- Cost: $0

### Option B: Match closed or missing postings
- How it works: the earlier posting is closed within 30 days, or missing from the current successful run.
- Pros: catches same-hour republishing.
- Cons: a posting missing by mistake can cause a wrong label.
- Cost: $0

### Option C: Match now, label later
- How it works: send as new, add the label once the old posting closes.
- Pros: the stored data ends up right.
- Cons: an email sent in between has no label; needs a second pass.
- Cost: $0

## Decision
We chose **Option B**, comparing company, normalized title and cleaned raw location. Same-hour republishing is the most direct kind of repost, and the hourly schedule would otherwise miss it. The repost gets its own row and `first_seen_at`, and is sent with the label REPOSTED.

## Consequences
- What gets easier: `first_seen_at` keeps one meaning, because no row ever inherits another's date.
- What gets harder: two spellings of one city (`Boston, MA`, `Boston, Massachusetts`) don't match, so some reposts look new.
- What we're explicitly accepting as a risk: two different jobs with one title in one city can be paired. Labelled reposts still reach people who saw the original.

## How we'd know this was wrong
Check every repost the t0/t1 fixtures produce by hand and record it here. **Observed error rate:** 0 wrong out of 5, checked by Claude on 2026-12-24. Between two live runs 22 hours apart, 48 new jobs appeared at 70 companies and 5 were marked as reposts (Databricks 2, SpaceX 2, Toast 1). In two of them the "new" posting has the older publish date, so the company switched back to an earlier listing. None of the other 43 shared a title and company with a job that disappeared, so none was missed. **Limit:** Adam sets it.
