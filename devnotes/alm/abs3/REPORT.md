# ABS-3 — ABS on the core: report

Code at the commit this file is in. Machine: 4 cores, 15 GB, CPython 3.13.18 and 3.14.6t,
Cython 3.3.2, modelx `cf0da32`, modelx-cython `dbca747` (the pinned compiler; both unmodified),
core at CORE-1's `3b25f9c`, which contains the five supplied-rows changes below (as `56d4e5c`)
and the supplier-stated tenor `L`. **Record of this head: `results/rerun/`** (one pass of
`rerun.sh`, 2,014 s, exit 0). Earlier measurements: `results/w1/`, `results/workers/` (core
`b7fbf16` + the changes, modelx-cython `9599e52`).

## Verdict

**The hypothesis holds, with five changes to the core's supplied-rows contract.** ABS-2's
loan-level deals (loan kernel unchanged, waterfall Cells adapted) are the core's `Supplier`:
they read only `Market[s, v, shock]`, their tranche flows are valued by the leg kernel, and
both strategies hold, sell, buy, limit and hedge the tranches with **no ABS code in the
portfolio, strategies or decisions**. The contract as merged leaked the future through a row's
maturity (2), gave an amortising row a useless tenor (3), carried one path's rows into another
path's runs (4), let missing risk through (5) and had no array constructor for flows (1).
Each change is about supplied rows in general, not about ABS; all five are now in the core.
The first review's two majors are fixed at this head: the tenor a decision reads is the
supplier's `L` (M1), and the opening z-spread is deal data calibrated on the base market (M2).

## Items and gates

