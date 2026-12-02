# X-OPT2 — a mandate modelling layer, the fastest decision, a rule that sells (REPORT)

Run alone on a 4-core Xeon @ 2.1 GHz (load 0.0–1.0), CPython 3.13.18, numpy 2.5.5, scipy
1.18.1, highspy 1.16.0, PuLP 4.3.1 (Rust core) and 2.9.0, linopy 0.10.1 / xarray 2026.9,
Cython 3.3.2, owner's modelx / modelx-cython (`9cbd034` / `9599e52`). Protocol: fresh process
per configuration, `taskset -c 0`, warm-up, median (and min) of 7 repeats unless stated; raw
JSONL in `results/raw/`, all tables in `results/summary.md`; `rerun.sh` reproduces the headline
numbers in 2 minutes, compile included (`results/rerun_20261202_030823/`: decisions within −8%
to +7% of the grid, portfolio runs within 6%, every parity check bit-equal). Instances are X-OPT's (two currencies, 5 key rates
each, 10 ladder buckets, 244–2,098 rows); 23 tests pass.

## What was built

| Piece | Where | lines |
|---|---|---:|
| Modelling layer: labelled index sets, variable blocks, lazy linear expressions (grouped sums, label alignment, stacking of index sets, `expand`), named/soft/ranged constraints, named objective terms, tie-break; compile to CSC; HiGHS; **column pricing over the expression terms**; warm start; binding rows and duals by name; elastic relaxation; plan checker; round-and-repair | `almopt/expr.py`, `lp.py`, `repair.py` | 1,350 |
| The X-OPT mandate in the layer (data + small functions, overridable by name), decision data from arrays, TradePlan | `almopt/xmandate.py` | 360 |
| Compiled decision kernel (Cython pure-Python mode): legs from **terms** (no flow table) or flows, packages, one pass per flow; term pools generated vectorised; cohorts materialised for bought rows only | `almopt/kernel.py`, `fastev.py`, `pool.py`, `decision.py` | 590 |
| Inner rule that sells; checker on the LP's rows | `almopt/rules.py` | 360 |
| PuLP, linopy, highspy versions of the same mandate | `compare/` | 270 |
| Portfolio (live modelx, export, modelx-cython), replay, benchmarks, tests | `portfolio/`, `bench/`, `tests/` | 1,400 |

The layer reproduces X-OPT's hand-assembled LP **exactly** (same rows, columns and non-zeros;
objective to 1e-13; identical purchases; round-and-repair identical) at 1k/1k to 10k/10k.

## A. Modelling layers compared (same mandate, grouped sells; ms, median)

| Held / pool | own layer build + solve | highspy | linopy | PuLP 4.3 | PuLP 2.9 |
|---|---:|---:|---:|---:|---:|
| 1,000 / 1,000 | 4.4 + 5.1 = **9.4** | 109 + 7 = 116 | 520 + 172 = 700 | 126 + 19 = 145 | 200 + 31 = 232 |
| 5,000 / 1,000 | 6.3 + 6.0 = **12.5** | 340 + 9 = 348 | 521 + 183 = 707 | 417 + 21 = 438 | 575 + 35 = 611 |
| 5,000 / 10,000 | 16.9 + 57.3 = **74** | 950 + 68 = 1,021 | 534 + 380 = 923 | 831 + 201 = 1,035 | 1,481 + 280 = 1,755 |
| 10,000 / 10,000 | 18.9 + 50.5 = **70** | 1,282 + 63 = 1,345 | 544 + 388 = 935 | 1,193 + 200 = 1,382 | 1,990 + 262 = 2,257 |
| model memory (10k/10k) | 17 MB | 27 MB | 139 MB | 44 MB | 40 MB |
| duals by name | `kr[EUR,10y]`, `limit.issuer[74]` | names the user built (`kr_7`) | coordinate index (`kr[7]`) | names the user built | **none** (its HiGHS API) |
| user lines (whole mandate) | 91 (incl. generic limit rule, both sell granularities) | 61 | 68 | 59 | 59 |

All five give the same optimum (|Δ| ≤ 5e-13). "Solve" is the full LP here (the layer's pricing
is in B) and, for linopy/PuLP, includes their hand-over to HiGHS (linopy 0.38 s at 10k). The same three constraints:

