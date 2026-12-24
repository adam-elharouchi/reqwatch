# Reqwatch — Session plan

> Claude Code: read this file at the start of every session, with CLAUDE.md, DESIGN.md, docs/classify.md, docs/tasks.md and every ADR.
> **Precedence when they disagree:** latest ADR > DESIGN.md > docs/tasks.md > this file.
> Stop at every "stop" for Adam to run and check the result.

## Budget: ~20 h, Mon Dec 7 → Sun Dec 13, 2026

| Session | When | Focus | Hours |
|---|---|---|---|
| 0 | Mon night | **Adam only:** waitlist, domain, DESIGN.md, ADRs, companies, labels | 3 |
| 1 | Tue | Review → tasks.md; adapters, normalize, classify, eval, CI | 4 |
| 2 | Wed | Schema, ingest, sign-up, double opt-in, digest, deploy | 4 |
| 3 | Thu | Schedule, clicks, /stats, unsubscribe polish → **invite users Thu evening** | 4 |
| 4 | Fri–Sat | Fix from real usage, screenshot loop, README | 3 |
| 5 | Sun | Ship checklist, numbers, post | 2 |

**Wednesday-night gate:** if a real digest hasn't reached Adam's inbox from the live URL, apply DESIGN.md §11. Thursday's invite date doesn't move. Users get whatever version works.

**Week 2 debt (separate from this budget, ~2 h, before Session 1):** fix the MELI false pair, the punctuation normalization and the stale-LIVE status bar on Redline Live.

---

## Session 0 · Mon night · Adam only · 3 h
1. **Waitlist (20 min), before anything else.** A one-field form (a Google Form is fine) with the line "I'll email you once when Reqwatch launches, nothing else". Post it in 2 class channels tonight. **This is the demand test:** under 10 sign-ups by Wednesday night means you rethink the audience in §1, not the code.
2. **Domain (20 min):** start ADR-0002 now. If you buy a domain, add it in Resend tonight; DNS verification can take time.
3. **DESIGN.md (2 h)** from `DESIGN-template.md`. Write ADR-0001–0004 drafts.
4. **companies.yaml:** ~50 companies with ATS + token, each opened in a browser to confirm it returns JSON.
5. **titles.json:** 100 real titles from those boards, each labeled family + level. Include the 5 titles you expect to fail.
6. Save one real JSON response per ATS now as fixture t0. Save again Tuesday night as t1.

---

## Session 1 · Tue · Review + ingestion core · 4 h

**Checkpoint:** every section APPROVED; `docs/tasks.md` approved; all 3 adapters pass contract tests on fixtures; `python -m reqwatch.eval` ≥ 85% in CI (90% by Thursday); `python -m reqwatch.ingest --once --dry-run` prints per-company counts against the live APIs.

**Prompt #1:**
```
Read docs/sessions.md first, then CLAUDE.md, DESIGN.md, docs/classify.md and every ADR in docs/adr/.

You are in Plan Mode. You are the reviewer, not the architect. Do not propose an architecture, a schema or a file tree of your own.

Step 1 — Review DESIGN.md section by section, §1 to §11, following the "Plan Mode review protocol" in CLAUDE.md exactly:
- One question at a time, at most 3 per round, then wait for my answers.
- Challenge at least one decision in every section, even ones that look fine.
- Prioritize: (a) the "200 OK with 0 jobs" case in §2, (b) first_seen_at semantics in §3, (c) the repost rule in §4, (d) the email budget math in §5, (e) the double-send crash window in §6, (f) whether §1 actually gets 25 real users by Thursday.
- If I say "I don't know", give 2–3 options with trade-offs and no recommendation. I'll write the ADR.
- Mark each section "§N <name>: APPROVED" only when it survives.

Step 2 — When every section is approved, generate docs/tasks.md: ordered tasks grouped into Sessions 1–5, each with the DESIGN.md section it implements, an acceptance check and a time estimate. Respect the hour budget in docs/sessions.md, flag any session that's over, and wait for my approval.

Step 3 — Only after I approve tasks.md, exit Plan Mode and implement, stopping after each item for me to run it:
1. Scaffold: pyproject.toml with the pinned versions in CLAUDE.md, ruff + pytest config, docker-compose.yml (postgres:17), .env.example.
2. sources/base.py (the interface from my §4.1) and one shared HTTP client (User-Agent, 1 req/s, 20 s timeout). Unit test for the rate limit.
3. greenhouse.py, lever.py, ashby.py against tests/fixtures/boards/. One contract test per adapter. If a real fixture has a field my design didn't anticipate, stop and ask.
4. normalize.py and classify.py implementing my §4 and docs/classify.md exactly. eval.py prints a per-title miss table and exits non-zero below EVAL_THRESHOLD (85 today).
5. `python -m reqwatch.companies verify` and `ingest --once --dry-run` against the live APIs.
6. .github/workflows/ci.yml: ruff, pytest (unit), eval. No network in CI.

Finish by showing the eval miss table grouped by cause. Commit: "session-1: adapters, normalize, classify, eval, ci".
```

---

