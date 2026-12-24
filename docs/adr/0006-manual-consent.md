# ADR-0006: Handle consent and unsubscribing by hand while Adam is the only reader

- **Status:** Proposed
- **Date:** 2026-12-23
- **Author:** Adam El Harouchi (drafted by Claude from Adam's answers, not yet approved)
- **DESIGN.md section:** §6.2, §6.4

## Context
CLAUDE.md required a clicked confirmation link and one-click unsubscribe. Both need a web page, and there is no web app (ADR-0004). Adam is the only person who can receive email (ADR-0002).

## Options considered
### Option A: By hand
- How it works: `confirmed_at` is typed into `config/subscribers.yaml`; unsubscribing uses a `mailto:` address.
- Pros: works without a web app; the skip rule can still be tested.
- Cons: consent rests on Adam's word; unsubscribing isn't immediate.
- Cost: $0

### Option B: Say it doesn't apply
- How it works: no consent or unsubscribe steps while there is one reader.
- Pros: no work.
- Cons: nothing is built or tested.
- Cost: $0

### Option C: Build a small web app
- How it works: real links.
- Pros: meets the original rules.
- Cons: reverses ADR-0004.
- Cost: $0

## Decision
We chose **Option A**, only while Adam is the sole reader. Clicked confirmation and one-click unsubscribe are required before a second person is added.

## Consequences
- What gets easier: the pipeline can ship without a web app.
- What gets harder: adding a second reader means building the web pages first.
- What we're explicitly accepting as a risk: the repo is public, so Adam's own address is visible in `config/subscribers.yaml`.

## How we'd know this was wrong
A second address is about to be added to `config/subscribers.yaml`. That must not happen under this ADR.
