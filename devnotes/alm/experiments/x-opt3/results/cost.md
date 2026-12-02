## almopt: lines, complexity, coverage

| module | lines | code lines | functions | mean CC | max CC | CC > 10 | covered by X-OPT2 tests |
|---|---:|---:|---:|---:|---:|---|---:|
| __init__.py | 11 | 2 | 0 | 0.0 | 0 |  | 100% |
| decision.py | 98 | 69 | 14 | 1.9 | 12 | holdings 12 | 98% |
| expr.py | 840 | 635 | 144 | 3.4 | 18 | Expr.sum 18, sum 18, _align 14 | 79% |
| fastev.py | 107 | 79 | 11 | 1.2 | 2 |  | 96% |
| kernel.py | 214 | 179 | 4 | 10.2 | 16 | legs_terms 16, legs_flows 14 | 93% |
| lp.py | 629 | 518 | 52 | 4.1 | 29 | compile_model 29, column_generation 21, highs_run 12 | 91% |
| pool.py | 246 | 207 | 8 | 2.9 | 9 |  | 99% |
| repair.py | 94 | 82 | 1 | 24.0 | 24 | round_and_repair 24 | 68% |
| rules.py | 404 | 324 | 16 | 7.0 | 56 | decide 56 | 87% |
| state.py | 66 | 47 | 6 | 1.2 | 2 |  | 100% |
| tradeplan.py | 71 | 48 | 5 | 1.4 | 2 |  | 79% |
| xmandate.py | 435 | 345 | 30 | 3.1 | 15 | decision_data 15 | 94% |

| category | code lines |
|---|---:|
| (a) algebra and matrix assembly | 793 |
| (a') column pricing over the terms | 133 |
| (b) solver interface, reporting, infeasibility | 202 |
| (c) round-and-repair | 82 |
| (d) rules and plan checker | 351 |
| (e) mandate-specific (any option needs it) | 509 |
| decision kernel (pool evaluation; not part of the layer) | 465 |

## The minimal layer and each candidate's mandate code (code lines)

| file | code lines | functions | mean CC | max CC |
|---|---:|---:|---:|---:|
| minlayer/mini.py | 248 | 59 | 3.6 | 14 |
| cands/almopt_m.py | 53 | 7 | 1.7 | 3 |
| cands/cvxpy_m.py | 117 | 8 | 4.0 | 13 |
| cands/highs_lowlevel_m.py | 54 | 7 | 1.7 | 4 |
| cands/highspy_m.py | 82 | 3 | 4.3 | 8 |
| cands/linopy_m.py | 124 | 5 | 3.8 | 7 |
| cands/mathopt_m.py | 84 | 7 | 4.4 | 12 |
| cands/matrices.py | 101 | 1 | 18.0 | 18 |
| cands/mini_m.py | 64 | 4 | 2.2 | 6 |
| cands/mip_m.py | 55 | 5 | 3.8 | 12 |
| cands/ortools_mb_m.py | 59 | 5 | 4.2 | 12 |
| cands/poi_m.py | 94 | 6 | 6.0 | 20 |
| cands/pulp_m.py | 82 | 4 | 8.8 | 25 |
| cands/pyomo_m.py | 108 | 8 | 3.2 | 5 |
| cands/rowwise.py | 58 | 1 | 12.0 | 12 |
| cands/scipy_m.py | 45 | 5 | 2.6 | 7 |
