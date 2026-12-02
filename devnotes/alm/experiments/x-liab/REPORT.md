# X-LIAB report — the cost of liability values and key-rate sensitivities at decision dates

**Status:** agent's report, 2026-12-02. One session alone on a 4-core, 15 GB machine; every
timing is the minimum of fresh processes under `taskset -c 0` (median beside it), load ≤ 1.1.
Raw results: `results/*.json`; `rerun.sh` reproduces the headline numbers in ~10 minutes,
`campaign.sh` is the full campaign of record.

## Bottom line

* **Exact route: five keys and nothing else** — 13 → 6 curves cuts the cost **2.2x** with no
  error in what is computed (the measured 12-key / 5-key sensitivities are first-order consistent).
  The behavioural part of a key-rate sensitivity is **large everywhere** (it offsets 26% of the
  discount effect at t0 for a parallel bump, two thirds at the 10-year key, more later), so
  discount-only and cheap estimators fail; every curve needs its own re-projection.
* **Reuse inside one item does not pay on this platform**: shocks as a Cell argument with an
  exact restart at the first reacting month are bit-equal to separate items but
  {K_RATIO} slower, because compiled caches are fixed arrays sized for the longest
  contract and multiplied by the shock axis (platform gap, below).
* **An order of magnitude needs model-point compression.** On a heterogeneous 10,000-policy
  book, 1,000 representatives (cash-flow k-means within architecture × guarantee period) keep
  book values within **1.3% of the t0 value** and 5-key sensitivities within **4–9% of the
  parallel sensitivity** at the worst close (median 1.4–2.5%), on the calibration path and on
  two held-out paths.
* **Recommended**: 5 keys, per-curve items, caches sized to the book, 10x compression,
  4 workers: {COMBO} faster than the measured baseline; projected **{P1} s on one thread and
  {P4} s on four** for 10,000 policies × 50 dates × 6 curves (baseline 13 curves, seriatim,
  one thread: {P0} s).

## Set-up

