# Classification rules

> **Draft by Claude**, 2026-12-23, from Adam's decisions in DESIGN.md §4.3. Not approved yet.
> `reqwatch/classify.py` implements this file. Change both together.

Only the title is used. Matching ignores case and works on whole words ("Internal" is not "intern").

## Level: the first rule that matches wins

| # | Level | Words |
|---|---|---|
| 1 | INTERN | intern, internship, co-op |
| 2 | NEW_GRAD | new grad, new graduate, graduate, university grad, campus, early career, entry level, junior, jr, rotational |
| 3 | SENIOR | senior, sr, staff, principal, lead, leader, head, director, VP, vice president, chief, III, IV, group product manager, engineering manager, or a title that starts with "Manager" |
| 4 | NEW_GRAD | associate (**decided**) |
| 5 | MID | everything else (**decided**) |

- "Associate Director" and "Senior Associate" are SENIOR, because rule 3 comes first.
- "Associate Manager" and "Associate General Counsel" skip rule 4.
- "Staff Accountant" is not SENIOR.
- "Finance Manager" and "Product Manager" are MID. "Manager, Finance" is SENIOR, because it usually means managing people.

## Family: checked on the job name first, then on the whole title

The job name is the part before the first comma, bracket, colon or spaced dash, without a leading year. "Data Engineer, Product" is judged on "Data Engineer". If the job name matches nothing, the whole title is used.

| # | Family | Words |
|---|---|---|
| 1 | DATA_ANALYTICS | data analyst / scientist / engineer / strategist / science / analytics / governance, analytics engineer, applied scientist, business intelligence, BI, decision science, product analyst |
| 2 | PRODUCT | product manager / management / owner / lead / director, head of product |
| 3 | OTHER | engineer, developer, technician, architect, designer, counsel, recruiter, account executive / manager / director, sales, customer success, marketing, solutions, deployment strategist, and people / IT / legal / security / network / reliability operations |
| 4 | FINANCE | finance, financial, FP&A, accounting, accountant, treasury, tax, audit, controller, credit analyst, collections, investment, macro analyst |
| 5 | STRATEGY_OPS | strategy, strategist, strategic, operations, ops, bizops, chief of staff, risk / fraud / KYC analyst |
| 6 | DATA_ANALYTICS | analytics, business analyst |
| 7 | OTHER | everything else |

- "Sales Strategy" and "Sales Operations" are STRATEGY_OPS, not OTHER.
- "Financial Services" is an industry, so it does not count as FINANCE.