```python
# own layer
m.subject_to('kr', A.kr @ V.post == m.const(D.krk, D.L_kr), soft=p.kr_penalty, band=band)
m.subject_to('limit.issuer', (A.inv * V.post).sum(by='issuer').drop([0, 1]), lo=0, hi=0.03 * base)
m.subject_to('turnover', (A.absinv * V.traded).sum() <= p.turnover_max * base)
# PuLP (highspy alike, with h.addConstr) -- plus an 8-line post() helper over index subsets
for j in range(C * J):
    prob += post(h.kr[:, j], c.kr[:, j]) + under[j] - over[j] == L_kr[j], f'kr_{j}'
for k, lo, hi in zip(*limit_rows(R, issuer_limit)):
    e = post(h.inv, c.inv, np.nonzero(h.issuer == k)[0], np.nonzero(c.issuer == k)[0])
    prob += e <= hi, f'limit_issuer_{k}'; prob += e >= lo, f'limit_issuer_{k}_lo'
prob += lsum(c.absinv, buy) + lsum(h.absinv[hs] * w[hs], [sell[g] for g in h.grp[hs]]) <= tmax, 'turnover'
# linopy
m.add_constraints(post(h.kr, c.kr, 'krk') + under - over == xr.DataArray(L_kr, dims='krk'), name='kr')
e = (Cd(c.inv) * buy).groupby(Cd(c.issuer).rename('issuer')).sum().add(
    (Hd(h.inv) * d_held).groupby(Hd(h.issuer).rename('issuer')).sum(), join='outer')
m.add_constraints(e.sel(issuer=keys) + pre <= 0.03 * base, name='limit_issuer')
m.add_constraints((Cd(c.absinv) * buy).sum() + (Hd(h.absinv) * sold).sum() <= tmax, name='turnover')
```

**Recommendation: keep the own layer; adopt none of the libraries.** It is 25–70× faster to
build than any of them, has no dependency beyond numpy/scipy/highspy, names every row by its
business labels, and is what makes pricing without assembly possible (below). linopy is the
only vectorised alternative, but costs xarray/pandas, 0.5–0.9 s and 130–300 MB per decision,
and its default ("legacy") semantics **silently aligned two issuer groupings by position** when
their sizes matched — issuer 9's sales landed in issuer 7's limit (`join='outer'` fixes it).
PuLP 4's Rust core costs ~1.5 µs per term: 0.15 s at 1,000/1,000, 1.4 s at 10,000/10,000;
acceptable only for a few decisions (an outer valuation-date decision with ≤ ~1,000 held and
candidates), never inside projections (50 decisions × paths). Classic PuLP is 1.6× slower and
returns no duals through HiGHS.

## B. Best decision time (ms per decision, median; compiled kernel, grouped sells, pricing 300)

| Held / pool | pool eval | state | layer (data/model/compile/extract) | solve | apply | **total** | X-OPT |
|---|---:|---:|---|---:|---:|---:|---:|
| 1,000 / 1,000 | 0.3 | 1.0 | 5.3 (0.6/2.9/1.3/0.3) | 5.7 | 0.4 | **13.1** | 21.4 |
| 5,000 / 1,000 | 0.4 | 5.0 | 9.3 | 7.7 | 0.5 | **23.3** | 44.5 |
| 5,000 / 10,000 | 3.9 | 5.2 | 14.8 | 20.5 | 0.5 | **45.6** | 103.8 |
| 10,000 / 10,000 | 3.6 | 10.8 | 18.6 (3.0/11.5/2.7/0.8) | 20.0 | 0.5 | **53.5** | 134.4 |
| 10,000 / 100,000 | 31.0 | 7.1 | 87.1 | 90.9 | 0.9 | **220** | – |
| 10,000 / 100,000, full LP | 28.4 | 7.0 | 223 | 2,433 | 0.8 | 2,701 | – |
| 10,000 / 10,000, per-unit sells (full LP) | 2.8 | 6.9 | 40.6 | 103.6 | 0.6 | 155 | 251.7 |

Pool terms are prepared per path ahead (0.003 s at 10k, 0.04 s at 100k; not in the totals).
What did it: the term kernel (pool 10k: 45 → 3.6 ms; ~10 ns per flow), and pricing **from the
expression terms** — compile 13 → 2.7 ms at 10k, 166 → 17 ms at 100k, because columns that never
price in are never assembled. Pricing a per-unit sell block makes the restricted start
infeasible (sales are needed for cash); the layer then solves the full LP (Farkas pricing not built).

**What is left, and what removes it** (10k/10k: solve 20, layer 19, state 11, pool 4 ms):

| Lever | Measured | Use |
|---|---|---|
| HiGHS options | dual simplex default is best: devex 57, Dantzig 63, primal 54 / 825 (full LP), presolve 57 / 342, IPM 188 / 1,334 ms | keep default |
| Basis reuse, same pool and book, another scenario (targets × 1.001–1.05) | full LP 55 → 12–20 ms; with pricing: decision 35–43 → 20–26 ms, solve 18–27 → 3–9 ms; same plan to 1e-11 | inner projections at one node; plans equal to 1e-11, not bit-equal |
| Parallel decisions (8 scenarios) | 4 processes 3.0× (433 → 146 ms) **only with single-threaded BLAS** (default OpenBLAS threads: 4 processes slower than serial); threads ≤ 1.3× (the layer holds the GIL; HiGHS itself releases it: 2.9×) | processes per path |
| Pool pre-screening on terms (100k; best K per currency × tenor × rating × kind, ahead per path) | K = 20: 3,314 kept, 56 ms, loss 0.0007 bp; K = 100: 12,274, 73 ms, no loss; exact 244 ms | heuristic; pricing stays exact |
| Remaining layer cost | O(rows × attributes) products (kr, ladder) ≈ 60% of it | a compiled expression compiler |

