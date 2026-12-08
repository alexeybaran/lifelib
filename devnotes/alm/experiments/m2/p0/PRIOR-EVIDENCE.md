# P0-A1 Prior evidence, check of §1a, solver inventory

| | |
|---|---|
| Plan reference | PLAN-M2.md v7 §10 P0, item A1; §1a; §6 axes A–K and S |
| Worker, dates | P0 worker A, 2026-12-08 |
| Branches and commits | lifelib `alm/m2-a` (from 0c861190); every path below is relative to `devnotes/alm/` at that commit unless stated |
| State | done: pass (every claim cites a location) |

Marks: **[read]** I read the file or code at the location cited; **[ran]** I ran it in this
work (P0-A3 capture, `RECORD.md`); **[inferred]** reasoned from what was read, not checked.
"Report" numbers are the earlier experiment's own measurements. I did not rerun them.

## Question and pass condition

From PLAN-M2 §10, P0 A1:
- (a) Which questions on axes A–K and S are already answered by an earlier experiment or by
  existing code, and with what measured result?
- (b) Is every "exists" claim of §1a true? Cite file and function, and correct the false ones.
- (c) An inventory of the solvers.

Pass condition: every claim cites a location.

---

## (a) Prior evidence by axis

Commits are the last commit that touched the cited folder or file (`git log -1`).

### A. Organisation of the monthly calculation

| # | Question | Evidence (location, commit) | Result | Mark |
|---|---|---|---|---|
| A-1 | Cost of Milestone I's per-cohort layout (option A1) | `perf/REPORT.md` §1 tables "W1 run 0/2 compiled", 2f6af711 | W1 run 0 compiled 13.93 s median (component model 12.98 s, 6.8 % short); run 2 12.82 s (11.77 s, 8.2 % short). Exported 48.89 / 48.75 s | read |
| A-2 | Which part of A1's time is "the monthly loop" | `experiments/m2/p0/results/monthly_loop_components.json` (this work) from `perf/results/attribution.json` | 2.72 s (run 0), 2.39 s (run 2) of the run, counted per X1-SPEC §5 | ran (arithmetic) |
| A-3 | Floor of the same library calls with the model removed | `experiments/m2/p0/results/monthly_floor_run{0,2}.json` (this work) | values + receipts + margin 1.36 s (run 0) / 0.95 s (run 2); valuation alone 1.04 / 0.66 s | ran |
| A-4 | Does one stacked call beat per-cohort calls? | same files, `sample_*` | No: 0.0227 vs 0.0213 s at 12 months of run 0. Dead rows are cheap (live-only 0.0229 s). Run 2: live-only rows 0.0076 vs 0.0141 s | ran |
| A-5 | Batch kernel vs scalar Cells vs per-month arrays (granular rows in modelx) | `experiments/x-unit/REPORT.md` "W1 pass 1", 7a40326d | batch kernel 0.34 s; tuned scalar Cells 1.30 s; plain scalar Cells 2.68 s (1.18 GB retained); per-month arrays 2.80 s. Matured rows in the kernel about 4 ns each | read |
| A-6 | Does compiling the portfolio Cell layer pay? | `experiments/x-skel/REPORT.md` header (H4), 7a40326d | compiling the portfolio Cells cut recursion time by 1.02–1.03x | read |
| A-7 | Estimate of a stacked book with a month step (the A2 family) | `core/STRUCTURAL-DESIGN.md` "EXPECTED TIME", b9890e1b | estimate only, never built: monthly projection 3.4 s → 0.3–0.5 s; block valuation (k4, several months per call) about 0.2 s | read; the numbers are the note's own estimates |
| A-8 | Memory of months as Cells (A2c) | `PLAN-M2.md` §6 A2c row citing a trial; `experiments/x-levels/REPORT.txt` | 31.5 MiB of holdings vectors in one trial (plan). Child Spaces per trial 409/862/1,409 MB at 1/2/4 workers, 320–340 MB with release | read |
| A-9 | Release inside a long recursion (the modelx feature PC1 / A2w would need) | `experiments/p-scope/DESIGN.txt` lines 17 and 349 (R9 "in-frame release"), 7f294c2c | specified, not built | read |
| A-10 | Checkpoint and replay of a run | `core/model/replay.py` (f8861846); this work's `capture/` | an independent replay rebuilds cash, units and collateral from a trade log. On the capture: 2.9e-12 / exact / 3.3e-15 (`capture/results/check.jsonl`) | read, ran |
| A-11 | The solver's warm state is carry | `capture/results/manifest_run2.json` `plan_parts_not_picklable`; `almcore/portfoliolib/strategy.py:194-225` (`MandateStrategy._loops` → `mandate.Decisions` = `policy.InnerLoop`); `almcore/mandate/xmandate.py:720-723` (`Decider` builds a `Session` with mode 'warm' unless reproducibility 'exact') | W1 run 2 uses reproducibility 'fast' (the default), so each decision starts from the previous decision's HiGHS basis, held on the strategy object, not in a Cell | read, ran |
| A-13 | Per-path tables of the opening book (option A3) | `core/model/cells_path.py:85-98` (`opening_R`, `opening_val`, `opening_dval`, `opening_risk`); `core/model/cells_run.py:182-216` (`shared`, `cohort_R`, `val`, `dval`, `rval`) | A3 **exists for the opening book**: when the opening is shared (`opening()['shared']`), every run on the path reads one per-path table. Purchased cohorts are valued per run. Size at W1: about 106 MB per path (X1-SPEC §7, H5) | read |
| A-12 | Is the trial driven by monthly work or by decisions? | `perf/REPORT.md` §3 ranked table | a 6.35 s trial: expected ladders 1.48, Cells 0.79, unit tables 0.79, monthly valuation 0.78, rule 0.48 s … The monthly part is less than half | read |

