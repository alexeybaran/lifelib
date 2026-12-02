# X-OPT — portfolio actions and optimisation (REPORT)

Run alone on a 4-core Xeon @ 2.1 GHz (load 0.3–1.0), CPython 3.13.18, numpy 2.5.5, scipy 1.18.1,
highspy 1.16.0, osqp 1.1.3, owner's modelx / modelx-cython branches (`9cbd034` / `9599e52`).
Timings: fresh process per configuration, `taskset -c 0`, one warm-up, median of 5–7 repeats.
Raw JSONL in `results/raw/`, tables in `results/summary.md`; `rerun.sh` reproduces the
headline numbers in 3.5 minutes (`results/rerun_20261202_020555/`: decision totals within
−6% to +17% of the grid, portfolio runs within 5%, every plan digest identical).

## What was built

| Piece | Where | sloc |
|---|---|---:|
| `optlib`: `Mandate` (data), `LPBuilder` (named sparse rows from arrays), problem assembly, `solve` (HiGHS, tie-break, binding rows and duals, elastic relaxation, row checker, connected components, column generation), `select` (MILP, round-and-repair), `rules` (rule strategy, funding rule), `qp` (OSQP), `TradePlan` | `optlib/` | 1,430 |
| Unit economics of tradable units: legs (fixed, annual-reset FRN), packages (bond, par swap, asset swap, FX forward), pools, one-pass evaluation (value, cash part, value by currency, 5 key rates x currency, derivative part, cumulative ladder, carry, cost); synthetic two-currency NS market (X-MKT's key-rate weights, continuous), liabilities | `xo/` | 620 |
| Reduced Portfolio in live modelx (`Strategy` = mandate Cells; `Portfolio` = cohorts, decision Cell, funding rule, cash VM, identities) and an independent replay | `portfolio/` | 450 |
| Benchmarks, 13 tests, rerun | `bench/`, `tests/` | 640 |

Decision variables are units of tradable units: `buy[i]` for every offered candidate, `sell[h]`
per held unit (or per pro-rata group, below), `cash[c]`, `fx[c→c']`, key-rate deviations and
the VM buffer. Rows (every one named, e.g. `kr[EUR,10y]`, `limit.issuer[74]`, `ladder[USD,b3]`):
cash by currency, key-rate match per currency x key (hard band + penalty), cumulative ladder
coverage with buffer, cash floor net of a stressed VM buffer (net across netting sets; gross
per netting set is a switch), issuer / rating / sector / currency limits, FX exposure, turnover,
derivative notional. Objective: costs + key-rate penalty − carry weight × spread carry.

## H12 — annual decision within 2 s per run: **not met as built; met at 1,000 candidates**

Phase medians (ms), held book of N units, C = 2, B = 12 (full grid incl. C = 1, B = 24 in
`results/summary.md`):

| N | pool | pool terms+eval | held eval | assemble | solve | total | x 50 decisions |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 1,000 | 1,000 | 6.5 | 3.6 | 5.1 | 7.0 | 23.1 | 1.2 s |
| 5,000 | 100 | 1.8 | 17.1 | 9.9 | 13.5 | 43.8 | 2.2 s |
| 5,000 | 1,000 | 6.6 | 19.0 | 10.8 | 23.5 | 61.3 | 3.1 s |
| 5,000 | 10,000 | 45.1 | 15.5 | 24.6 | 84.1 | 171.4 | 8.6 s |
| 10,000 | 10,000 | 38.7 | 35.4 | 35.2 | 113.2 | 226.4 | 11.3 s |
| 5,000 | 1,000 | grouped sells + pricing | | | 7.3 | 44.5 | 2.2 s |
| 5,000 | 10,000 | grouped sells + pricing | | | 17.6 | 103.8 | 5.2 s |
| 10,000 | 10,000 | grouped sells + pricing | | | 18.0 | 134.4 | 6.7 s |

Full runs (live modelx, 600 months, 50 decisions, the book is sustained in value but its
count falls as purchases are 20–30 larger lines a year: 4,933 → 1,043 → ~150 held units):

| N | pool | method | decisions s | of which pool / held / assemble / solve | wall s | peak RSS |
|---:|---:|---|---:|---|---:|---:|
| 5,000 | 1,000 | LP | 1.37 | 0.31 / 0.43 / 0.24 / 0.35 | 2.85 | 204 MB |
| 5,000 | 10,000 | LP | 5.69 | 1.84 / 0.41 / 0.75 / 2.55 | 7.10 | 222 MB |
| 5,000 | 10,000 | LP, grouped sells + pricing | 3.93 | 1.77 / 0.42 / 0.78 / 0.84 | 5.38 | 224 MB |
| 10,000 | 10,000 | LP, grouped sells + pricing | 4.44 | 1.86 / 0.69 / 0.89 / 0.88 | 6.47 | 295 MB |
| 5,000 | 1,000 | rules | 0.82 | 0.28 / 0.43 / – / 0.10 | 1.76 | 187 MB |

Plainly: with 5,000 live units and 10,000 candidates at every one of ~50 decisions, the
decision costs 5–9 s per run in this NumPy prototype, not 2 s. Half is outside the solver:
building and evaluating the pool (45 ms, of which 30 ms is generating terms in Python) and
assembling 265k coefficients (25 ms). A realistic target with a compiled evaluation kernel
(~60 ns per flow from X-DERIV: ~10 ms for 161k pool flows), pool terms prepared per path
ahead of the run, and grouped sells is ~50 ms per decision, **i.e. ~2.5 s per run at 10,000
candidates; 2 s holds for pools up to ~1,000**. I propose the budget be 2 s for 1,000
candidates and 3 s for 10,000.

## C8 — how to decide

| Question | Evidence (N = 5,000) | Answer |
|---|---|---|
| Simplex vs IPM vs PDLP | dual simplex 24 / 82 ms (pool 1k / 10k); IPM 315 / 875 ms (same vertex after crossover); PDLP 102 s (`bench/highs_options.py`) | dual simplex |
| HiGHS presolve | on: 70 / 185 ms; off: 24 / 82 ms, same optimum | off by default |
| Whole LP vs components | one decision is **one component** (cash rows, mincash, limits and FX link every column; also without FX conversion). 2–8 segregated funds in one LP: components take 0.92–1.25x the whole LP's time | whole LP; components only to parallelise funds |
| Warm vs stateless | re-solve after moving key-rate targets 0.2%: warm 3.4 / 7.1 ms (0 iterations), cold 22 / 78 ms, same solution 10/10 | stateless per decision (columns change every year); warm only for repeated solves of one decision (sensitivities, trials) |
| Column generation (price the pool with the duals) | alone 34 / 66 ms (no gain: 5,000 sell columns dominate); with grouped sells 9 / 16 ms | use with grouped sells |
| Sparsity of the basic solution | 15–20 purchases with 244 rows and 22–32 binding rows; ~99% of sales at their bound (whole position) | a plain LP already selects ≤ 100 |

Subset selection (lots, minimum tickets, at most K new names; loss vs the LP in bp of assets):

| Pool | K | round-and-repair | MILP (HiGHS, 30 s) | MILP from the round-and-repair incumbent |
|---:|---:|---|---|---|
| 1,000 | 100 / 20 | 0.002 bp, 0.06 s | no feasible point | 0.000 bp, 30 s |
| 1,000 | 10 | 0.080 bp, 0.06 s | no feasible point | 0.080 bp, gap 15%, 30 s |
| 1,000 | 5 | 0.642 bp, 0.06 s | 0.424 bp, gap 36%, 30 s | 0.424 bp, 30 s |
| 10,000 | 100 / 20 | 0.001 bp, 0.17 s | no feasible point (also with a 300-candidate prefilter) | 0.001 bp, gap 1.3%, 30 s |
| 10,000 | 10 / 5 | 0.069 / 1.275 bp, 0.17 s | not run | not run |

Rules vs LP, same mandate and cost vector (pool 10,000): rules 4 ms vs LP 110 ms; rules leave
a key-rate gap of 12,384 (1e4 x per bp, summed over 10 keys; liabilities 145,000, i.e. 8.5%),
violate 6 named rows (EUR 2–20y overshoot, which a buy-only rule cannot remove, EUR 30y short,
FX exposure) and cost 3.76 against the LP's 3.50, which closes the gap with no violation.
OSQP (quadratic tracking): 1.6–30 s, 40–134 small purchases.

Determinism and stability (pool 1,000 / 10,000; Jaccard of purchases compared by terms, L1
change relative to the purchase size):

Every method returns bit-identical plans on repeat, in-process and across processes (digests
of the first run and of the rerun 40 minutes later agree for all seven).

| Method | repeat | pool re-ordered | values ±1e-7 | liability key rates +1% |
|---|---|---|---|---|
| LP, no tie-break | identical | 0.75 / 0.80 | 1.00 / 0.71 | 0.91 / 0.70; L1 0.22 / 0.17 |
| LP, perturbation tie-break (default) | identical | 1.00 / 1.00 | 1.00 / 1.00 | 0.80 / 0.70; L1 0.23 / 0.16 |
| LP, lexicographic | identical | 1.00 / 1.00 | 1.00 / **0.70** | 0.85 / 0.71 |
| round-and-repair K = 20 | identical | 1.00 / 1.00 | 1.00 / 1.00 | 0.84 / 0.74 |
| rules | identical | 0.62 / 0.44 | 0.71 / 1.00 | 1.00 / 1.00; L1 0.018 |
| QP | identical | 1.00 / 1.00 | 1.00 / 1.00 | L1 0.045 / 0.14 |

The perturbation (eps 1e-6 per unit, hashed from the unit's *terms*, bounded objective cost) is
the tie-break to use: order-free and immune to 1e-7 noise; the lexicographic second solve is
exact but flips on noise at 1e-7. A pool with duplicate instruments defeats any terms-based
tie-break; pools must hold distinct terms. A vertex solution moves 20–30% of its purchases
for a 1% change in targets — inherent to LP; explanations should cite the binding rows and duals
(reported with every plan) rather than the identity of individual bonds.

**Decision C8: outer management = LP (dual simplex, stateless, perturbation tie-break), with
round-and-repair when lots, tickets or a name limit apply; MILP not recommended (no feasible
point in 30 s without our incumbent); QP not recommended. Inner regulatory projections = rules
(cheap, deterministic, least sensitive to target changes), checked against the same named rows
so every breach is reported in business terms; the rule needs the same terms-based tie-break
(re-ordering the pool changed 38–56% of its purchases).**

## C7 — cohorts + candidate pool at 10,000

Holds. After 50 decisions on 10,000-candidate pools: 0 stray books, 0 evaluations, 0 candidate
sets alive; `pool(d)` and `state(d)` are uncached Cells with no entries; only `decision(d)`
(TradePlan + bought cohort) and 51 cohort books remain. A decision's traced peak is 34–51 MB.
What the pool evaluation needs from the kernels, at the decision date only (no receipts, no
later dates): one pass over the flows returning value, cash-instrument part in the settlement
currency, value by currency, 5 key rates per currency for total and derivative legs, cumulative
receipts by currency and bucket, carry, notional and cost; FRN legs at reset dates; cheap
`take(pool, rows)`; a terms hash; and pool terms prepared per path ahead of the run.

## TradePlan and interface (as built)

`optlib.solve(mandate, state: Holdings, candidates, liabilities: LiabTarget, market) ->
TradePlan`; options `method` (lp/round/milp), `solver`, `pricing`, `decompose`, `presolve`.

| Field | Unit, sign |
|---|---|
| `buy_rows`, `buy_units`, `buy_price`, `buy_cash`, `buy_ccy` | rows of `candidates(d)`; units > 0; price = value per unit (reporting); cash per unit, settlement currency |
| `sell_cohort`, `sell_row`, `sell_units`, `sell_dq` | stable ids `(cohort, row)`; units ≥ 0 reduce \|holding\|; `dq = −sign(q) × units` |
| `fx_from`, `fx_to`, `fx_amount`, `fx_rate`, `fx_cost_rate` | amount > 0 in the source currency |
| `cost[C]`, `cash_delta[C]` | local currency; cash received > 0; `cash_delta` includes trade cash, costs and FX |
| `status`, `method`, `objective`, `objective_parts`, `diagnostics`, `inputs_digest` | binding rows with duals, relaxation by named row, solver statistics, timings |

Derivative legs move no trade cash (collateralised at the step). Identities (cash by currency,
units, no short cash instruments, value conservation) hold to ≤ 1.3e-11 on a balance of ~1e4 in
every run and month; the independent replay (plain loops over contract terms, its own curve
formula) matches closing cash to ≤ 4.3e-14 relative and units exactly.

**Generic**: LPBuilder; assembly of the standard rows from unit economics; solve, checker,
relaxation, pricing, round-and-repair; TradePlan, replay; funding-rule mechanism.
**User policy**: mandate values and which groups apply, penalties and weights, sell
granularity, rule priorities, pool design, tie-break choice.

## Platform gaps, failures, not built

* No new modelx blocker. A decision must be the only caller of the uncached `pool(d)` /
  `state(d)` (X-SKEL defect 12); a scope that ends when `decision(d)` returns (P-SCOPE) would let
  reports reuse `state(d)`.
* highspy: an empty integrality array makes `passModel` fail and `run()` report "Empty"
  (`repro/repro_highs_passmodel.py`); PDLP unusable here.
* First pools drew duplicate instruments and broke determinism across solver paths; fixed.
* Not built or run: exported/compiled portfolio; multiple paths; non-cash collateral, initial
  margin, FX hedges held across decisions; monthly first-year ladder (funding sales happen in
  ~25% of months); dominance pruning; compiled pool kernel (numbers above are NumPy).

## Open questions for the owner

1. Decision budget: 2 s at 1,000 candidates and ~3 s at 10,000 (compiled kernel)?
2. Default sell granularity: per held unit, or pro-rata groups (ccy x rating x 2-year band)?
3. Is buy-only rule behaviour acceptable inside regulatory projections, or must the inner rule
   also restructure (sell to correct key-rate overshoot)?
4. Carry objective: one-year spread carry makes the LP use the full turnover limit (~10% of
   the book sold yearly); use a horizon carry or a turnover penalty?
