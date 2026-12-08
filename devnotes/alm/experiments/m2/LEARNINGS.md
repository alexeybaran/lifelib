# Milestone II: learnings

Only findings from results the orchestrator has reviewed. Each: what was found, the evidence, the
choice it bears on. Findings from before the milestone are in `p0/PRIOR-EVIDENCE.md` once
worker A delivers it.

| # | Date | Finding | Evidence | Bears on |
|---|---|---|---|---|
| L1 | 2026-12-04 | With the present funding solver a first guess within 0.01 % still needs 5 trials (7 from today's start) | replay on stored residual curves of two paths, optimiser only; this session | Bermuda example only; out of scope now |
| L2 | 2026-12-08 | modelx keeps every Cell value and has no eviction; a state Cell per month grows with months (estimated about 150 MB per run at W1 size, not measured) | `reviews/CRITIQUE-M2-plan-v5.md` M1 | axis A; platform change PC1 |
| L3 | 2026-12-08 | HiGHS 1.16 solves quadratic problems but not quadratic problems with integer variables | `reviews/CRITIQUE-M2-plan-v5.md` M7 (reviewer ran it) | axes D, S |
| L4 | 2026-12-08 | Live modelx costs about 2.9 µs per Cell evaluation, about 6x exported | `reviews/CRITIQUE-M2-plan.md` m2 (reviewer measured on modelx 0.33.0) | role of each runtime |