### B. Outputs

| # | Question | Evidence | Result | Mark |
|---|---|---|---|---|
| B-1 | Cost of keeping everything (B1) | `perf/REPORT.md` W1 run 0 compiled: read-back components | read-back 3.39 s (`month_row` etc.) + 0.20 s, against the 2.72 s monthly loop (`monthly_loop_components.json`, `readback`) | read |
| B-2 | Memory of keeping everything | `RESULTS-M1.md` (58c9425d): W1 peak about 1.8 GB. Capture process peak 2.5–2.6 GB (`capture/results/manifest_run*.json`) | | read, ran |
| B-3 | Exact re-run vs re-solve | `almcore/mandate/session.py` docstring (modes table) | a warm re-solve matches a cold one to about 1e-9, not bit-equal. That supports B3's "replay recorded trades" | read |
| B-4 | Reductions from rows | `core/almcore/aggregate.py:14-42` (`_stat`, `series`, `reduce`) | over-paths reductions exist (mean, max, …). Per-month row reducers (B2) do not exist | read |
| B-5 | Exported models do not clear values when a Reference changes | `decisions/D-M0-wave1.md` P-FIX defect list (defect 6 = PC3), 71f1e5c2 | known defect, not fixed in Milestone I | read |

### C. Rebalancing without optimisation

| # | Question | Evidence | Result | Mark |
|---|---|---|---|---|
| C-1 | Does a fixed-proportions strategy exist? | `almcore/portfoliolib/strategy.py:263` `IMPLEMENTATIONS = {'rule', 'mandate', 'none'}` | No (also CRITIQUE-M2-plan-v6 M4) | read |
| C-2 | Size of the Milestone I rule | `almcore/mandate/rules.py` | 1,236 lines (`wc -l`), as PLAN §6 C3 says | read |
| C-3 | Reinvestment to proportions (the nearest thing) | `core/model/cells_run.py:681` `reinvest(t)`, `:535` `saa(dm)`, `almcore/portfoliolib/saa.py:128` `reinvest_plan` | Reinvests in the SAA weights measured after the latest decision (`saa(dm)` = post-trade weights by bucket), not in stated target weights | read |
| C-4 | Rule vs LP cost and plans | `experiments/x-opt/REPORT.md` line 84 | rules 4 ms vs LP 110 ms per decision at 10,000 candidates | read |

