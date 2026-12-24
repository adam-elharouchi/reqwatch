# ADR-0003: Send digests twice a day, at 09:30 and 16:30 Eastern

- **Status:** Proposed
- **Date:** 2026-12-23
- **Author:** Adam El Harouchi (drafted by Claude from Adam's answers, not yet approved)
- **DESIGN.md section:** §5.2

## Context
Resend's free plan allows 100 emails a day and the sender stops at 90. Ingest runs hourly. Adam's promise is to hear about a new job within a day.

## Options considered
### Option A: Once a day
- How it works: one digest per reader.
- Pros: 40 emails a day at 40 readers.
- Cons: up to 24 hours' wait.
- Cost: $0

### Option B: Twice a day
- How it works: digests at 09:30 and 16:30 Eastern.
- Pros: shorter waits, during working hours.
- Cons: 80 emails a day at 40 readers, plus confirmations.
- Cost: $0

### Option C: Every run
- How it works: an email whenever something matches.
- Pros: shortest wait.
- Cons: up to 960 emails a day at 40 readers.
- Cost: $0

### Option D: Hourly, limited per reader
- How it works: send on the first match, once or twice a day.
- Pros: fresh and within the limit.
- Cons: the most code.
- Cost: $0

## Decision
We chose **Option B**. With one reader it is 2 emails a day, far below the limit, and the longest gap is 17 hours, which keeps the within-a-day promise.

## Consequences
- What gets easier: the daily limit can't be reached with one reader.
- What gets harder: alert latency is measured in hours, so there is no freshness target.
- What we're explicitly accepting as a risk: jobs found just after 16:30 wait until the next morning.

## How we'd know this was wrong
Readers × 2 plus expected confirmations goes above 90 in a day. That happens at about 40 readers if more than 10 people confirm on one day.
