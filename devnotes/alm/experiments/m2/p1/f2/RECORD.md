# F2 Kernel entry for native calls, in the step loop

| | |
|---|---|
| Plan reference | X1 §4 follow-up (L17: Python-level entry about 20 % of kernel time; native calls need a `.pxd` and an entry without per-call arrays); X17 (iii) zero-unit rows; speed rule (a) |
| Worker, dates | A3, 2026-12-08 |
| Branches and commits | lifelib `alm/m2-a3`; Milestone I build `/root/alm_build/core1` (core not edited); modelx fork `/home/user/alm_build/m2-modelx` (read only), modelx-cython fork `/home/user/alm_build/m2-mxcy` at 52ed2a8 (contains aa2867b `native_kernels`; read only) |
| State | done: bit-equal on every capture tried; loop 1.41 s (rule run) / 0.80 s (optimiser run) |

## Question
Build the kernel entry a compiled model can call natively (a `.pxd`, no per-call arrays), use it
in the step loop from a plain-Python host and from a modelx Cell compiled with
`native_kernels`, keep bit-equality, combine with skipping zero-unit rows, and measure the
monthly loop on the rule and optimiser runs against Milestone I (2.72 / 2.39 s) and A2's
2.07 / 1.75 s.

## Pass condition (fixed before running)
- Identity: bit-equal (every compared figure 0, zero plan and cohort mismatches) in replay and
  strategy mode on runs 0 and 2, both hosts.
- Speed: no threshold; the loop totals are reported against the two references and against
  the Milestone I entry timed in the same session.