## Session 2 · Wed · Persistence + email + deploy · 4 h

**Checkpoint:** I1 (double ingest = zero new rows), I2 (t0 → t1 produces the expected new, closed and reposted sets), I3 (no double send after a crash), I4 (unconfirmed and unsubscribed get nothing) all green. **Adam subscribes on the live URL, confirms, and receives a real digest from the verified domain.**

**Prompt:**
```
Read docs/sessions.md, CLAUDE.md, DESIGN.md §3 §5 §6 §8, ADR-0001 to ADR-0004 and docs/tasks.md.

Explain-back first: 3 questions on the Session 1 adapters, normalizer and classifier, including one "what happens when a board returns 200 with 0 jobs". Don't continue until all 3 are answered.

Then, stopping after each item:
1. Migrations from my §3 CREATE TABLE statements, unchanged. If you think the schema is wrong, explain and wait.
2. ingest.py per §2–§4: one run row with started/finished/status; upsert by my unique key; first_seen_at set once; closed detection per §2.5; the zero-jobs guard per §2.4. Integration tests I1 and I2 using the t0/t1 fixtures.
3. dedupe.py per ADR-0001 with unit tests for each rule branch.
4. Web: sign-up form → pending subscriber → confirm email; /confirm, /prefs, /unsubscribe with itsdangerous tokens per §6.2 (expiry, reuse). Templates follow the CLAUDE.md design system; static spec first, then run the screenshot loop.
5. match.py + digest/build.py (pure) per §5; render HTML and plain-text parts; never build an empty digest.
6. digest/send.py: Resend REST via httpx; idempotency per §6.3; List-Unsubscribe header; EMAIL_DAILY_CAP enforced before every send. Tests I3, I4 and the cap test.
7. Deploy per ADR-0004. Give me the exact steps that need my accounts (Neon, Render, Resend DNS) and do everything else. Then I subscribe on the live URL.

Commit: "session-2: ingest, double opt-in, first real digest".
```

---

## Session 3 · Thu · Run it for real · 4 h

**Checkpoint:** the scheduled ingest has run hourly on `main` since Thursday morning with a visible last-run status; clicks are recorded; `/stats` is live; classifier ≥ 90% in CI. **Invites go out Thursday at 6 p.m. ET, ready or not.**

**Prompt:**
```
Read docs/sessions.md, CLAUDE.md, DESIGN.md §7 §8 §10 §11, ADR-0003, ADR-0004 and docs/tasks.md.

Explain-back first: 3 questions on Session 2 code, including "the process is killed right after Resend returns 200 — walk me through the next run". Don't continue until all 3 are answered.

Then, stopping after each item:
1. .github/workflows/ingest.yml per ADR-0004: hourly at a minute that isn't :00, concurrency group so two runs never overlap, timeout, and a heartbeat row. Trigger it manually once and show me the run row.
2. Click redirect per §7.1: signed token → log click → 302 to the stored posting URL only (never a URL from the query string). Test that it can't be used as an open redirect.
3. /stats per §7.4 and CLAUDE.md: aggregates only. Show median alert latency with the real number.
4. Missed-run detection per §8.3, visible on /stats and in a GitHub Actions failure.
5. Raise EVAL_THRESHOLD to 90. If we can't reach it, show the misses by cause and wait for my rules change; don't edit docs/classify.md yourself.
6. Screenshot loop on landing, prefs, stats and the rendered digest at 390 and 1440 (digest at 390/640). Fix the top 3.
7. Draft the invite message from my §1.4 copy, unchanged, and list where I'm sending it.

Commit: "session-3: scheduled ingest, clicks, stats".
```

---

## Session 4 · Fri–Sat · Real-user fixes · 3 h

**Checkpoint:** every bug a user hit has a regression test and is fixed; README drafted; ≥ 3 pieces of user feedback logged.

**Prompt:**
```
Read docs/sessions.md, CLAUDE.md and docs/tasks.md.

Explain-back first: 3 questions on Session 3 code.

Then:
1. I'll paste user feedback and any bad postings/classifications. For each: is it a bug, a rule gap (docs/classify.md — I fix it), or a design gap (DESIGN.md/ADR — I fix it)? Classify first; don't fix anything until I confirm.
2. Fix the confirmed bugs, each with a failing test first.
3. README: one-line pitch; docs/demo.gif path; Mermaid diagram (job boards → ingest (GitHub Actions) → Postgres → match/digest → Resend → inbox → click redirect → /stats); 5 bullets on how it works; links to DESIGN.md and every ADR; commands; data sources and privacy note; known limitations.

Commit: "session-4: user fixes, readme".
```

---

## Session 5 · Sun · Ship · 2 h
```
Read CLAUDE.md "Definition of done". Walk every box and report ✅ or ❌ with evidence: test name, URL, SQL query result for the user numbers. Don't round the user numbers up.

Only if every box is ✅: build stretch #1 from CLAUDE.md.

Commit: "session-5: ship".
```
Adam afterwards: record docs/demo.gif (sign up → digest → click → /stats, ~20 s), post on LinkedIn with real numbers, send the retro.
