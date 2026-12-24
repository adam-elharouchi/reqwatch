# ADR-0002: Send from onboarding@resend.dev without buying a domain

- **Status:** Proposed
- **Date:** 2026-12-23
- **Author:** Adam El Harouchi (drafted by Claude from Adam's answers, not yet approved)
- **DESIGN.md section:** §6.1

## Context
Resend only delivers to other people from a verified domain. Without one, `onboarding@resend.dev` reaches the account owner only. The project's user goal is 25 confirmed subscribers and 10 people clicking.

## Options considered
### Option A: Buy a domain
- How it works: verify it in Resend through DNS records.
- Pros: every subscriber can be reached.
- Cons: costs money; DNS checks can take hours.
- Cost: about $10–15 a year (estimate, not a quote)

### Option B: Free subdomain
- How it works: verify a subdomain from a free host.
- Pros: no cost.
- Cons: shared hosts can have a poor sending reputation, which matters for school inboxes.
- Cost: $0

### Option C: Another email provider
- How it works: use a free plan that allows any recipient.
- Pros: no domain needed.
- Cons: its real limits were not checked.
- Cost: $0

### Option D: Stay on resend.dev
- How it works: send only to Adam.
- Pros: works at once, no setup.
- Cons: nobody else can receive an email.
- Cost: $0

## Decision
We chose **Option D**. It gets a working digest into a real inbox immediately. Adam chose it knowing that the user goals can't be met.

## Consequences
- What gets easier: no DNS work and no risk to a sending reputation.
- What gets harder: OB, NS and YC can't join, and school mail filtering can't be tested.
- What we're explicitly accepting as a risk: the 25-subscriber and 10-clicker boxes are reported as not met.

## How we'd know this was wrong
Someone other than Adam asks to receive the digest. Then a domain is needed, along with ADR-0006's stricter consent rules.
