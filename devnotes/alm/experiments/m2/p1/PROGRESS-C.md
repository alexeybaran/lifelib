# P1 worker C: optimiser and solver architecture (X16, X4, X10, X12)

Updated: 2026-12-09. State: **all four experiments done and recorded; orchestrator's plan-v9
additions done.** Nothing running.

## Where things are

- Code: `devnotes/alm/m2opt/`
  - `protocol.py` — StandardForm, SolverResult, WarmStart (native basis, arrays on demand),
    capabilities, routing (`route(sf, 'auto')`: LP→HiGHS, QP→Clarabel, MILP/MIQP→SCIP), input
    check, objective scaling for QP, solution verification (`kkt`).
  - `backends/` — HiGHS, Clarabel, OSQP, SCIP, CVXPY route (S3), subprocess route (S4).
  - `pulp.py` — X-OPT5's PuLP layer + `lpSumSquares`; `prob.solve(backend=...)`; `explain`.
  - `problems.py` — the seven gap-test problems + P5i; `data.py` — synthetic W1-size data.
  - `decision.py` — entry for real decisions: `solve_lp(compiled_lp)` or `decide(arrays...)`;
    example `python -m m2opt.decision`.
  - `numsolve.py` — `least_feasible`, `max_least_feasible`, `fixed_point` (stop on error in x).
  - `requirements.txt` — exact package versions (CPython 3.13.18).
- Records: `x16/RECORD.md`, `x04/RECORD.md`, `x10/RECORD.md`, `x12/RECORD.md`; raw results in
  each `results/`; 5-process timing harness `x16/timing_mp.py`.
- Environment: `python3.13 -m venv venv && venv/bin/pip install -r devnotes/alm/m2opt/requirements.txt`.

## Done

| Item | Verdict | Deciding numbers |
|---|---|---|
| X16 protocol | pass with one condition | overhead a tie with S1 over 5 processes; one process 4.5 % without / 8.1 % with verification; checkpoint 6,993 B, resume bit-equal, cold restart 6.8e-8 off; warm 155 vs 312 ms per 8 decisions; infeasibility names uniform; MIQP routed, not solved in 120 s |
| X4 gap test | pass on expressiveness and correctness; build threshold missed by 0.25 ms on P2 | builds 4.3–10.25 ms (min of 5 processes); all objectives equal to CVXPY's (≤ 7e-15) except P5 where CVXPY's solve is short by 1.8e-4; P6 3 s SCIP / 30 s HiGHS |
| X10 search (S-num) | pass with limits (stand-in) | N2 6.9 vs 9.8 (framework) vs 26 (bisection) trials; max over paths 24.5 vs 62; at 1e-6 noise answers 4.8e-7 off |
| X12 fixed point (S-num) | pass after stop-rule fix (stand-in) | Anderson 3–32 runs; with the error rule every converged solve within 1e-7 |
| Plan v9 additions | done | stop-rule fix run; noise 1e-6; requirements file; X16 record framing; 5-process timings; decision entry |

## Open questions / for the orchestrator

1. **Label conflict** resolved by plan v9 (folders kept; assembly styles elsewhere).
2. P2 build 10.25 ms against 10 ms: accept (2.5 %), or build the "position" helper and per-path
   tables and re-measure.
3. Inner loops of a Bermuda-type solve at 1e-7 need the optimiser's exact mode (X10 at 1e-6).
4. Integer strategies at every decision: SCIP default for MILP (3 s) but it holds the
   interpreter lock (processes, not threads); MIQP not practical at W1 size with free solvers.
5. To re-check on the real model (orchestrator's machine): 49 captured decisions through
   `m2opt.decision.solve_lp`; N2 on the real trial sequence; the real credited-rate map's
   contraction.
