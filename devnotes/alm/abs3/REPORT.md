# ABS-3 — ABS on the core: report

Code at the commit this file is in. Machine: 4 cores, 15 GB, CPython 3.13.18 and 3.14.6t,
Cython 3.3.2, modelx `cf0da32`, modelx-cython `9599e52` (both unmodified), core at `b7fbf16` +
the five changes below. Raw outputs: `results/`. Builds: `~/alm_build/abs3/*-<source hash>`.

## Verdict

**The hypothesis holds, with five changes to the core's supplied-rows contract.** ABS-2's
loan-level deals (loan kernel unchanged, waterfall Cells adapted) are the core's `Supplier`:
they read only `Market[s, v, shock]`, their tranche flows are valued by the leg kernel, and
both strategies hold, sell, buy, limit and hedge the tranches with **no ABS code in the
portfolio, strategies or decisions**. The contract as merged was *not* sufficient for a
path-dependent supplier: it leaked the future through a row's maturity (2), gave an
amortising row a useless tenor (3), carried one path's rows into another path's runs (4) and
let missing risk through silently (5); and it had no array constructor for supplied flows (1).
Each change is about supplied rows in general, not about ABS.

## Items and gates

| | What | Where | Tested by |
|---|---|---|---|
| 1 | ABS reads the core's market and shocks; own rate model dropped | `abslib/market.py`, `cells_node.views`, `cells_supplier.obs` | `test_lookahead`, `test_known_answer::*oracle*` (rows fed to the oracle) |
| 2 | flows valued by the leg kernel; defaults in the flows; spread calibrated to price then held ('bucket' over the rating's credit role, or 'held') | `abslib/tranches.py`, core change 1 | `test_known_answer::test_level_pool_value_is_the_quantlib_npv`, `::test_risk_is_the_oracle_revaluation` |
| 3 | expected receipts and value as of each node, no look-ahead | `cells_deal` (states saved per month), `cells_node` | `test_lookahead` (14 cases) |
| 4 | opening holdings and candidates, rule and LP: units, sale with bid-offer (AA/A/BBB **15/25/40 bp**), purchase, encumbrance, 5 key rates per currency, 12-month receipts in the buffer, issuer / rating / asset-class limits | contract attributes (`abslib/tranches.contracts`); the core's generic mechanisms | `test_portfolio` (7), `test_accounting` |
| 5 | par swaps offset a tranche's prepayment-adjusted key rates; balance-linked swaps reserved | `INTERFACES.md` §6 | `test_hedge` |
| 6 | core changes, minimal, each with a failing-before test | below | `core/tests/test_supplier_contract.py`, `results/core_changes/` |
| G1 | no look-ahead on a path-dependent pool | path 0 vs the core's stress path (same to node 29) | `test_lookahead` |
| G2 | identities and the core's independent replay with ABS in the book, by currency incl. collateral | the core's `model/replay.py`, unchanged | `test_accounting` (29: 7 runs × 2 paths + a forward view) |
| G3 | known answer: zero prepay / default level-pay pool vs closed form and QuantLib; waterfall vs ABS-2's oracle | | `test_known_answer` (8) |
| G4 | live == exported == compiled; declared ranges; designed trace sample | `absmodel/compile.py`, `bench/parity.py` | `results/parity_fixture.json`, `results/parity_compile_stats.json` |
| G5 | W1 with 10 % ABS | `bench/w1abs.py` | below |
| G6 | reproducibility: rerun, fingerprint, mutations | `rerun.sh`, `bench/fingerprint.py`, `bench/mutations.py` | `results/mutations.jsonl`, `results/fingerprint_*.jsonl` |

Tests: 61 passed, 1 skipped (3.13: `results/abs_tests_313.txt`; 3.14t:
`results/abs_tests_314t.txt`), live modelx, ~2.5 min. Core suite with the changes: 192 passed
(186 before; `results/core_changes/`).

## Results

**Known answer** (`results/numbers.json`, tests as named). Five identical 6 % level-pay loans,
no prepayment or default, one tranche without fees, reserve, OC or call: realised and expected
receipts equal the annuity payment to < 1e-13, balances the annuity's to < 1e-12, the value at
every 4th node the QuantLib NPV (`ZeroCurve` at the flow dates, calibrated z-spread added)
to < 1e-12. ABS-2's oracle (lists and math only) fed the same rows reproduces the 4-tranche
waterfall's cash and balances on the path, and the base-view flows of nodes 12 and 29, to
< 1e-12 of the pool; the pro-rata branch is reached. K of `par.USD`, `kr10y.USD`, `kr2y.USD`
at node 12 equals the oracle's flows re-projected on the shocked view and discounted in plain
Python to < 1e-10.

**No look-ahead.** On path 0 and the stress path (identical to node 29) every deal's V, E, K
as of nodes 0-29 and R of months 0-27 are bit-identical; six runs (rule and LP; holding,
buying, encumbered, limited) have bit-identical cash, value, units, decision inputs (every
numeric column of the held table) and plans at the decisions of 11 and 23. The expectation
as of node 29 differs from the realisation after the jump (A2: 0.2047 expected vs 0.2092
realised over months 30-47, per unit of face). On the deterministic path, expectation =
realisation to 1.1e-15.

**Prepayment-adjusted risk** (node 12, deal −1, per unit, per bp): parallel A2 (floating)
−1.3e-6 against −4.9e-4 with its projected flows held fixed; M −6.23e-4 vs −6.24e-4 (locked
out behind the seniors). **Hedge**: five USD payer par swaps solved on the M tranche's K
leave a residual ≤ 5e-20 at every key; the same swaps solved on flows held leave 3.5e-5 at
10 years (12 % of the tranche's).

**Portfolio** (fixture, `results/numbers.json`): ABS 9.6 % of the opening positions. The LP
(run 2, cash and only tranches eligible) buys 168-169k of the new deal at each decision,
capped by the 3 % issuer limit; with an SPV sector cap of 5 % (run 5) it sells 215k of held
tranches and buys what fits; the rule buys 168k (run 3) once tenors come from E (change 3; 0
before); the rule's issuer-limit rebalancing sells 62-74k (run 0); encumbered A1 units are
never sold (run 4).

**live == exported == compiled** (fixture, 2 paths: 7 deals' R/E/V/K, 7 runs' cash, value,
collateral, units): **bit-equal** in all three comparisons; 63 s live, 14.8 s exported, 5.3 s
compiled (`results/parity_fixture.json`). Compile: trace 139 s, total 533 s, peak 1.75 GB,
no undeclared range. Fingerprint exported vs compiled: 219 items identical.

**Tests that can fail** (`bench/mutations.py`, `results/mutations.jsonl`): 12 of 12 mutations
caught.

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
| core 3: tenor not from E | `test_candidates_bought_by_both_strategies[3]` |
| core 4: rows not re-supplied on another path | `test_forward_view` |

## W1 with 10 % ABS

W1 (`bench/w1abs.py`; the core's large benchmark: T = 600, path 0, the 5,000-unit book,
~1,000 candidates per annual decision, two currencies, the product liabilities) with **8
opening deals of 1,000 loans** (10 % of the opening value, 61k of 613k; 1.25 % per deal, under
W1's 2 % issuer limit) and **a new deal of 500 loans offered every second decision** (24
deals): **32 deals, 20,000 loans**, each valued at every month of its life (monthly V and E,
K at the 50 decision nodes). Compiled, one thread (`taskset -c 0`), fresh process per run,
alternating with the core's W1 compiled on this machine (`bench/measure_w1.sh`; raw
`results/w1/*.jsonl`, summary `results/w1/summary.json`). Seconds, **min / median**:

| | runs | total | ABS supplier | portfolio + decisions | of which decisions (`mandate.decide`) | liabilities | market | read-back | peak RSS |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| W1 rule, no ABS | 7 | 16.9 / 18.8 | — | 11.0 / 12.0 | 0.69 | 1.12 | 0.60 | 3.7 | 1,691 MB |
| W1 rule, ABS | 7 | 68.5 / 73.7 | 51.8 / 55.9 | 10.7 / 11.8 | 0.70 | 1.03 | 0.69 | 4.0 | 2,537 MB |
| W1 LP, no ABS | 3 | 15.8 / 17.2 | — | 12.3 / 13.3 | 2.45 | 1.14 | 0.63 | 1.4 | 1,702 MB |
| W1 LP, ABS | 3 | 73.4 / 75.0 | 56.0 / 57.4 | 13.6 / 13.6 | 2.66 | 1.32 | 0.66 | 1.6 | 2,696 MB |

**The ABS supplier** (run 0, min of 7): loan projection (ABS-2's kernel) **39.0 s** in 5,906
calls (a base view at every month of each deal's life; base + 6 rate views at risk nodes);
leg books 3.7 s; leg-kernel valuation 2.0 s (incl. calibration 0.4 s); the rest (waterfall
Cells, views, tables) about 7 s. **Valuation vs risk** (`w1abs.py abs-only`, min of 3, `results/w1/abs_risk_split.jsonl`): the
ABS phase with K at the decision nodes 54.4 s, with K only at each deal's cut-off 46.6 s:
**risk 7.8 s** (465 node-deals × 6 re-projected views; loan kernel 40.5 vs 35.3 s), **projection
and valuation at every month 46.6 s** (loan kernel 35.3 s; the monthly re-projection from the
node's state is what "no look-ahead with rate-dependent prepayment" costs). Memory: +1.0 GB at the ABS phase
(32 FlowBooks; E alone is 32 × 11.5 MB). The portfolio and decisions cost the same with and
without ABS (10.7 vs 11.0 s rule; 13.6 vs 12.3 s LP).

**Compile W1 from a small model** (`results/w1/compile_stats_*.json`). The compiled code does
not depend on the horizon, the book or the number of deals; only the declared ranges do. So
W1-ABS is compiled from a **small model** of the same build (T = 48, the core's 18-unit book,
templates of 3 issuers per rating, 12-loan deals, the product liabilities on 6 policies) with
ranges declared for T ≤ 600 (`compile_model(ranges_T=600)`), and W1's inputs -- 248
References: horizon, book, templates, deals, run specs, closes -- are bound to the compiled
package at load (`absmodel.compile.bind`). gcc builds the 9 extension modules in parallel
(`--translate-only`, then `setup.py build_ext --parallel 4`; modelx-cython builds them one
after another).

| compiled from | jobs | trace | translate | gcc | total | peak RSS |
|---|---:|---:|---:|---:|---:|---:|
| W1-ABS itself (T = 600, 5,000 units, 32 deals) | 1 | 593 s | — | — | 1,249 s | 7.2 GB |
| the small model, ranges to T = 600 | 1 | 260 s | — | — | 954 s | 2.4 GB |
| the small model, ranges to T = 600 | 4 | 258 s | 119 s | 230 s | **619 s** | 2.4 GB |
| (the core's W1, its own way) | 1 | 330 s | — | — | 875 s | 4.3 GB |

W1-ABS run on the small compile with W1 bound is **bit-equal to the W1-sized compiled package
over all 600 months** (cash by currency, value, units; both small builds;
`results/w1/small_compile_rows600_equal.json`) and as fast (min of 3, one core: 70.6 vs
72.8 s; `results/w1/w1abs_small_r0.jsonl`, `w1abs_big_r0_check.jsonl`). What is left: gcc on
the largest module (the liabilities, ~3 min) bounds the build; the trace (258 s, the core's
trace runs on the product liabilities and the ABS's direct visits under the tracer) is the
next lever. The fixture compile uses `--jobs 4` too. The core's W1 is still compiled the
core's way (its benchmark, not changed here).

**Workers** (3.14t, exported, annuity liabilities, 4 G2++ paths, `bench/measure_workers.sh`;
the core's compiled models are not run on workers, platform item E): `Path.collect` over 4 paths, one worker against four:
**W1-ABS 597 s → 193 s (3.1x)**, peak RSS 2.8 → 8.2 GB; **W1 without ABS 44.6 s → 19.8 s
(2.3x)**, 2.0 → 5.6 GB (`results/workers/*.jsonl`; one measurement each; cash checksums equal
for 1 and 4 workers). The ABS deals of a path are independent of the portfolio and scale
better than the portfolio recursion.

**What W1 does with the ABS.** W1's month-0 premiums double the portfolio (value 613k at node
0, 1.26M after month 0, in the core's W1 as well), so ABS is 4.7 % after month 0; W1's rule
(purchases by key tenor, rest window 230-361 months) buys no tranche and the LP 316 units in
49 decisions: the ABS runs off (value 58.7k at month 0, 1.2k at 119, 0 at 299). The
supplier's cost does not depend on that: every offered deal is valued at every month of its
life whether bought or not (open question 4).

## Core changes (separate commits under `core/`; failing-before outputs in `results/core_changes/`)

| # | Commit | Change | Why | Fails before |
|---|---|---|---|---|
| 1 | `e76554e` | `assetlib.dated_book`: a leg book of FIXED dated flows from arrays | a supplier's projected flows valued by the kernel without the private `_from_arrays` or a tuple per flow | no `dated_book`; restated bond bit-equal after |
| 2 | `48296c4` | `FlowBook(last=)`: the stated (legal final) maturity is `pk_last_pay` | it was the last *realised* receipt: an LP plan at node 12 changed when rates fell after node 30 (candidate tenor 33 vs 36) | `test_flowbook_maturity_…` (no `last`); ABS `test_runs_before_the_jump[2]` failed |
| 3 | `b3aef81` | a supplied row's tenor at a node is its last expected receipt as of the node (`FlowBook.expected_last`; unit tables, SAA buckets) | with the legal final (30 y) the rule never bought a tranche (its purchases are by key tenor) | `test_flowbook_tenor_…`; fixture run 3 bought 0 |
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

1. **An LP decision with no eligible candidate raises** in the mandate layer
   (`xmandate.decision_data` → `Index`: "cannot reshape array of size 0"); core only,
   `bench/repro_lp_no_eligible.py`, `results/repro_lp_no_eligible.txt`. Left to the session
   owning `mandate/`.
2. **The core's trace sample never buys a supplied row**, so a compiled core with
   `flow_candidates=True` types `Decision.new_flow_cohort` from its 0 and raises when a
   decision buys one ("an integer is required"; seen here before the ABS trace added runs
   900+13 / +14 that buy).
3. modelx-cython builds the extension modules one after another (no `-j`); parallel through
   `--translate-only` + `setup.py build_ext --parallel N` (above): 954 → 619 s.
4. modelx: releasing a child item (`del Node[a]`) works only inside a collect item; the ABS
   therefore computes all deals of a path in one `Deal.collect()` (a deal's working state —
   loan states at every month, 23 MB per 1,000 loans — is released with its item).

## Open questions for the owner

1. **Tenor of an amortising row**: last expected receipt as of the node (built). A weighted
   average life would bucket ABS shorter; the rule's key-tenor purchases depend on it.
2. **Bid-offer for ABS**: AA/A/BBB 15/25/40 bp proposed (1.5x corporates). Confirm.
3. **Spread convention**: 'bucket' default (calibrated residual over the rating's credit
   role, so values follow the scenario's spreads); 'held' available.
4. **W1-ABS share**: 10 % of the opening value; W1's month-0 premiums double the portfolio,
   and W1's rule (key-tenor purchases, rest window 230-361 months) buys no tranche, so ABS runs
   off. Should the benchmark keep ABS at 10 % (eligibility or a minimum share)?
5. **Balance-linked swaps**: build the derivative supplied row (INTERFACES §6)?
