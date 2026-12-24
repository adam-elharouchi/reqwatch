# ADR-0005: Keep a keyed hash after someone unsubscribes

- **Status:** Proposed
- **Date:** 2026-12-23
- **Author:** Adam El Harouchi (drafted by Claude from Adam's answers, not yet approved)
- **DESIGN.md section:** §3.4

## Context
An unsubscribed person must never be emailed again, even if their address is added again later. The privacy rule says to keep as little as possible. A plain hash can be reversed by testing guessed addresses.

## Options considered
### Option A: Keyed hash and date
- How it works: clear the address; keep an HMAC-SHA256 hash made with a secret key.
- Pros: blocks re-adding; the database alone doesn't reveal addresses.
- Cons: the key must never be lost or changed.
- Cost: $0

### Option B: Plain hash and date
- How it works: the same without a key.
- Pros: nothing to manage.
- Cons: anyone with the database can test guesses.
- Cost: $0

### Option C: Delete everything
- How it works: remove the row.
- Pros: best for privacy.
- Cons: the same address can be added again.
- Cost: $0

### Option D: Keep the row, change its status
- How it works: mark it unsubscribed.
- Pros: simplest.
- Cons: keeps the address of someone who left.
- Cost: $0

## Decision
We chose **Option A**. It is the only one that both blocks re-adding and protects the address if the database leaks. Filters and send history stay.

## Consequences
- What gets easier: a database rule refuses an address that already unsubscribed.
- What gets harder: the key needs a backup outside GitHub, since Actions secrets can't be read back.
- What we're explicitly accepting as a risk: someone holding both the key and the database could still test guesses. Git history also keeps any address ever committed in `config/subscribers.yaml`.

## How we'd know this was wrong
An unsubscribed address gets an email, or the key is lost.