`xliab/` is an adapted copy of dv01_sec (library untouched): `Market`'s shock indexes a table
(12 keys, the owner's 5 keys 24/60/120/240/360 months, parallel, ±1 bp, +10 bp);
`Valuation[v, idx, s, shock]` is dv01_sec's (one collect item per policy, close and curve);
`ValuationK[v, idx, s, group]` is generated from it by an AST transform (`transform.py`):
the 64 Cells that reach the market take a shock argument `j`, the ~100 that do not are
shared, and with `restart` a market Cell of month `t < react_month(j)` returns the base value
(`react_month` = first month any quote the projection reads differs on curve `j`).
Formulas are unchanged. Parity: the 12-key totals of the shipped book reproduce dv01-sec.md
exactly (DV01 1,213.007886, CS01 1,532.723324, live); `ValuationK` equals `Valuation` bit for
bit on 924 (live) and 22,800 (compiled, heterogeneous book) values, restart on and off.

Books: X-SKEL's 1,050 (the seven new-business twins × 150) and a generated heterogeneous book
(`book.py`: conventions of the seven twins, age 40–80, sex, log-normal premium, GP 3/5/7/10,
declared rate 2.5–6%, GMIR 0.25–2%, 15% not yet issued, 70% in force 1–119 months, restated
by the model's own `Actual` on the deterministic path), 2,000 and 10,000 policies.
Closes −1, 11, …, 491 (42, as X-SKEL), G2++ path 1; paths 2, 3 for validation.

## 1. Baseline and five keys (3.13, one thread, collect route, 42 closes)

| Book | Curves | Valuations | Min s (median) | µs / valuation | Peak RSS |
|---|---:|---:|---:|---:|---:|
{T_BASE}

Five keys cost 6/13 of twelve, as expected (2.17x). How well do 5 keys span 12 (book level,
`analyze.py: span`)?

* First-order consistency: the measured 5-key sensitivities equal the 12-key ones aggregated
  onto the 5-key shapes to 4 digits at 24/60/120 months (ratio 1.000, 1.000, 1.003 at t0);
  0.79 at 240 (the 12-key curve is flat beyond 240), so the 30-year key adds information.
* Hedging: on 2,050 one-year G2++ curve moves (50 paths × 41 years), the P&L a 5-key hedge
  explains differs from the 12-key P&L by **3.7% RMS at t0, 11% median over closes, 31%
  worst**. The 12-key vector oscillates between neighbouring nodes (t0: +11.6k at 180 months,
  −22.6k at 240) because behaviour reacts to forward rates; this exposure (sum of |residual|
  = 2.6x the parallel sensitivity) is invisible to 5 keys. Smooth moves are well explained;
  kinked moves between key tenors are not.

## 2. Discount effect vs behavioural effect (heterogeneous 2,000, all closes)

| Book, t0 | 24 | 60 | 120 | 240 | 360 | parallel |
|---|---:|---:|---:|---:|---:|---:|
| full (re-projection) | −11,195 | −42,192 | −15,278 | −13,279 | −3,513 | −85,451 |
| discount only (CS01) | −7,182 | −40,482 | −45,437 | −15,300 | −7,065 | −115,449 |
| behavioural | −4,013 | −1,710 | +30,159 | +2,021 | +3,552 | +29,998 |

By group (Σ|behavioural| / Σ|full| over 5 keys, all policy-closes): initial GP 0.78, after
it 1.34; annual redeclaration 2.96, rollover 0.75–0.80; moneyness > +50 bp 0.82, others
1.03–1.21; no remaining-term bucket below 0.9. Discount-only is within 5% on all five keys for
3% of policy-closes holding 0.02% of the sensitivity: **there is no segment where the cheap
part suffices.**

| Estimator of the 5-key vector (book, every close) | Cost (curves) | Worst key error / \|parallel\|, max (median) |
|---|---:|---:|
| discount only | 1 | 4.69 (1.68) |
| parallel re-projection, behaviour allocated by discount weights | 2 | 1.96 (0.57) |
| +10 bp / 10 | 6 | 0.028 (0.003) |
| two-sided ±1 bp | 11 | reference for one-sided: 0.0054 (0.0003) |

One-sided 1 bp is accurate (vs two-sided); a larger bump is not needed and not harmful.

**Restart at the first reacting month** (exact): fraction of shocked projection months
skipped — 24: 0.1%, 60: 2%, 120: 9%, 240: 28%, 360: 61% (20% averaged over the 5 keys; 40%
of policy-closes never react to the 30-year key, where the shocked value equals the
discount-only value exactly).

## 3. Reuse across curves and dates

| Twins 1,050, 6 curves, one thread | Min s | vs per-curve items |
|---|---:|---:|
{T_K}

Per item, a shocked curve inside `ValuationK` costs ~250 µs at t0 against ~210 µs for a whole
separate item (microbenchmark), although it evaluates ~60% of the Cells and skips the
restart months. Cause: each compiled item holds fixed C arrays for every cached Cell sized by
the spec (1,322 months, × 6 shocks), zeroed at creation — 1.45 MB per `Valuation` item,
6.7 MB per `ValuationK` item, ~33 µs/MB — and the shock axis puts the working set out of L2.
Sizing caches to the book (t = 760) {TIGHT}. Market-independent Cells are ~27% of a base
projection (estimate from the in-item marginal cost), the ceiling for sharing across curves;
across closes nothing else is shareable because every close sees a different curve and
opening state. The opening-state hand-off (`Actual.collect`, 11 scalars per policy and close)
costs {ACT} s per scenario for 1,050 policies (1–3% of the sweep).

## 4. Model-point compression

The twins book compresses exactly 150x (seven distinct points). Heterogeneous books
(`analyze.py: compress`; k-means per lifelib's cluster library, representative nearest the
centroid, scaled by premium × count; features = t0 expected cash flows by year; error
against seriatim on every close, paths 1–3):

| Book → points | Reduction | Value err / t0 value (max) | Value err / close value, closes ≥10% of peak (max) | 5-key err / \|parallel\| max (median) |
|---|---:|---:|---:|---:|
{T_COMP}

Clustering on t0 values or sensitivities instead of cash-flow profiles is worse at later
closes (mass lapses at guarantee-period ends make value trajectories timing-dependent).
Compression scales a representative's `policy_count` — `compress_check.py` confirms the
compiled model reproduces the offline weighted sums ({CC}).

## 5. Parallelism (3.14t, per-curve items, 5 keys, hetero 2,000)

{T_PAR}

## 6. Recommended combination and projection (10,000 policies, 50 dates, 6 curves)

{T_PROJ}

Error budget of the recommendation: values ≤ 1.3% of the t0 book value (≤ 3.3% of the
current one), 5-key sensitivities ≤ 9% of the parallel sensitivity (median 2%), plus the
5-key hedging residual of §1 (11% RMS of annual P&L, median). Exact parts: 5 keys, restart,
cache sizing, workers.

## 7. Nested use

* Funding solves need expected liability cash flows on 9 prescribed paths per valuation
  point: 9 curves → 9 base projections per policy; they do not depend on the funding trial
  (one-way coupling), so they are computed once per point and reused by every trial. Restart
  does not help (prescribed paths move the whole curve); compression does, at the error above.
* Capital stresses on behaviour (lapse, mortality) need full re-runs; interest-rate stresses
  are curves like key rates. All are independent items: they parallelise like §5.

**Interface a liability component should expose to the ALM:** `values(v, curves) -> array`
and `expected_flows(v, curve) -> monthly vector` evaluated per policy item for a list of
curves (so the component can choose items, in-item shocks or restart); `openings(v)` — the
11-scalar per-policy state after close `v` (`Actual.collect`), the checkpoint from which any
conditional projection restarts; `react_month(v, curve)` (first month behaviour can react);
`representatives()` with weights for a compressed run; explicit release of a close's items.

## Platform gaps

1. Dense compiled caches are fixed arrays inside every item, sized by declaration and zeroed
   at creation (also X-SKEL #8): the per-item cost scales with the longest contract any book
   might hold, not the policy's term. **Unblock**: caches sized per item (e.g. by an
   argument-dependent bound) or allocated lazily.
2. A Cell returning a Space item keyed by an argument (`market(j)`) is cached in a Python dict
   and each quote is a dict lookup; zero-argument item Cells are pinned natively. Worked
   around by one zero-argument Cell per shock position.
3. Caches above 65,536 entries silently move to the hash store (WARNING only); 3-D
   `(t, timing, j)` caches needed per-Cell `max_dense_entries` (first build 6x slower).
4. The compiled sample trace of all 30 shocks used 11.7 GB and was killed; traces must be thin.

## What failed, what was not run, uncertainties

* Failed: in-item shocks as a speed-up (both layouts); discount-only and parallel-allocation
  estimators; compression on t0 features; compression of a 2,000-policy book (5x gives ≤ 6%
  sensitivity error, 10x up to 16%).
* Not run: truncating the shocked horizon; first-order (tangent) behavioural correction
  (needs derivatives of Cells, not available); 12-key P&L explain on historical (non-G2++)
  moves; compression error under the 9 prescribed SBA paths; `ValuationK` on 3.14t workers;
  live/exported runtimes.
* Uncertain: the baseline here is 77 s against X-SKEL's 61.8 s for the same workload (machine
  or Market generalisation, not separated); compression errors depend on the book's
  heterogeneity and on 3 paths only; the 50-date projection scales measured 42-close costs by
  remaining months (×{S50}).