| | What | Where | Tested by |
|---|---|---|---|
| 1 | ABS reads the core's market and shocks; own rate model dropped | `abslib/market.py`, `cells_node.views`, `cells_supplier.obs` | `test_lookahead`, `test_known_answer::*oracle*` (rows fed to the oracle) |
| 2 | flows valued by the leg kernel; defaults in the flows; spread calibrated to price then held ('bucket' over the rating's credit role, or 'held') | `abslib/tranches.py`, core change 1 | `test_known_answer::test_level_pool_value_is_the_quantlib_npv`, `::test_risk_is_the_oracle_revaluation` |
| 3 | expected receipts, value and tenor `L` as of each node, no look-ahead | `cells_deal` (states saved per month), `cells_node` | `test_lookahead` (14 cases) |
| 4 | opening holdings and candidates, rule and LP: units, sale with bid-offer (AA/A/BBB **15/25/40 bp**), purchase, encumbrance, 5 key rates per currency, 12-month receipts in the buffer, issuer / rating / asset-class limits | contract attributes (`abslib/tranches.contracts`); the core's generic mechanisms | `test_portfolio` (9), `test_opening_spread`, `test_accounting` |
| 5 | par swaps offset a tranche's prepayment-adjusted key rates; balance-linked swaps reserved | `INTERFACES.md` §6 | `test_hedge` |
| 6 | core changes, minimal, each with a failing-before test | below | `core/tests/test_supplier_contract.py`, `results/core_changes/` |
| G1 | no look-ahead on a path-dependent pool | path 0 vs the core's stress path (same to node 29) | `test_lookahead` |
| G2 | identities and the core's independent replay with ABS in the book, by currency incl. collateral | the core's `model/replay.py`, unchanged | `test_accounting` (30: 7 runs × 2 paths + forward views) |
| G3 | known answer: zero prepay / default level-pay pool vs closed form and QuantLib; waterfall vs ABS-2's oracle | | `test_known_answer` (8) |
| G4 | live == exported == compiled; declared ranges; designed trace sample | `absmodel/compile.py`, `bench/parity.py` | `results/rerun/parity.json` |
| G5 | W1 with 10 % ABS | `bench/w1abs.py` | below |
| G6 | reproducibility: rerun, fingerprint, mutations | `rerun.sh`, `bench/fingerprint.py`, `bench/mutations.py` | `results/rerun/mutations.jsonl`, `results/rerun/fingerprint_*.jsonl` |

Tests at this head (`results/rerun/`): ABS 63 passed, 1 skipped (live modelx, 2.6 min); core
249 passed, 1 skipped.

## Results

**Known answer** (`results/rerun/numbers.json`). A level-pay pool without prepayment,
default, fees or call: receipts equal the annuity payment to < 1e-13 and the value the
QuantLib NPV (calibrated z-spread added) to < 1e-12. ABS-2's oracle fed the same rows
reproduces the 4-tranche waterfall on the path and the base views of nodes 12 and 29 to
< 1e-12 (pro-rata branch reached); K at node 12 equals the oracle's re-projected flows
discounted in plain Python to < 1e-10.

**No look-ahead.** On path 0 and the stress path (identical to node 29) every deal's V, E, K
and `L` as of nodes 0-29 and R of months 0-27 are bit-identical, as are six runs' cash,
value, units, decision inputs and plans at 11 and 23; after the jump expectation and
realisation differ. On the deterministic path expectation = realisation to 1.1e-15.

**Risk and hedge.** Prepayment-adjusted parallel risk of the floating A2 at node 12 is
−1.3e-6 per bp against −4.9e-4 with its flows held. Five par swaps solved on the M tranche's
K leave ≤ 5e-20 at every key; solved on flows held, 3.5e-5 (12 %).

**Portfolio with the true tenors** (fixture, `results/rerun/numbers.json`; ABS 9.6 % of the
opening positions). With cash and only tranches eligible, **the LP (run 2) buys 167.7k /
168.4k / 169.0k units** of the new deal at 11 / 23 / 35 and **the rule (run 3) 167.7k /
168.0k / 168.2k**, each capped by the 3 % issuer limit (the rule also rotates out of held
tranches). With the whole universe eligible (runs 0, 1) neither buys a tranche; their ABS
"sales" at 23 and 35 are A1 rows already paid off (value 0; minor m1). Under a 5 % SPV cap
(run 5) the LP sells 135k of live tranches at 11. The B tranches' `L` lies near month 170,
far beyond T = 48. Encumbered units are never sold (run 4).

**Opening spread under a stress from node 0** (`test_opening_spread`): path 0 values the
opening tranches at their price, the stressed path off it; new issues are priced at par on
their own path.

**live == exported == compiled** (fixture, 2 paths: 7 deals' R/E/V/K, 7 runs' cash, value,
collateral, units): **bit-equal** in all three comparisons; 51.5 s live, 11.0 s exported,
3.8 s compiled (`results/rerun/parity.json`). Compile (`--jobs 4`): trace 36 s, total 191 s,
peak 0.76 GB, no undeclared range. Fingerprints: fixture 219 items, W1-ABS 296.

**Tests that can fail** (`bench/mutations.py`, `results/rerun/mutations.jsonl`): 14 of 14
mutations caught.

| Mutation | Caught by |
|---|---|
| views read the realised rows ahead (no forward view) | `test_supplied_rows_as_of_each_node` |
| a node reads the loans' state one month ahead | `test_expectation_is_realised_on_the_forward_path` (invisible to the path pair: month m's flows depend on rates at node m − 1) |
| z-spread dropped; every flow paid a month late | `test_level_pool_value_is_the_quantlib_npv` |
| waterfall without its pro-rata branch | `test_waterfall_on_the_path_reproduces_abs2_oracle` |
| rate risk zeroed; rate risk on the flows held | `test_risk_is_the_oracle_revaluation` |
| expected receipts a month late | `test_expectation_is_realised_on_the_forward_path` |
| bid-offer by rating dropped | `test_what_a_decision_sees_of_a_tranche` |
| core 2: stated maturity ignored | `core: test_flowbook_maturity_…` (since change 3 decisions read the tenor from E; the stated maturity is the row's life) |
| core 3: tenor at a node not read (`expected_last` bypassed) | `test_candidates_bought_by_both_strategies[3]` |
| core 4: rows not re-supplied on another path | `test_forward_view` |
| `L` cut at the horizon (as E is) | `test_tenor_is_the_supplier_L_beyond_the_horizon` |
| opening z-spread re-calibrated on each path | `test_opening_spread` |

## W1 with 10 % ABS at node 0

**This head** (`results/rerun/`; compiled small model, W1's inputs bound, one core, one run
each; compiled == exported over 600 months for both runs):

| W1-ABS | total | ABS supplier | of which loan kernel | portfolio + decisions | peak RSS |
|---|---:|---:|---:|---:|---:|
| rule (run 0) | 52.6 s | 39.7 s | 30.5 s | 8.1 s | 2,597 MB |
| LP (run 2) | 51.6 s | 40.4 s | 31.0 s | 8.5 s | 2,751 MB |

| compile (small model, ranges to T = 600, `--jobs 4`) | trace | translate | gcc | total | peak RSS |
|---|---:|---:|---:|---:|---:|
| modelx-cython `dbca747` (this head) | 62.5 s | 152 s | 106 s | **267 s** | 1.09 GB |
| modelx-cython `9599e52` (earlier) | 258 s | 119 s | 230 s | 619 s | 2.4 GB |

W1 (T = 600, 5,000-unit book, ~1,000 candidates per annual decision, two currencies) with
**8 opening deals of 1,000 loans** (10 % of the opening value at node 0) and **a 500-loan
deal offered every second decision**: **32 deals, 20,000 loans**, each valued at every month
of its life. Earlier measurements (`results/w1/`), seconds **min / median**:

| | runs | total | ABS supplier | portfolio + decisions | of which decisions (`mandate.decide`) | liabilities | market | read-back | peak RSS |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| W1 rule, no ABS | 7 | 16.9 / 18.8 | — | 11.0 / 12.0 | 0.69 | 1.12 | 0.60 | 3.7 | 1,691 MB |
| W1 rule, ABS | 7 | 68.5 / 73.7 | 51.8 / 55.9 | 10.7 / 11.8 | 0.70 | 1.03 | 0.69 | 4.0 | 2,537 MB |
| W1 LP, no ABS | 3 | 15.8 / 17.2 | — | 12.3 / 13.3 | 2.45 | 1.14 | 0.63 | 1.4 | 1,702 MB |
| W1 LP, ABS | 3 | 73.4 / 75.0 | 56.0 / 57.4 | 13.6 / 13.6 | 2.66 | 1.32 | 0.66 | 1.6 | 2,696 MB |

**The ABS supplier** (run 0): loan kernel 39.0 s in 5,906 calls (every month of each deal's
life), leg books 3.7 s, leg kernel 2.0 s, risk 7.8 s of the total; memory +1.0 GB. Portfolio
and decisions cost the same with and without ABS.

**Compile from a small model.** The compiled code depends only on the declared ranges, so
W1-ABS is compiled from a small model (T = 48, 18 units, 12-loan deals) with ranges to
T = 600 and W1's 248 inputs bound at load (`absmodel.compile.bind`); gcc runs in parallel.

| compiled from | jobs | trace | translate | gcc | total | peak RSS |
|---|---:|---:|---:|---:|---:|---:|
| W1-ABS itself (T = 600, 5,000 units, 32 deals) | 1 | 593 s | — | — | 1,249 s | 7.2 GB |
| the small model, ranges to T = 600 | 1 | 260 s | — | — | 954 s | 2.4 GB |
| the small model, ranges to T = 600 | 4 | 258 s | 119 s | 230 s | **619 s** | 2.4 GB |
| (the core's W1, its own way) | 1 | 330 s | — | — | 875 s | 4.3 GB |

Small compile + bind is bit-equal to the W1-sized compile over 600 months.

**Workers** (3.14t, exported, annuity liabilities, `Path.collect` over 4 G2++ paths, 1 vs 4
workers; `results/workers/`): W1-ABS 597 → 193 s (3.1x), W1 without ABS 44.6 → 19.8 s (2.3x);
cash checksums equal.

**What W1 does with the ABS** (this head, true tenors). ABS is 10 % at node 0; W1's month-0
premiums double the portfolio (613k at node 0, 1.26M after month 0, in the core's W1 as well),
so ABS is 4.7 % after month 0. W1's rule (purchases by key tenor, rest window 230-361
months) buys no tranche. The LP buys 316 units in 49
decisions (301 at the second, 15 at the tenth). The ABS runs off (58.7k at month 0, 15 at
119, 0 at 299). Every offered deal is valued at every month of its life whether bought or
not (open question 4).

## Core changes (made here as separate commits, now in the core as `56d4e5c`; failing-before outputs in `results/core_changes/`)

| # | Commit | Change | Why | Fails before |
|---|---|---|---|---|
| 1 | `e76554e` | `assetlib.dated_book`: a leg book of FIXED dated flows from arrays | a supplier's projected flows valued by the kernel without the private `_from_arrays` or a tuple per flow | no `dated_book`; restated bond bit-equal after |
| 2 | `48296c4` | `FlowBook(last=)`: the stated (legal final) maturity is `pk_last_pay` | it was the last *realised* receipt: an LP plan at node 12 changed when rates fell after node 30 (candidate tenor 33 vs 36) | `test_flowbook_maturity_…` (no `last`); ABS `test_runs_before_the_jump[2]` failed |
| 3 | `b3aef81` | a supplied row's tenor at a node is its last expected receipt as of the node (`FlowBook.expected_last`; unit tables, SAA buckets); at `3b25f9c` read from the supplier's `L` (E, cut at the horizon, only where `L` is not stated; review M1, m2) | with the legal final (30 y) the rule never bought a tranche (its purchases are by key tenor) | `test_flowbook_tenor_…`; fixture run 3 bought 0 |
| 4 | `f5ed30c` | `Run.resupplied`: a run opening from another path's state re-supplies rows that carry a `supply_key` (`Supplier.resupply`), ids and price kept | a forward view of G2++ path 1 held path 1's rows: receipts after the node were path 1's future | ABS `test_forward_view` |
| 5 | `1de259b` | `flowbook.value_risk` raises on K missing at a node | NaN risk reached the decision silently (V and E already raised) | `test_flowbook_missing_risk_raises` |

Not changed: `mandate/*`, `model/prepare_books.py`, `bench/fingerprint.py` (another session's
files). The core's toy supplier states no `last` / `supply_key` and behaves as before.

## What the supplied-rows contract lacked

The five above, and two still open: (a) a supplied **derivative** row (a balance-linked swap
needs `deriv`, a netting set and stressed values per node for the buffer — INTERFACES §6);
(b) **E dense in nodes × months**: W1-ABS holds [rows × 601 × 600] per deal (11.5 MB for 4
tranches), whether or not a decision reads a node.

## Platform and core gaps (reproducers)

1. Fixed in the core at `3b25f9c`: an LP decision with no eligible candidate gives a no-trade
   plan (it raised; `bench/repro_lp_no_eligible.py`), and the core's trace runs buy supplied
   rows (a compiled `Decision.new_flow_cohort` was typed from 0).
2. modelx-cython builds the extension modules one after another (no `-j`); parallel through
   `--translate-only` + `setup.py build_ext --parallel N`.
3. modelx: releasing a child item (`del Node[a]`) works only inside a collect item; the ABS
   therefore computes all deals of a path in one `Deal.collect()`.

## Known limitations

1. **A second compiled model.** The ABS compiles its own package (`absmodel/compile.py`,
   from a small model with ranges to T = 600) beside the core's. One compiled model needs in
   the core: (a) a supplier hook in `build_model`; (b) trace specs sizing supplier units from
   the supplier's row count; (c) trace runs that buy supplied rows (done at `3b25f9c`);
   (d) sample and spec hooks for the supplier's direct visits (Deal, Node, View, Wf are
   released collect items) and declared ranges.
2. **Run time.** W1-ABS takes about 52 s at this head against about 17 s for W1 without ABS
   (measured earlier): every live deal is re-projected at every month. Not optimised.

## Open minors (first review)

* **m1** a paid-off tranche's units stay held until legal final; the rule "sells" value-0 rows
  (identities and replay close).
* **m3** no fixture deal reaches a call, trigger failure or write-down within T = 48 (the
  reviewer ran one: no leak).
* **m4** test strength: some mutations caught by errors, not assertions; hedge residual test
  close to a tautology; oracle fed the code's own views.
* **m5** `absmodel.compile.bind` checks nothing (missing References skipped; no shape or
  dtype check).
* **m7** calibration raises when the price is inconsistent with very high defaults.

Fixed: m2 (in the core), m6 (run 2 LP in the small-compile equality; "10 % at node 0").

## Open questions for the owner

1. **Tenor of an amortising row**: last expected receipt (`L`, built) or weighted average
   life (shorter buckets)?
2. **Bid-offer for ABS**: AA/A/BBB 15/25/40 bp proposed (1.5x corporates). Confirm.
3. **Spread convention**: 'bucket' default (residual over the rating's credit role); 'held'
   available. Opening spreads calibrated on path 0: confirm it as the base market.
4. **W1-ABS share**: 10 % at node 0, 4.7 % after month 0, then run off. Keep it at 10 %?
5. **Balance-linked swaps**: build the derivative supplied row (INTERFACES §6)?
