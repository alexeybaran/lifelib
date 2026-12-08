# P0 worker A: progress

Worktree `/home/user/alm_build/m2-a`, branch `alm/m2-a`. Items A1, A2, A3 of PLAN-M2.md v7 §10.
Marks: **[ran]** = I ran it; **[read]** = I read the code or file cited; **[inferred]** = reasoned.

| Item | State | File |
|---|---|---|
| A1 prior evidence, §1a check, solver inventory | **done, passes** (every claim cites a location) | `PRIOR-EVIDENCE.md` |
| A2 X1 specification | **done** (items 1–9) | `X1-SPEC.md`; measurements in `RECORD.md`, `results/` |
| A3 capture of W1 runs 0 and 2 | **done, passes** (replay reproduces both runs from the capture) | `RECORD.md`, `capture/` (script, loader, manifest); data in `/root/alm_build/m2/capture/` |

## Log

Times are the machine clock, 2026-12-08. The first version of this log had two wrong times:
20:50 and 20:55, for steps that came before 20:45. They are corrected here to "before 20:45".

- Before 20:45: read PLAN-M2 v7, CRITIQUE-M2-plan-v6, perf/REPORT.md, cells_run.py, replay.py
  and almcore_path.py. [read]
  - The core tree of this worktree equals the tree the build `/root/alm_build/core1` was made
    from. `git diff f7f104a5 HEAD -- devnotes/alm/core` is empty, and `core1/pkg/SOURCE.txt` is
    `/home/user/alm_build/integ/devnotes/alm/core`. [ran]
  - It also equals the tree of the perf build (perf-attrib 2f6af711). [ran]
- Before 20:45, probe:
  - The compiled W1 loads in 2.1 s. [ran]
  - `MarketContext` does not pickle (Cython `__cinit__`). Books, the scenario path, fixings,
    set info, the CSA table, plans and unit values do. [ran]
  - So the capture stores the context's ingredients and rebuilds contexts with
    `marketlib.make_context`. The rebuild is checked bit-equal.
- 20:45 run 0 captured (22 s). The first attempt failed on `acc(-1)`; fixed. [ran]
- 20:46 run 2 captured (19 s). The first attempt failed: the LP plan's diagnostics carry a HiGHS
  basis that does not pickle. I replaced it by its type name and recorded that in the
  manifest. [ran]
  - Finding: the solver's warm state is carry, held on the strategy object outside Cells.
- 20:48 `check.py`: Milestone I's replay rebuilds both runs from the files. [ran]
  - Cash 2.9e-12 of balance, worst month; units exact; collateral 3e-15.
  - Coordinator's machine rules received; logs moved to `/root/alm_build/m2/a/`.
- 20:49 A3 committed (9f5579b5).
- 20:50 timing under `quiet-run`, one locked command per run: `measure_monthly_floor.py 0`
  and `2`. [ran]
  - Run 0: floor 1.36 s; valuation alone 1.04 s.
  - Run 2: 0.95 s; valuation alone 0.66 s.
- 20:51 `monthly_loop_components.py`: Milestone I's monthly loop is 2.72 s (run 0) and 2.39 s
  (run 2), so the 3x target is 0.91 / 0.80 s. Run 0's target is below its floor.
- Coordinator's record format received. Wrote `RECORD.md` (A3, template layout) and committed
  it with the measurements: a86ad8c2.
- A1: wrote `PRIOR-EVIDENCE.md` and committed it: 54af54a3. [read]
  - Corrections to §1a:
    - the LP engine is already in the core; only the PuLP layer is outside it;
    - limits and buckets are strategy parameters;
    - reinvestment targets are post-decision SAA weights, and reinvestment is off by default;
    - merging covers leg books only;
    - the Bermuda search driver is the framework's.
- A2: one more locked measurement, `measure_reduce_cost.py`. Reductions at W1 size cost
  0.006 s (portfolio), 0.034 s (class) and 0.12 s (all levels) per 600 months. Load 0.92. [ran]
- Wrote `X1-SPEC.md` (items 1–9). [read, inferred as marked]
  - The carry includes the solver state.
  - The month order follows the code, not the docstring: the sweep comes after VM.
  - The 3x rule should be restated on the non-kernel part (option b).
  - Run 2's warm-chained LP cannot meet 1e-12 in strategy mode.
  - Proposed thresholds: H3 10 % / 0.10 s; H5 ≥ 15 % at ≤ 150 MB per worker; H6 ≤ 10 ms LP
    build, ≤ 2x for QP/MIP.
  - The R1 budget is about 3.5 s.
  - Added row A-13 to PRIOR-EVIDENCE: per-path opening-book tables (A3) already exist.