### D. Stating an optimisation problem

| # | Question | Evidence | Result | Mark |
|---|---|---|---|---|
| D-1 | Own layer vs libraries | `experiments/x-opt2/REPORT.md` §A (88e53684) | own layer 25–70x faster to build than the libraries; build 13.6 ms vs PuLP 886 ms (D-M0) | read |
| D-2 | Same optimum across libraries; threads | `experiments/x-opt3/REPORT.md` §1, §3, §7 (2c9b5b79) | every library reaches the same optimum (≤ 2e-14). OR-Tools and pyscipopt re-take the interpreter lock. CVXPY with glue costs +41 ms per decision at 1,000 candidates; 21.9 ms per decision at the design point | read |
| D-3 | Cold vs warm, sequences | `experiments/x-opt4/REPORT.md` Part B (c797e87e); `experiments/x-opt/REPORT.md` line 70 | 5,000/1,000 cold 11.6–18.2 ms per process, 13–15 ms typical. Warm re-solve 3.4 vs cold 22 ms (X-OPT). 4 threads 3.96x (D-M0) | read |
| D-4 | PuLP syntax cost | `experiments/x-opt5/REPORT.md` Summary (2d50a1bc; follow-up 8877a1a0) | +0.4–0.5 ms of Python per model build. 13 ms vs real PuLP 364 ms (4.3.1) / 581 ms (3.3) at 5,000/1,000 | read |
| D-5 | Quadratic and integer in HiGHS | `PLAN-M2.md` §6 D "Known limits" | HiGHS 1.16: QP yes, MIQP no. PuLP syntax has no quadratic terms | read (plan); not rerun |
| D-6 | Simplex vs IPM vs PDLP | `experiments/x-opt/REPORT.md` line 67 | dual simplex 24 / 82 ms (pool 1k / 10k); IPM 315 / 875 ms; PDLP 102 s | read |

### E. Assembly

| # | Question | Evidence | Result | Mark |
|---|---|---|---|---|
| E-1 | Builder functions exist | `core/model/build.py` (`derive_run` :568, `build_model`) | the core is assembled by builder functions (E2); `derive_run` derives a run Space for a framework | read |
| E-2 | A framework as an assembly | `core/frameworks/bermuda/model.py:232` `build_model`, `:198` `extend` | Bermuda extends the core model with Cells (`sba_trial`, `sba_solve`) and derived run Spaces | read |

### F. Irregular assets

| # | Question | Evidence | Result | Mark |
|---|---|---|---|---|
| F-1 | Supplier contract | `abs3/REPORT.md` Verdict (4195ca7e); `core/almcore/assetlib/flowbook.py:267` `values`; `core/model/cells_supplier.py` | ABS-2's loan-level deals are the core's `Supplier`. Tranches are held, sold, bought, limited and hedged with no ABS code in the portfolio; five changes to the supplied-rows contract were needed and merged | read |
| F-2 | Cost of ABS in a run | `perf/REPORT.md` "W1 with ABS" | run 0 59.47 s, run 2 67.94 s median, against 13.9 / 12.8 s without ABS | read |
| F-3 | Scalar vs vector loans | `experiments/x-abs/REPORT.md` Answer (01e54af2) | scalar Cells 2.7x vector at 10,000 loans (0.96 vs 0.36 s per 360-month path) | read |

### G. Hard assemblies (Bermuda)

