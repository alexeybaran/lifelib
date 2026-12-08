> Superseded in structure by PLAN-M2 version 9 section 4 (nine parts defined by timers). The table below is the first, six-part version; the independent critique found that part 3's sub-items sum to 2.95 s, not 2.7 s, and that stresses and margin are double counted between parts 1 and 3. It is rebuilt when workers A3's F6 and F7 are reviewed.

# Run-time budget: where one projection's time goes and what is done about each part

The reference is one projection on one scenario path: 600 months, about 5,000 to 9,000
instruments held, 49 investment decisions, compiled, one core. Milestone I takes about 14 s for
it with rule-based reinvestment (`perf/REPORT.md`, "W1 run 0"; 13.93 s measured). This table is
kept current by the orchestrator; every figure names its source. "Measured" means on the
Milestone II step harness (`devnotes/alm/m2/`); "estimate" means not yet measured.

| Part | What it is | Milestone I, s | What is done about it | State | Expected, s |
|---|---|---|---|---|---|
| 1. Decision-time analytics | At each of the 49 decisions: build and value about 1,000 new candidate instruments (1.56), expected cash-flow ladders of everything held (1.53), unit tables (0.93), risk figures of holdings (0.39), the rule itself (0.54), posting and checks (0.31), stresses (about 0.5). About 118 ms per decision | 5.8 | (a) Simple rebalancing needs none of it: a few array operations per decision. (b) For rule and optimiser: candidates, ladders and unit tables are properties of the instrument, not of the run, so they move to the per-path instrument table and are looked up; candidates limited to what can be bought (80 % of those created are never bought) | (a) measured at 1.6 ms per decision before the owner's requirement of negligible, linear cost; rework running (F4). (b) table measured for values only (`p1/x17`); ladders and unit tables not yet measured (F6) | (a) under 0.05. (b) estimate 1 to 2, to be measured |
| 2. Detailed read-back | After the run, every month's instrument-level figures are read back and checked | 3.6 | Output specification: aggregated figures are reduced inside the loop; detail only for the months asked for, by re-running from a checkpoint | measured: 0.13 s for class-level output over 600 months (`p1/x03`); checkpoint restart exact (`p1/x15`) | 0.1 |
| 3. Monthly loop | Each month, for each instrument held: value it (1.5), cash receipts (0.2), derivative margin and collateral (0.4), apply trades (0.25), plus the model's own bookkeeping (0.6) | 2.7 | Step function in place of one model Cell per item; native kernel entry; skip instruments with zero units; shared instrument table across runs on a path | measured 2.07 s with the step function (`p1/x01`): bookkeeping 0.6 to 0.3, kernels unchanged. Native entry and zero-unit skip measured separately (0.2 s and 0.82x of valuation), being combined (F1, F2) | 1.5 for a first run on a path; about 1.0 for a repeated run on the same path (estimate from 5 runs: 2.25 against 3.40 s of valuation) |
| 4. Liabilities | Per path, not per run: projection (0.07), value at 50 closes (0.15), key-rate sensitivities (0.63) | 0.85 | Already compiled and computed once per path. Sensitivities computed only when a policy uses them | no change needed; on-demand sensitivities not yet built | 0.2 without sensitivities, 0.85 with |
| 5. Scenario path and market | Per path: path, fixings, curve contexts | 0.7 | Computed once per path and shared by every run on it | no change planned | 0.7 once per path |
| 6. Load | Load the compiled model and bind inputs, once per process | 0.4 | None | no change planned | 0.4 once per process |
| **Total, first run on a path** | | **14.0** | | | **about 3** with simple rebalancing; **about 4 to 5** with rule or optimiser, pending F6 |
| **Each further run on the same path** (a Bermuda trial) | parts 1 and 3 only | 6.4 measured on the trial proxy | | F3 running | about 1 with simple rebalancing; 2 to 3 with rule or optimiser, pending F3 and F6 |

Open items, in order of seconds at stake:
1. Part 1 for rule and optimiser (5.8 s) has no measured answer yet beyond the shared value table: F6.
2. Part 3 kernels (1.6 s of the 2.07): the arithmetic itself is untouched; block and table shortcuts were tried and do not pay (`p1/x17`).
3. Solver time is outside this table: an optimiser run adds about 1 s of solves per run in Milestone I (worker C measures alternatives).
