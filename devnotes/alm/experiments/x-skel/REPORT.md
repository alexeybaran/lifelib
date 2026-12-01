# X-SKEL report — walking skeleton (fixed bonds + MYGA_US_SEC liabilities, baseline branches)

*Returned by the experiment agent and saved by the orchestrator (the agent could not write this
file itself). Numbers are the agent's; the orchestrator's quiet-machine re-run is recorded
separately in the decision records.*

The skeleton runs end to end in live, exported and compiled modelx. In every run the accounting
identities hold to <= 5e-16 of the balance and an independent trade replay reproduces closing
cash and units. **H4 holds**: compiling the portfolio Cell layer cuts recursion time by only
1.02-1.03x. **H10 is met for assets + portfolio** (about 3.3 s against 5 s), but liabilities
alone would take about 584 s at W1 size.

"Locked" = taken under `quiet-run` (or the same lock in-process): CPython 3.13, `taskset -c 0`,
one path (G2++ path 1), load 2.0-3.9. Everything else is provisional. `rerun.sh` reproduces
every headline number from the built artifacts in about 9 minutes. Raw JSON: `results/rerun/`
(locked), `results/provisional/`.

## Model

`skel/model.py` is a copy of `dv01_sec/model.py` adapted for the experiment (the library is not
edited). dv01_sec's `Data`, `ESG`, `Market[as_of, s, shock]`, `Actual[idx, s]` and
`Valuation[v, idx, s, shock]` are reused, with: a deterministic path `s = 0`; a Cell
`Market.df_curve(n)` returning the discount factors as one array; `Actual`'s collect declaration
extended to output `sum.net_cf[t]` for t < 495 and openings at all 42 close+1 months (dv01_sec
outputs only openings at 3 months); `Valuation.collect_history = True`.

| Space | Key Cells | Collaborators |
|---|---|---|
| `Strategy` (static) | rule parameters, `key_months()` | — |
| `Liabilities[s]` | `payment(t)` (positive = paid); `value(v, shock)` = `Valuation.collect(v, s, shock).sum.pv` (positive = obligation); `sensitivity(v, j)` = shocked - base; `expected_flows(v)` | static refs `Actual`, `Valuation` |
| `Assets[s]` (path only) | `opening_book()` (cohort 0), `opening_receipts()`, `curve(a, shock)`; uncached `candidates(d)`, `candidate_value(d)`, `candidate_risk(d)` | `Market` |
| `Portfolio[s]` (the run) | `cohort(d)` = `take(candidates(d), selection(d))`; `cohort_receipts`, `cohort_value`, `cohort_risk`; `qty(t)` as dict cohort -> units; `receipts`, `cash_before_trades`, `trades` (plan dict), `cash`, `sale`, `selection`; identity Cells `id_cash`, `id_units`, `id_value`, `id_parts` | Space formula returns `{'refs': {'ue': Assets[s], 'liab': Liabilities[s]}}` |

* Candidate pool: 135 bonds per decision date (15 tenors x 3 spreads x par / par-100bp / zero).
* Kernels: stateless NumPy on CSR books (`skel/kern.py`), self-timed.
* Month order: accrue cash at 1/P(t, t+1), bond receipts, liability payment, trades valued as
  of t+1, redemptions.
* Decision rule at closes 12d-1, d = 1..41: sell oldest first to the cash floor (1% of liability
  value); choose purchases from the pool by NNLS with a soft budget row to close the key-rate
  gap; rescale to spend the budget exactly; append only the selected rows as cohort d. Other
  months: sell only if cash < 0. A fully matured cohort leaves `qty`.