| # | Question | Evidence | Result | Mark |
|---|---|---|---|---|
| G-1 | Nested solve on Spaces, threads | `experiments/x-levels/REPORT.txt` (7f294c2c); PLAN §6 G | 2.5x best, 1.85x median on 4 workers. Memory 836 → 3,164 MB. Silent serial run with a Reference-binding child formula; relative Reference live ≠ export; compiled refuses 4 workers on a `_parent` read | read |
| G-2 | Nine-path best estimate | `core/frameworks/bermuda/REPORT.md` Milestone 1 table (8a32052e); `RESULTS-M1.md` | BEL 557,935.80 (LP) / 630,252.11 (rule). Nine paths on 4 processes; 245 s with builds present | read |
| G-3 | Sharing the candidate pool across trials | `core/frameworks/bermuda/REPORT-followup.md` (84b14742) | bit-identical; nine paths rule 226.5 → 180.7 s, LP 209.0 → 171.9 s | read |
| G-4 | Funding solve | `core/frameworks/bermuda/solve.py:105` `funding_solve` | see (c) | read |

### I. Kernel technology

| # | Question | Evidence | Result | Mark |
|---|---|---|---|---|
| I-1 | Cython pure-Python mode kernels, parity | `experiments/x-deriv/REPORT.md` H13 (41156060); `experiments/x-int/REPORT.md` Verification (c74f6518) | value per unit vs QuantLib ≤ 2.2e-16; risk 9.1e-16; compiled vs pure ≤ 1e-12 | read |
| I-2 | Per-month discount table | `decisions/D-M0-wave1.md` lines 126-128 (X-MKT) | 10,000 bonds 2.7 ms per valuation per-flow vs 0.46 ms with a per-month table, "valid when flows fall on whole months". The core's leg kernel uses `df_day` (`assetlib/legkern.py:261,291,408,431`), not the table | read |
| I-3 | Call cost from compiled Cells | `core/STRUCTURAL-DESIGN.md`; PLAN §6 K PC7 (aa2867b) | about 10 ns per direct typed call (C numbers), about 110 ns with an ndarray argument | read |
| I-4 | Native code in compiled formulas | `experiments/x-unit/REPORT.md` "Native evidence" | 51 compiled scalar formulas contain no Python C-API calls | read |

### J. What is compiled

| # | Question | Evidence | Result | Mark |
|---|---|---|---|---|
| J-1 | Compile times | `RESULTS-M1.md` | core 238 s, Bermuda 248 s, ABS 273 s. `--incremental` unsafe | read |
| J-2 | Compiled vs exported vs live | `RESULTS-M1.md`; `experiments/x-int/REPORT.md` | live = exported bit-equal; compiled within 9.1e-13 | read |
| J-3 | Liabilities as arrays (J3) | `experiments/x-liab/REPORT.md` §7 "Nested use" (97ada70b); `core/model/cells_path.py:115` `liab_payment` | interface `values(v, curves)`, `expected_flows(v, curve)`. In Milestone I liabilities are computed once per path and read as arrays | read |
| J-4 | Liabilities' cost | `perf/REPORT.md` W1 run 0 compiled; `experiments/x-skel/REPORT.md` | 0.90 s compiled per path in W1. X-SKEL: about 584 s at W1 size before the collect route | read |
| J-5 | Compile from a small model, bind at load | `core/frameworks/bermuda/REPORT-followup.md`; `core/frameworks/bermuda/compile.py:245,281` (`bind`, `load_bound`) | T = 48, ranges for 600; 700 s, 1.6 GB; bit-equal to the export. Used by this work's capture (`RECORD.md`) | read, ran |

### K. Platform changes

| # | Question | Evidence | Result | Mark |
|---|---|---|---|---|
| K-1 | PC1 retention window | `experiments/p-scope/DESIGN.txt` R9 | specified (in-frame release), not built | read |
| K-2 | PC2/PC3 | `decisions/D-M0-wave1.md` (P-FIX defect 6) | defect known; no prototype | read |
| K-3 | PC5 incremental compile | `RESULTS-M1.md`; PLAN §6 K (4b79c6b) | exists on the compiler fork, unsafe as reviewed | read |
| K-4 | Release of child items in collect | `experiments/p-child/DESIGN.txt` part A (cfc57b14) | prototype on a local modelx branch, reviewed. It does most of the memory work for trials | read |
| K-5 | PC7 direct typed calls | see I-3 | exists unadopted | read |

### S. Solver architecture

