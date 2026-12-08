# P1 worker C: optimiser and solver architecture (X16, X4, X10, X12)

Updated: 2026-12-08 (kept current after each step).

## Where things are

- Code: `devnotes/alm/m2opt/` — protocol (`protocol.py`), adapters (`backends/`: HiGHS, Clarabel,
  OSQP, SCIP, CVXPY route S3, subprocess route S4), the quadratic word of the PuLP layer
  (`pulp.py`: `lpSumSquares`, `prob.solve(backend=...)`), synthetic W1-size data (`data.py`),
  the seven gap-test problems (`problems.py`). It imports X-OPT5's `almopt` unchanged.
- Records: `x16/`, `x04/`, `x10/`, `x12/` next to this file.
- Environment: venv at `/tmp/claude-0/s/475904957504/scratchpad/venv` (not durable); recreate with
  `python3 -m venv venv && venv/bin/pip install numpy==2.5.5 scipy==1.18.1 highspy==1.16.1
  clarabel==0.11.1 osqp==1.1.3 PySCIPOpt==6.3.0 cvxpy==1.9.4 PuLP==4.3.1 pytest` (Python 3.13.18).

## Done

- Read: plan §0, 1a, 6 (C, D, G, S), 7, 8, 9, 14, 15; X1-SPEC §9 (protocol proposal); PRIOR-EVIDENCE
  optimiser rows; D-M0 X-OPT3/4/5.
- m2opt skeleton: protocol, six adapters, quadratic word; first agreement check on a toy QP
  (HiGHS, Clarabel, OSQP, CVXPY agree to 1e-9 on the objective; SCIP to 3e-7, x to 3e-4).

- X10 (as dispatched: least-feasible search, N1–N3) — `x10/RECORD.md`: N2 chosen; N3 a setting.
- X12 (as dispatched: fixed points, interface) — `x12/RECORD.md`: Anderson default; the stop
  rule must bound the error in x, not the residual (fix proposed, not run).

## Running

- X16 measurements (`x16/bench_x16.py`, parts a b c e f d in that order, logs in
  `x16/results/log_*.txt`).

## Next

X16 record → X4 run (`x04/bench_x04.py`, all problems + threads) and record → final message.

## Open questions / conflicts found

1. **Label conflict.** The dispatch calls X10 and X12 "hard assemblies / numerical solve library
   (axis G, S-num, N1–N3)". PLAN-M2 §8 defines X10 as fixed-proportions rebalancing (H7) and X12
   as assembly styles with three workers (H8); S-num is assigned to P2 within X8/X14 (§6 S).
   Decision taken here: the `x10/` and `x12/` folders hold the S-num work the dispatch describes
   (x10: least-feasible scalar search N1–N3; x12: fixed point and the user interface), each record
   stating the conflict. The plan's H7 (fixed proportions) is done by worker A2 (`p1/x06`); the
   plan's H8 (assembly styles, three workers) is **not** done by anyone yet and needs an owner.