## C. The inner rule that sells

Predetermined and deterministic (`almopt/rules.py`): cash targets; **rebalancing sales** of
limit excesses and of key-rate overshoots beyond the band (pro rata, nearest-maturity holdings);
**shortfall sales** by fixed priority (government, rating, shortest maturity) or pro rata;
purchases by key-rate ladder; FX hedge; swap overlay capped by notional, net margin buffer
and ladder. Checked on the LP's named rows (5,000 held, 10,000 candidates):

| Method | ms | objective | KR gap left (% of liab.) | rows violated | traded |
|---|---:|---:|---:|---|---:|
| LP, grouped sells, pricing | 38.5 | −17.35 | 0 | none | 25.0% |
| rule, priority or pro rata, rebalancing | 6.6 | −10.98 | 1.6% | 2 (`kr[EUR,5y]`, `kr[EUR,10y]`) | 11.1% |
| rule, no rebalancing (buy-only, as X-OPT) | 5.4 | −13.38 | 8.0% | 7 (kr 5, fxexp, sector) | 0.5% |
| 10,000 / 10,000: rule with rebalancing | 9.0 | −12.53 | 0.02% | none | 15.3% |
| 0.2% cash, no rebalancing: priority / pro rata | 5.9 / 6.1 | −16.62 / −14.39 | 29.5% / 10.9% | 8 / 5 | 2.3% |

R1 ¶28(34): (a) sales only for shortfalls or rebalancing — yes; (b) sales to keep allocation
within limits and duration (key-rate) bands — yes; (d) no rolled-forward negative cash, (e) no
borrowing — the checker confirms cash rows and floors hold; (g) unsellable holdings never sold
— yes (tested); LLSBA codes "1" (priority) and "P" (pro rata) — yes, "O" is the LP. Not built:
(c) default/downgrade haircuts on sale proceeds (needs the haircut mechanism of the core).

## D. The 600-month portfolio (50 decisions, live modelx)

| Held / pool | method | wall s | decisions s | X-OPT wall / decisions | id cash / value | replay cash rel. | peak RSS |
|---|---|---:|---:|---|---|---:|---:|
| 5,000 / 1,000 | LP | 3.10 | 0.97 | 2.89 / 1.38 | 5e-13 / 5e-12 | 1e-15 | 205 MB |
| 5,000 / 10,000 | LP | 4.08 | 1.95 | 5.38 / 3.93 | 9e-13 / 4e-12 | 3e-16 | 299 MB |
| 10,000 / 10,000 | LP | 5.10 | 2.09 | 6.47 / 4.44 | 9e-13 / 1e-11 | 3e-15 | 370 MB |
| 10,000 / 100,000 | LP (terms per decision) | 13.8 | 10.9 | – | 9e-13 / 1e-11 | 2e-15 | 790 MB |
| 5,000 / 10,000 | rule (priority = pro rata) | 1.63 | 0.89 | 1.76 / 0.82 (1k pool) | 2e-12 / 7e-12 | 1e-13 | 261 MB |

Units exact everywhere; no stray books, evaluations or candidate sets survive. The rule keeps
enough cash that no funding sales occur between decisions (LP: ~160 months). The monthly
recursion outside decisions (2.1–3.0 s) is now the larger half of a run. **Runtimes**: live
1.97 / exported 1.72 / compiled 1.68 s (1k/1k) and 4.11 / 3.75 / 3.91 s (5k/10k); closing cash,
units and all 50 plans **bit-equal** across the three; compiling took 42 s.

## Not built

Farkas pricing (pricing an infeasible start); a compiled expression compiler; basis reuse across
dates (columns change); sale-proceeds haircuts; the rule's "O" code as a sales-only LP; MILP;
multiple paths in the portfolio run; compiling at 100k.

## Open questions for the owner

1. Adopt the own layer as the mandate API (recommended), with PuLP/linopy kept only as test oracles?
2. 100k pools: exact pricing (220 ms) or a term pre-screen (56 ms, ~0.001 bp)?
3. Should warm-started decisions be allowed where plans then equal cold ones only to 1e-11?
4. The rule's rebalancing turns over 11–15% a year (pro-rata baskets of thousands of
   positions): acceptable, or rebalance by priority (fewer, larger sales)?
5. Carry objective: the LP still uses the full 25% turnover; horizon carry or a turnover penalty?