## Setup
- **Entry** `m2/native/nkern/nstep.pyx` + `nstep.pxd` (built by `nhost.build()` into
  `/root/alm_build/m2/a3/native`). `NBook` (a subclass of X1's `PBook`) holds a cohort book's
  leg and package arrays, its receipts table, netting sets, the bound units, the rows held and
  its outputs (`lv`, `pv`, `pvc`, `pvd` as arrays owned by the book) and scratch; `NAcc` holds
  the month's sums (receipts, haircut, margin per netting set). The cpdef entries take objects
  and C numbers only: `bind(b, u)` (units, once a month per cohort; the one array argument),
  `value_held(b, mk)`, `receipts_add(b, m, acc)`, `margin_add(b, acc)`,
  `cohort_month(b, mk, m, acc)` (the three), `margin_units_add(b, u, pvd, acc)` (post-trade
  margin), `pkg_value(b, mk, p)` (scalar), `acc_reset(acc)`. Same arithmetic in the same order
  as `assetlib.values` (legkern), `receipts_ccy` (two bincounts) and `mtm_by_netting`
  (bincount), per cohort into scratch then added to the sums, as the step adds them. Receipts
  with a haircut are not in the entry: the host calls `receipts_ccy` for such a cohort.
- **Step hooks** (`m2/step.py`, defaults off, A2's path unchanged): `Policies.month_kernel`
  (receipts, values, pre-trade margin of the held cohorts in one call), `Policies.margin_post`
  (post-trade margin), and the existing `Policies.valuer` for the decision's new cohort.
- **Hosts** (`m2/nhost.py`): `PyHost` loops over the month's cohorts in Python calling the
  entries' Python wrappers (`py`: rows held only, X17 (iii); `py-all`: every row);
  `CompiledHost` puts the loop in a modelx Cell `S.kern(t)` of model `NHost` (References `nk` =
  `nkern.nstep`, `H` = a holder the host fills each month with books, units, context, sums),
  exported and compiled by modelx-cython with `{'cells_param_size': {'t': 601},
  'native_kernels': ['nkern.nstep']}` (`cy`, `cy-all`). The generated `_mx_classes.py` calls
  `_mx_kc_0.bind`, `_mx_kc_0.cohort_month`, `_mx_kc_0.acc_reset` behind the identity guard
  (checked). A month with a haircut on receipts goes to `PyHost` (none in runs 0 and 2).
- `native_run.py check RUN MODE HOST` (identity) and `time RUN HOST` (timing as `time_a2s.py`:
  replay, contexts and pools built before the clock, emit nothing, decision-time book building
  timed apart). `m1` = A2's step with the Milestone I entry, timed in the same session.
  Timing: `time_all.sh`, 3 rounds interleaved over hosts, a fresh process each under
  `quiet-run`, `taskset -c 3`; load at start 0.59-0.93 (`results/timing.jsonl`; summary
  `results/timing_summary.json` by `summarize.py`).

## Results

### Identity (`results/identity_<run>_<mode>_<host>.json`)
Bit-equal (every figure 0, 0 plan and 0 cohort mismatches, 600 months):

| Host | Runs and modes |
|---|---|
| py (rows held) | 0 replay + strategy; 2 replay + strategy; run2x strategy ('exact'); run3 replay; run4 strategy; runberm strategy (haircuts on receipts: `receipts_ccy` fallback); runenc replay; rungm replay |
| py-all | 0 replay + strategy; 2 replay |
| cy (compiled, native_kernels) | 0 replay; 2 strategy (49 LP solves) |
| cy-all | 0 strategy |

### Monthly loop (`results/timing_summary.json`), seconds, min (median) of 3 processes

| | Run 0 (rule) | Run 2 (LP) |
|---|---|---|
| Milestone I (reference) | 2.72 | 2.39 |
| A2 (X1; load 1.5-1.6) | 2.07 | 1.75 |
| m1: A2's step, Milestone I entry, this session (timers on / off) | 1.918 (2.254) / 1.938 (1.973) | 1.553 (1.577) / 1.554 (1.775) |
| **py: native entry, rows held, Python host (timers on / off)** | **1.409 (1.689) / 1.405 (1.406)** | **0.813 (0.845) / 0.791 (0.936)** |
| **cy: same, compiled host with native_kernels (on / off)** | **1.409 (1.678) / 1.394 (1.404)** | **0.797 (0.938) / 0.796 (0.938)** |
| py-all: native entry, every row | 1.475 (1.757) | 1.130 (1.208) |
| cy-all | 1.478 (1.705) | 1.137 (1.334) |
| Kernel: m1 / py / py-all / cy | 1.490 / 1.014 / 1.078 / 1.008 | 1.167 / 0.454 / 0.778 / 0.447 |
| Outside the kernels: m1 / py / cy | 0.299 / 0.265 / 0.272 | 0.237 / 0.204 / 0.200 |
| Decision-time book building (all hosts) | 0.13 | 0.15 |
| Rows valued: m1 and -all / rows held | 3,656,045 / 2,536,707 | 4,004,030 / 689,628 |

Round 1 (one process each, same conditions) run 0: m1 1.918, py 1.409, cy 1.409, py-all
1.475, cy-all 1.478; run 2: m1 1.553, py 0.813, cy 0.797, py-all 1.130, cy-all 1.137
(`results/timing.jsonl`). Rounds 2 and 3 ran 15-20 % slower for every host (load).

- **New loop totals: 1.41 s (run 0), 0.80 s (run 2)**: against Milestone I 0.52x / 0.33x
  (1.9x / 3.0x faster); against A2's 2.07 / 1.75 s 0.68x / 0.46x; against the Milestone I
  entry in this session 0.73x / 0.51x.
- **The entry alone** (every row, `-all`): kernel 1.49 -> 1.08 s (run 0), 1.17 -> 0.78 s (run 2),
  -28 % / -33 %. Larger than X1 §4's 20 % for valuation alone because receipts and margin moved
  into the entry too (Milestone I: 0.16 s receipts + 0.12 s margin as numpy calls per cohort;
  native: inside the fused call, and the post-trade margin 0.019 s).
- **Zero-unit rows on top**: run 0 1.08 -> 1.01 s (69 % of rows held), run 2 0.78 -> 0.45 s
  (17 % held). Per row held, the cost rises (run 0 0.40 us, run 2 0.66 us per row valued):
  the cold memo fill (F1, about 0.26 s a run) does not shrink with rows.
- **Compiled host vs Python host: no difference** (1.409 vs 1.409; 0.797 vs 0.813). The
  Python host makes about 12,000 entry calls a run (one per cohort-month); at about 0.1-0.2 us a
  call that is 2-3 ms, below the noise. Native calls matter when calls are per instrument (X1
  §4: +163 ns per call from Python); per cohort-month they do not.
- Outside the kernels falls slightly (0.30 -> 0.27, 0.24 -> 0.20): the hook replaces the step's
  per-cohort numpy sums (`rec = rec + a`, `mtm = mtm + ...`) and the `UnitValues` per call.
- Kernel time still contains the cold-context memo fill (F1: about 0.26 s a run); on warm
  contexts (runs sharing a path) the kernel would be about 0.75 / 0.2 s [inferred: F1's
  difference applied, not measured with this entry].

## Result against the pass condition
- Identity: **pass** (bit-equal on 9 captures with the Python host, on runs 0 and 2 with the
  compiled host, replay and strategy).
- Speed: loop 1.41 / 0.80 s against 2.72 / 2.39 (Milestone I) and 2.07 / 1.75 (A2).

## What this means
- Kernel interface (L17): a kernel module with a `.pxd`, books as objects that own their arrays
  and outputs, units bound once a month, results in an accumulator object, is enough for a
  compiled model to call the kernels natively through modelx-cython's `native_kernels`
  unchanged; it is also the fastest entry from plain Python. The Milestone I library calls
  (`assetlib.values`, `receipts_ccy`, `mtm_by_netting`) cost 38 % (run 0) and 50 % (run 2)
  more than the same arithmetic behind such an entry (1.49 vs 1.08 s; 1.17 vs 0.78 s).
- Loop placement: with a per-cohort-month entry, whether the host loop is Python or a compiled
  Cell does not show in the time; the choice between hosts rests on other grounds.
- With the entry and zero-unit rows, the kernel is 72 % (run 0) / 57 % (run 2) of the loop;
  the remaining kernel cost on run 0 is mostly the rows held and the memo fill.
- Owned output arrays: a cohort's per-unit values are valid for the month only (overwritten
  next month). Nothing in the step keeps them past the month (identity in strategy mode holds);
  a policy or output that keeps `M.vals` must copy.

## Not done, limits
- Haircut on receipts not in the entry (fallback per cohort, Python host; the compiled host
  hands such months to the Python host). runberm checked with the Python host only.
- Exported (not compiled) host (`ex`) built but not run or timed; live modelx not tried.
- The split of the fused call into valuation / receipts / margin was not timed.
- Warm-context kernel time with this entry inferred, not measured.
- Timings at load 0.59-0.93 (other workers' jobs outside the lock); rounds 2-3 slower for
  every host; the round-1 ratios are the cleanest comparison.

## Failed or abandoned attempts
- First compile of the NHost model failed: the sample needs the harness's lazily imported
  modules (`reinvest`, `decide`, `compare`) imported before `sys.path` is restored, and
  modelx-cython needs `/root/alm_build/core1/pkg` on `PYTHONPATH` to find
  `almcore/marketlib/context.pxd`.

## Reproduce
    cd devnotes/alm/experiments/m2/p1/f2
    /root/.venv-alm/bin/python -c "import sys; sys.path.insert(0, '../../../../m2'); import nhost; nhost.build()"
    /root/.venv-alm/bin/python native_run.py check 0 strategy py          # identity; any run / mode / host
    export PYTHONPATH=/home/user/alm_build/m2-modelx:/home/user/alm_build/m2-mxcy:/root/alm_build/m2/a3/native:/root/alm_build/core1/pkg
    /root/.venv-alm/bin/python native_run.py build-model /root/alm_build/m2/a3/nhost
    mkdir -p /root/alm_build/m2/a3/nhost/cy && cd /root/alm_build/m2/a3/nhost/cy && cp -r ../NHost_nomx . \
      && cp <f2>/nhost_sample.py sample.py \
      && echo "{'cells_param_size': {'t': 601}, 'native_kernels': ['nkern.nstep']}" > spec.py \
      && /root/.venv-alm/bin/python -m modelx_cython NHost_nomx --jobs 2
    cd <f2> && /root/.venv-alm/bin/python native_run.py check 2 strategy cy --model /root/alm_build/m2/a3/nhost
    ./time_all.sh && python3 summarize.py