| # | Question | Evidence | Result | Mark |
|---|---|---|---|---|
| S-1 | Interface of the LP engine | (c) below | HiGHS hard-wired (`mandate/lp.py:11` `import highspy`) | read |
| S-2 | Releasing the interpreter lock | `experiments/x-opt3/REPORT.md` §3; D-M0 X-OPT4 | HiGHS on 4 threads 3.96x. OR-Tools and pyscipopt re-take the lock | read |
| S-3 | Determinism | `mandate/lp.py:20-26` `DEFAULT_OPTIONS` (simplex, presolve off, threads 1, random_seed 0, tolerances 1e-9/1e-10); `experiments/x-opt3/REPORT.md` line 46 | HiGHS time 52–87 ms on the same LP with another row/column order; the lexicographic pass (`solve.py:199` `lex_pass`) orders the optimal face | read |
| S-4 | Numerical solves | (c) below; `experiments/x-sba/REPORT.md` (solverlib origin); `experiments/x-prem/REPORT.md` | Brent with certified bracket and certified bisection from X-SBA; checked on premium calibration in X-PREM | read |

---

## (b) Check of every "exists" claim in §1a

| §1a area | Claim (exists) | Where it is | Verdict | Mark |
|---|---|---|---|---|
| Assets | Fixed bonds and floating-rate notes | `core/model/universe.py:58` `bond`, `:68` `frn`; leg kernel `assetlib/legkern.py:204` `leg_value_risk` | true | read |
| Assets | ABS tranches from loan-level deals through the supplier contract | `abs3/REPORT.md` Verdict; `core/model/cells_supplier.py`; `assetlib/flowbook.py:267` | true. The core's own `cells_supplier.py` is a toy amortising pool; the loan-level deals are ABS-3's (`abs3/abslib`, `abs3/absmodel`), merged into the core contract | read |
| Assets | Instruments bought during a run; credit cost as haircuts by rating and holding period | `cells_run.py:167` `cohort(d)`; `almcore/portfoliolib/haircuts.py:32` `HaircutRule`, `:71` `Haircuts`; `cells_run.py:302` `haircut_rates` | true | read |
| Derivatives | IRS, cross-currency swaps, FX forwards, packages | `universe.py:75` `irs`, `:86` `xccy`, `:96` `fxfwd`, `:104` `hedged_eur_bond`, `:114` `fx_hedged_bond`, `:121` `asset_swap` | true | read |
| Collateral | Cash variation margin per netting set, fully collateralised, monthly, in the agreement's currency | `cells_run.py:353` `coll(t)`, `:361` `vm`, `:371` `vm_pre`; `portfoliolib/csa.py:72` `vm_by_netting`, `:77` `coll_matrix` | true | read |
| Collateral | Stress buffer for margin | `portfoliolib/buffers.py:36` `bracket`, `:48` `buffer`; `csa.py:86` `buffer`; `cells_run.py:1050` `buffer`, `:1062` `buffer_on`, `:1011` `stress_dmtm` | true | read |
| Collateral | Threshold and MTA only reserved | `portfoliolib/csa.py:29-30` (`threshold`, `mta` "# reserved") | true as stated (new). Also reserved, which §1a does not list: `eligible`, `haircuts`, `settlement_lag_days`, `reuse` (`csa.py:31-34`) | read |
| Cash | Multi-currency cash, interest, FX conversion, floor, shortfall flag | `cells_run.py:881` `cash(t)` (by currency), `:334` `cash_pre` (accrual `P.acc`), `portfoliolib/__init__.py:301` `fx_convert`, `cells_run.py:862` `sweep`, `:1188` `cash_floor`, `:888` `shortfall` | true | read |
| Portfolio | Funding sale pro rata and by priority | `portfoliolib/__init__.py:195` `funding_sale(mode='priority'\|'pro_rata')`; `strategy.py:128` `Strategy.fund` | true | read |
| Portfolio | Reinvestment to target proportions | `cells_run.py:681` `reinvest`, `:535` `saa`; `saa.py:128` `reinvest_plan` | **partly**. Reinvestment exists, but the target proportions are the SAA weights **measured after the latest decision** (`saa(dm)`), not proportions given as data; and only when the strategy parameter `between='reinvest'` is set (default `'fund'`, `core/model/build.py:77`). A policy that reinvests to stated targets is new | read |
| Portfolio | Cash floor; haircut schedules; costs | `cells_run.py:1188` `cash_floor`; `haircuts.py`; `strategy.py:98` `half_spreads`, `build.py:59` costs | true | read |
| Portfolio | Fixed-proportions rebalancing at decision dates | `strategy.py:263` `IMPLEMENTATIONS` | §1a lists it as built in the skeleton, not as existing. It does **not** exist (no such strategy) | read |
| Portfolio | Starting from a scaled opening position | `portfoliolib/spec.py:40` `Scaled`, `:17` `Position`, `:50` `FromRun`; `cells_run.py:69` `opening()` | true | read |
| Portfolio | Issuer, rating and sector limits and allocation buckets "as run data (exist: `portfoliolib/saa.py`)" | `mandate/xmandate.py:39` `Limit`; `strategy.py:173` `limits_by_name`; `saa.py:32` `bucket_keys`, `:112` `limit_caps`; `cells_run.py:748` `holdings_by_label`, `:768` `limit_breaches` | **partly**. They exist, but: (1) limits are a **strategy parameter** (`StrategySpec(params=(('limits', …),))`, `bench/w1_build.py:22-23`), not `RunSpec` data; (2) the `Limit` type is in `mandate/xmandate.py`, not `saa.py`. `saa.py` holds buckets, weights, caps and the reinvestment plan; (3) buckets are strategy parameters `saa_edges`, `saa_attrs` (`cells_run.py:529-532`). Moving them to run data is a change | read |
| Portfolio | Merging of lots bought at different dates (exists) | `portfoliolib/spec.py:60` `MergePolicy`; `cells_run.py:238` `merge_ids`, `:253` `merged`; `portfoliolib/__init__.py:312` `merge_candidates`; `assetlib.merge` | true, with a limit §1a does not state: **leg books only**. Supplied rows (flow books, e.g. ABS) are never merged (`cells_run.py:246` `keep = {d … kind != 'legs'}`). The `RunSpec` default is `MergePolicy(threshold=12)` (`spec.py:100`); W1 runs 0–2 turn it off | read |
| Portfolio | "All monthly identities on one stacked book" | `cells_run.py:343` `mtm` loops per cohort; `qty(t)` is a dict by cohort | listed as built in the skeleton, so not claimed to exist. Today every identity is per cohort | read |
| Optimiser | "Linear problems (exists, to be brought into the core)" | `core/almcore/mandate/` (lp, solve, session, expr, xmandate…); `experiments/x-opt5/almopt/pulp.py` | **corrected**. The LP **engine is already in the core** (`almcore/mandate`, X-OPT4's `almopt`; docstrings say "almopt.lp", "almopt.solve"). What is not in the core is the **PuLP-syntax layer** (`experiments/x-opt5/almopt/pulp.py`, 1,471 lines, 2d50a1bc / 8877a1a0); no core file imports it (`grep -r pulp core` finds nothing). "To be brought into the core" applies to the syntax layer only | read |
| Bermuda | A run from a scaled opening position | `spec.py:40` `Scaled`; `frameworks/bermuda/model.py:39` `trial_spec` | true | read |
| Bermuda | Data shared by all runs on a path | `cells_path.py` (`Path[s]`: `ctx`, `acc`, `fxv`, `pool_struck` :61, `opening_val`, `liab_payment`) | true | read |
| Bermuda | Repeated runs with different starting assets | `core/model/build.py:568` `derive_run`; `frameworks/bermuda/model.py:142` `sba_trial` | true | read |
| Bermuda | Haircut schedules as run data | `spec.py:101` `RunSpec.haircuts`; `frameworks/bermuda/assumptions.py:68` `dd_haircuts` | true. Haircuts are run data, unlike limits | read |
| Bermuda | Generic search for the least starting assets that never borrow | `solverlib/core.py:157` `least_feasible`; `frameworks/bermuda/solve.py:105` `funding_solve` | **partly**. `least_feasible` is generic. The search Bermuda uses (`funding_solve`: secant bracket, Brent, certification, monotonicity check, trial cache) is in the framework, not the core | read |
| Bermuda | A maximum over paths | `frameworks/bermuda/run.py:104` `bel_table` → `almcore/aggregate.py:42` `reduce(…, 'max')` | true: `reduce` is generic (core); the over-paths driver (`solve_paths`, `solve_processes`) is in the framework | read |

Corrections the plan should take:
1. The LP engine is in the core. Only the PuLP syntax layer is outside it.
2. Limits and buckets are strategy parameters, and `Limit` is defined in `mandate/xmandate.py`.
3. Reinvestment targets are the post-decision SAA weights, and reinvestment is off by default.
4. Merging covers leg books only.
5. The core holds the generic least-feasible search; the Bermuda driver is the framework's.
6. More CSA fields are reserved than §1a lists.

---

## (c) Solver inventory

### S-opt: optimisation (`core/almcore/mandate/`, X-OPT4's engine)

| File | Lines | What it offers (function, line) | Mark |
|---|---|---|---|
| `lp.py` | 395 | `compile_model(m, active, cache, keep_structure)` :255. It turns a Model into an `LP`, :40, with:<br>• every row and column named (`row_name` :63, `col_name` :68, `group_rows` :72);<br>• one CSC matrix (`csc` :286);<br>• a structure cache, `Structure` :133, so a recompile with the same pattern is one `bincount`.<br>HiGHS calls: `new_highs` :325, `pass_model` :335, `run` :345, `highs_run(cost, lb, ub, rlo, rhi, A, options, keep, basis)` :360, `lp_run` :389.<br>`DEFAULT_OPTIONS` :25: dual simplex, presolve off, 1 thread, seed 0, primal tolerance 1e-9, dual tolerance 1e-10.<br>**HiGHS is imported directly** (:11); there is no back-end abstraction. | read |
| `solve.py` | 690 | `solve_model(m, method='lp'\|'round', pricing, options, warm)` :123 returns a `Solution` :23 with:<br>• values by block;<br>• objective by named term;<br>• `binding()` :72 with duals;<br>• `soft_use()` :89;<br>• `relaxation()` :105 (status 'relaxed': least weighted relaxation, `_elastic` :502, `relax` :633);<br>• `tiers()` :110 (goal tiers, `solve_tiers` :457);<br>• `report()` :113.<br>Other functions:<br>• `unbounded_columns` :428 (status 'unbounded');<br>• `lex_pass` :199 (lexicographic tie-break on the optimal face);<br>• `check_plan(m, values)` :679 (evaluate any plan against the rows; `Check` :649). | read |
| `session.py` | 300 | `Session(build, mode='cold'\|'reuse'\|'warm')` :148, `.solve(data, …)` :166. Data are never kept; the structure and the HiGHS instance are.<br>• The basis is kept and carried **by label** when the structure changes (`basis_by_label` :136, `carry` :106).<br>• Per the docstring: cold is bit-equal to `m.solve()`; warm matches cold to about 1e-9. | read |
| `expr.py` | 854 | Labelled linear expressions over blocks. The label rules are in the docstring: rows match by label; data must cover every label it meets; plain arrays only on an `Index` in its own order; instrument spaces stack. Classes: `Block` :184, `Term` :199, `Part` :342, `Expr` :495, `Attr` :33. Linear only: `NonLinearError` (`errors.py`). | read |
| `text.py` | 150 | `show(m, name)` :51, `to_lp(m)` :81 (LP-format text), `report(sol)` :119. | read |
| `xmandate.py` | 812 | The X-OPT mandate in the layer:<br>• `Params` :59 and `Limit` :39;<br>• `decision_data` :121;<br>• `standard_variables` :394;<br>• rules `r_cash` :413, `r_keyrates` :420, `r_ladder` :427, `r_cash_floor` :440, `r_limits` :510, `r_fx_exposure` :515, …;<br>• `Decider` :703: holds the `Session`, warm unless reproducibility 'exact', :720-723.<br>The CORE-1 additions are listed in the docstring: margin rows per stress, liquidity floor, sale haircut, origin ids as identities. | read |
| others | — | `model.py` (the Model), `index.py`, `rules.py` (the rule decide), `policy.py` (`InnerLoop` :38, exported as `mandate.Decisions`: optimiser or rule per decision; `counts`), `pricing.py` (column pricing), `repair.py`, `state.py`, `errors.py` | read (names, `policy.py:40-70`) |
| PuLP layer (not in core) | 1,471 | `experiments/x-opt5/almopt/pulp.py` (2d50a1bc, merged c49d9b65; follow-up 8877a1a0/30f3c4f5):<br>• `LpProblem(Model)` :1074, `LpVariable` :137, `LpAffineExpression` :398, `LpConstraint` :613, `LpVarDict` :664;<br>• `lpSum` :772, `lpDot` :812, `lpMax` :841, `lpPiecewise` :848, `value` :856;<br>• `LpSolver`/`HiGHS` :89/:109, `getSolver` :121, `FixedElasticSubProblem` :1398.<br>It is a surface over the same engine; the solver classes are names, and HiGHS is the only one. | read |

What is missing for axis S, option S2 [inferred from the above]:
1. A standard form handed to an adapter. Today `compile_model` produces CSC arrays and names; that is close to a standard form, but it has no integrality and no Q.
2. A result record that does not depend on HiGHS. Today it is `HighsResult` (`lp.py:320`), and `fill` (:377) reads HiGHS objects.
3. Quadratic terms in `expr.py`.
4. Integrality.
5. A second adapter.

`Solution`'s reporting (`binding`, `relaxation`, `tiers`) already works on arrays and names and can stay above the protocol.

### S-num: numerical solves

| File | Lines | What it offers | Mark |
|---|---|---|---|
| `core/almcore/solverlib/core.py` | 201 | Results never raise; they carry a status (`Result` :27).<br>• `root(f, lo, hi, xtol, rtol, ftol, maxiter, flo, fhi)` :81: Brent with a sign-certified final bracket and jump detection (`_jump_tol` :73).<br>• `least_feasible(pred, lo, hi, xtol, rtol, maxiter, check_bracket)` :157: certified bisection on a monotone predicate.<br>• `root_affine(f, x0, x1, check, rtol, atol)` :189: two evaluations, with a check. | read |
| `core/frameworks/bermuda/solve.py` | 333 | `funding_solve(trial, b0, xtol, b_min, b_max, step, max_step, …)` :105: secant bracket search from a first guess, Brent narrowing, certification by `least_feasible`, a monotonicity check one step below, and a trial cache by b. Results are `TrialSummary` :46 and `FundingResult` :79. `scan(trial, grid)` :323. | read |
| `core/frameworks/bermuda/run.py` | — | `solve_paths` :31 (in-process); `solve_processes` :83 (worker processes, pinned CPUs); `bel_table` :104 (max over converged paths, binding path, status 'incomplete' when any path failed) | read |
| `core/almcore/aggregate.py` | — | `reduce(individual, name, how, blocks)` :42, `series` :31 | read |

Missing, as PLAN §6 S-num says, and confirmed by reading: maps over paths and trial values as a
core function (only the framework's `solve_paths`); parallel execution in the core; fixed-point
iteration (no function in `solverlib`). [read]

## Not done, limits

- I did not rerun any earlier experiment. Every result in (a) is that experiment's own number,
  except rows A-2, A-3, A-4, A-10 and A-11, which come from this work's runs.
- For `expr.py`, `text.py`, `xmandate.py` and the files under "others" I read the docstrings and
  function lists, not every body.
- Axis H does not exist in PLAN-M2 v7 §6: the axes run A–G, I, J, K, S. There is nothing to
  report for H.