* Horizon 495 months (the shipped book's projection end), 41 decisions.

## Results (locked, seconds)

| Run | Policies | Bonds | Wall | Market | Liab. actual | Liab. valuation | Asset UE (pool / cohorts) | Strategy kernels | Cell layer | Peak RSS |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| compiled B | 14 | 200 | 2.24 | 0.84 | 0.03 | 1.21 | 0.12 (0.072 / 0.046) | 0.015 | 0.029 | 431 MB |
| compiled B | 14 | 5,000 | 3.12 | 0.90 | 0.03 | 1.43 | 0.68 (0.085 / 0.581) | 0.026 | 0.055 | 486 MB |
| compiled B | 1,050 | 5,000 | 62.8 | 0.82 | 1.05 | 60.2 | 0.68 | 0.022 | 0.044 | 425 MB |
| compiled A (dense `Market.rate`) | 14 | 200 | 3.32 | 1.87 | 0.04 | 1.23 | 0.12 | 0.017 | 0.034 | **2,142 MB** |
| exported | 14 | 200 | 51.3 | 1.84 | 0.28 | 49.0 | 0.13 | 0.017 | 0.038 | 470 MB |
| live (provisional) | 14 | 200 | 631 | 28.2 | 2.1 | 585 | 0.37 | 0.045 | 15.1* | 4.7 GB |

* Phases sum to wall time within 1%.
* (\*) 14.6 s of the live Cell layer is one spike in the opening month (a full GC over the
  4.7 GB heap is the likely cause; not verified). Live recursion repeats take 0.83 s.
* Liabilities, exported vs compiled, closes -1/11/23 x 13 curves: 6.95 s vs 0.21 s (33.5x,
  locked). Compiled costs 0.058 s per policy for the whole run.
* Parity: live and exported bit-identical; exported vs compiled: liability values bit-equal,
  payments within 6.3e-15 relative (compiled collect sums in C), market values within 2.2e-13,
  identical selections. Builds A and B bit-identical.
* Identities and replay, all runs, every month: cash, value, sum-of-parts to <= 5e-16 of the
  balance; units exact; plain-Python replay (flows rebuilt from contract terms) matches closing
  cash to <= 1.5e-15 and units exactly. No shortfall month; 274 of 495 months had trades.

### Evolving universe (compiled, 5,000 opening bonds)

5,402 rows created over the run, 81 live at the end, at most 21 cohorts live at once.

| Live rows | Quiet month (µs) | Sale month (µs) | Decision month (µs) |
|---|---:|---:|---:|
| < 200 | 43 | 263 | 2,783 |
| 1,000-2,500 | 54 | 1,492 | 13,737 |
| 4,000-5,000 | 15 | 1,718 | 18,587 |

* Sale and decision months track live rows; quiet months track the number of live cohorts.
* Matured cohorts cost no time (out of `qty`) but still hold 18.8 MB of books and receipt
  blocks (14.4 MB of it cohort 0) plus cached values and risk.
* **Releasing a matured cohort does not work today.** Live: `cohort_receipts.clear_at(0)`
  cleared 11,668 of 13,726 Portfolio entries, including `cash(t)` for every month. Exported: a
  dict `pop` works but nothing tracks dependencies. Compiled: caches unreachable from Python.

### Candidate pool

* 135 candidates offered per decision (mean 134.8), 9.8 selected on average (max 12).
* Pool cost 0.085 s in total (~2 ms per decision), 0.076 s of it building the pool, which is
  built three times per decision because an uncached Cell cannot share its result.
* Selected cohorts' whole-life unit economics: 0.58 s, mostly values needed for sales.
* Nothing left behind: 0 cached candidate entries in live and exported; no cache slot in the
  compiled class. What remains is the decision-date curves (shared) and `selection(d)`.

## H4 — holds by a wide margin (back to back under the lock, 7 repeats)

| Bonds | Exported Cell layer | Compiled Cell layer | Ratio | Exported recursion | Compiled recursion | Ratio |
|---:|---:|---:|---:|---:|---:|---:|
| 200 | 0.0348 s | 0.0297 s | 1.17x | 0.176 s | 0.173 s | 1.02x |
| 5,000 | 0.0494 s | 0.0457 s | 1.08x | 0.717 s | 0.695 s | 1.03x |

* Kernels are 80-93% of the recursion.
* Typed natively (C types, dense caches): `cash`, `cash_before_trades`, `receipts`, `acc`,
  `budget`, `cash_floor`, `market_value`, `id_*`, `cohort_lo`, `live_rows`, `is_decision`.
* Typed `object`: `qty` and the plan dicts (`trades`, `sale`, `fund`, `rebalance`, `selection`,
  `cohort`); the ndarray Cells (`cohort_value`, `cohort_risk`, `cohort_receipts`,
  `asset_risk_*`, `gap_pre`, `curve`, `df_curve`). The compiler logs each fallback at INFO.
* Native bodies still call Python for `self.liab.payment(t)` (dynamic ref is `object`),
  `self.np.dot`, `self.trades(t)['cash_delta']`.
* Conclusion: typed records or arrays are not worth building for this layer.

## H10 — W1 extrapolation (`h10.py`; 600 months, 50 decisions, 5,000 live rows, ~50 cohorts, 10,000 policies)

| Component | W1 estimate | Budget |
|---|---|---|
| Market curves (0.91 ms per 361-point curve built from scalar `price` Cells) | 1.09 s; 0.59 s if built at decisions only | |
| Recursion and strategy (52% of months have sales) | 2.18 s; 0.86 s without monthly sales | |
| **Assets + portfolio** | **~3.3 s** | <= 5 s: met |
| Memory, build B (market 200 MB + receipt blocks 29 MB) | ~0.5 GB | <= 1 GB: met (build A ~2.2 GB: not met) |
| Liabilities, compiled, one thread | **584 s** | reported separately |

Caveats: the fit extrapolates from at most 21 cohorts to 50 and its cohort coefficient for
decision months is negative (collinear with rows); monthly sales force valuations at
non-decision months; the compiled spec must keep `Market.rate` out of dense storage.

## Platform gaps (messages in `results/repro.txt`, reproducers in `repro.py`)

1. **Collect declaration not copied** by `copy()`: `AttributeError: Attribute 'collect' is not
   in space <UserSpace R3.B>`. Workaround: re-declare.
2. **Collect cannot model cohorts as Spaces**: a domain depending on an argument
   (`NameError: name 'd' is not defined`); no collect inside an ItemSpace (`Attribute 'collect'
   is not in space <DynamicSpace R2.Run[1].Cohort>`); no empty domain (`ValueError: the collect
   domain is empty`, e.g. a decision that buys nothing). Workaround: cohorts are array books in Cells.
3. **Releasing a cohort cascades** to all dependents (24 of 25 entries in the repro; 11,668 in
   the real run). Exports have no invalidation; compiled caches are opaque. No workaround.
4. **Dense compiled caches are fixed C arrays inside every Space object.** dv01_sec's spec makes
   `Market.rate` dense (361 x 1,202): ~1.8 MB per Market item, 1.82 GB over ~1,000 items and
   ~1 s more market time. Workaround: `max_dense_entries: 1` for `rate` (build B).
5. **Uncached Cells cannot share a result**: the pool is rebuilt 3x per decision.
6. **Compiled typing**: array, dict and ItemSpace-ref Cells are `object`; `**` in `Market.price`
   and `Market.rate` is left as complex arithmetic (INFO).
7. **Live modelx memory**: 4.7 GB for 14 policies (1,000 Market items with 2.25 M entries plus
   0.72 M ESG entries). Two earlier live runs were OOM-killed.
8. **Exports bake references**: `horizon` and `closes` are pickled into the export; reassigning
   `n_open` on a fresh instance worked; the kernel module is exported by name and must be importable.
9. **No cache inventory in compiled models**: only RSS can be measured.

## Architecture assessment

* §4.2a: decision-determined cohorts must belong to the run (`Portfolio[s]`), not `Assets[s]`;
  `Assets[s]` holds path data plus the pool as uncached Cells. Prefer one uncached
  `candidate_eval(d) -> (book, V, K)` over separate value and risk Cells.
* §4.5: `qty` as a mapping cohort -> units works; the ragged `object` state is cheap.
* "Value at decision dates only" does not hold if the funding rule sells monthly: either
  require a liquidity buffer so sales happen at decisions, or treat valuation at any month as
  a first-class need.
* Market: a vector market context is the right call; building curves from scalar Cells is the
  largest asset-side cost (about a third of W1).
* §4.4: the adapter is fine as specified; the actual-flow output belongs in dv01_sec's own declaration.

## Not run, limits, uncertainties

* Not run: live with 5,000 bonds or 1,050 policies; exported with 1,050 policies (~1 h
  estimated); 3.14t and multiple workers; >= 7 fresh processes per configuration (one locked
  process plus 7 in-process recursion repeats each); a fixed-catalog comparison.
* The rule only buys, so it cannot shorten the long opening book: the gap norm falls only from
  479 to 403 at the first decision.
* 41 decisions here against W1's 50.
* Uncertain: the cause of the live opening-month spike; the cohort term in the H10 fit.
