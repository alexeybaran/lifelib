# X16 Solver back-end protocol (axis S-opt)

| | |
|---|---|
| Plan reference | hypothesis H17, experiment X16, axis S (S-opt: S1–S4); feeds axis D (X4) |
| Worker, dates | C, 2026-12-08 |
| Branches and commits | lifelib `claude/lifelib-asset-alm-library-s3l80l`: protocol and adapters 8013c49, objective scaling and KKT check 819ff93, results this commit |
| State | RESULTS PENDING |

## Question

What is the interface between the problem layer (PuLP syntax over almopt's engine) and a
solver, and which of S1 (HiGHS hard-wired), S2 (neutral standard form + result record +
adapters), S3 (CVXPY's solver interface), S4 (solvers in subprocesses) should the libraries
use? Per adapter: build and solve time per decision at W1 size, protocol overhead, warm start
between decisions, the state a checkpoint must hold, determinism, behaviour on threads, status
and infeasibility reporting, and what happens to a mixed-integer quadratic problem.

## Pass condition (fixed before running)

From PLAN-M2 §8 H17 and §6 S:
1. Every problem class of the gap test (LP, QP, MILP, MIQP) is solved by at least one back end
   through the protocol (X4 does all seven problems).
2. Protocol overhead (adapter wall − solver's own time) under 5 % of solve time on the LP, for
   the adapter chosen.
3. Repeated solves of the same decision are bit-identical (chosen adapter).
4. A run can be checkpointed: the warm state is plain arrays, and a run resumed from a
   checkpoint in a fresh process gives the plans of the uninterrupted run (bit-equal).
5. An infeasible decision is reported with the names of conflicting rows, by every adapter
   used as a default (directly, or by the protocol's fall-back).

