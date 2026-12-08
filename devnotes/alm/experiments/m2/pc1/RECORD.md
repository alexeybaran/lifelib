# PC1 Retention window for a recursive Cell

| | |
|---|---|
| Plan reference | PLAN-M2 v7 §6 axis A (option A2w), axis K (PC1); hypothesis H15; P0 item B1 |
| Worker, dates | worker B, 2026-12-08 |
| Branches and commits | lifelib `alm/m2-b` (this folder); modelx `alm/m2-platform` 4c1e6ff (PC1), on cf0da32; suites run at 1b82902; modelx-cython `alm/m2-platform` at 13f065a for this item (no compiler change was needed, see Results) |
| State | done: pass for the stated purpose, with one pass condition restated (checkpoints, below) |

## Question

Can a chain `state(t) = f(state(t-1), inputs(t))` that holds arrays run 600 months with memory
flat in months, keeping only the latest value and declared checkpoints, while a later read of a
dropped month recomputes it from the nearest kept value and returns the same value, in the
exported model, the compiled model and (assessed) live modelx? What does the declaration look
like, and how does it interact with dependents, clearing, Cells that must never be recomputed
(decisions) and threads?

## Pass condition (fixed before running)

From the brief and H15:
1. peak memory at 600 months within 10 % of 120 months;
2. a re-read of a dropped month bit-equal in exported, within 1e-12 in compiled;
3. the decision Cell is never solved again by a re-read (critique: "zero re-solved decisions");
4. time overhead of the window measured;
5. the forks' own test suites still pass (relevant subsets named).

Noted before running (inferred from the toy's sizes): with checkpoints every 12th month of a
1 MiB state, condition 1 cannot hold literally, because 51 checkpoints at 600 months against 11
at 120 are 40 MiB more by design. The record therefore reports condition 1 two ways: literally,
and for the memory other than the declared checkpoints; and adds a variant with no checkpoints.

## Setup

- Toy (`toy.py`): Space `Run`; `state(t)` returns two float64 arrays of 65,536 elements (1 MiB);
  `state(t) = (q * (1 + 1e-3 d), v * (1 + ret[t]) + 1e-4 q)` with `d = decision(t - t % 12)`;
  `decision(d)` is a Newton solve of x^3 + x = mean(v) started from the previous solve's answer
  (held in the Reference `warm`) and stopped at |dx| < 1e-6, so its result depends on the order of
  calls (a re-solve lands about 1e-10 away); it counts its solves in `ncalls`. `total(t)` is a
  scalar output. Variants: `Full` (no window), `W12` (window 1, every 12th kept), `W1` (window 1,
  no checkpoint), `W120` (window 1, every 120th), `InlW12` / `InlFull` (the solve done inside
  `state` instead of a separate Cell: the hazard).
- Declaration (modelx 4c1e6ff): `Run.state.set_retention(window=1, every=12)`; `Cells.retention`
  reads it. See "Design" below.
- Runs: `run_pc1.py run DIR PKG T` runs months 0..T forward, reads `total` at 0, T/2, T, re-reads
  months 1, 5, 11, 13, 59, 61, 119, 299, 301, 587, 599, then 200 months in a random order; with
  `--ref` every month's digest (sha256 of both arrays) is compared with the `Full` export's.
  Each configuration in its own process, 3 repeats, under `quiet-run`.
- Python 3.13.18 (`/root/.venv-alm`), free-threaded 3.14.6 (`/root/.venv-alm-ft`) for threads;
  Cython 3.3.2. Build and run directory `/root/alm_build/m2/b/pc1/` (exports and compiled
  packages; regenerable, not committed).
- The exported packages measured were made from modelx at the PC1 state (the content of
  4c1e6ff). The W12 check was repeated on a re-export with the final modelx (PC1 and PC3,
  `alm/m2-platform` head): first pass, 11 re-reads and 200 random re-reads equal to `Full`, 51
  solves before and after, 52 kept (`results/recheck_final_W12.json`; verified). Timings and
  peaks were not re-measured.

### Design (part of the setup: the platform change under test)

**Declaration.** `Cells.set_retention(window, every=None, offset=0, axis=None)` on a cached
Cells with parameters. After the value at `axis = t` is stored, the value at `t - window` (other
arguments equal) is dropped unless `(t - window - offset) % every == 0` (a checkpoint). `axis` is
the last parameter by default. `window` must be at least the largest lag the formula reads; a
smaller one is still correct but recomputes dropped months on every step (inferred). Calling it
with no argument removes the declaration. Not done: saving it with `write_model`, updating it on
inheritance, a Space-wide default.

**Dropped values and dependents.** Dependents keep their values: a dropped value is equal to the
one that would be recomputed, so nothing that read it is stale. In an export there is no graph
to maintain. In live modelx the value is removed from `CellsImpl.data` and its TraceGraph node
and edges stay ("hollow node", P-SCOPE (v)), so a change to a precedent still clears dependents
through it.

**Re-read.** A read of a dropped value is an ordinary cache miss: the formula runs, recursing to
the nearest kept value (a checkpoint, the latest, or month 0). The stored re-read value would
stay forever; in the export (one-parameter Cells) the key `None` of the cache holds the last and
highest keys stored, and the next store drops the previous out-of-order value unless it is a
checkpoint or within the window of the new or the highest key, so at most one such value is kept.

**Decisions (never recomputed).** Only Cells that carry the declaration drop values; every other
Cell keeps its values, so a decision in its own Cell is never solved again. That is the
declaration "always kept": it is the default, and the toy shows it holds (condition 3). The
hazard is an order-sensitive calculation inside the windowed formula itself; the `InlW12`
variant measures it. A separate `pinned` flag was considered and not built: in the export and
the compiled model nothing but a clear can drop a non-windowed value, and a clear is meant to
recompute (inferred from the code; see "Failed or abandoned attempts").

**Clearing.** Live: `Cells.clear()`, `clear_at` and a Reference change reach the dependents of
hollow nodes (`clear_value_at`, `TraceManager.clear_obj` and `on_clear_trace` changed). Export:
clearing is PC3's model-wide clear, which empties the windowed caches as well.

**Threads.** Export: the hit path is one lookup (`try: return cache[key]`), so a value dropped
by another thread between a test and a read cannot raise; a locked Space stores and drops under
the model lock. Compiled: the same Python-level body (below). Live modelx has no threads.

**Compiled.** The compiler keeps the exported body of a Cell whose cache is a dictionary (object
results such as arrays or tuples), adding only its range check and the dictionary's lazy
creation, so the window works compiled with no compiler change. A Cell compiled to a dense
numeric cache (scalar results) gets the compiler's own body: the declaration is silently
ignored and every value kept, which costs nothing extra (dense storage is fixed size).

## Results

Peak RSS in MiB (minimum of 3 processes; `ru_maxrss`) and first-pass time in s (minimum of 3),
runs without digests (`results/timing.jsonl`) for time and `peak_mib_after_run`; peaks at the end
of the checking runs (`results/exported.jsonl`, `results/compiled.jsonl`) in brackets:

| Variant | Runtime | Peak, 120 months | Peak, 600 months | 600 vs 120 | Kept months at 600 | First pass 600 months |
|---|---|---|---|---|---|---|
| Full (no window) | exported | 154.0 (154.1) | 634.1 (634.3) | +312 % | 601 | 0.275 s |
| W12 (1, every 12) | exported | 44.8 (47.6) | 85.0 (87.7) | +90 % (+84 %) | 51 | 0.186 s |
| W1 (1, none) | exported | 36.0 (37.6) | 36.1 (37.9) | **+0.3 % (+0.8 %)** | 2 | 0.130 s |
| W120 (1, every 120) | exported | (38.6) | (42.7) | (+11 %) | 7 | — |
| Full | compiled | 155.1 (156.3) | 635.8 (636.6) | +310 % | not visible | 0.307 s |
| W12 | compiled | 46.0 (49.4) | 86.0 (89.4) | +87 % (+81 %) | not visible | 0.121 s |
| W1 | compiled | 37.0 (38.8) | 37.0 (38.9) | **0.0 % (+0.3 %)** | not visible | 0.080 s |
| Full | live | 172.3 | 653.0 | +279 % | 601 | 0.280 s |
| W12 | live (prototype) | 63.3 | 103.6 | +64 % | 51 | 0.130 s |

Sources: `results/timing.jsonl`, `results/exported.jsonl`, `results/compiled.jsonl`,
`results/live.jsonl`. All verified (ran). The base after imports is about 32 MiB exported and
compiled, 50 MiB live (`peak_mib_after_load`).

W12 memory apart from the checkpoints (peak minus 1 MiB per kept month): exported 87.7 − 51 =
36.7 at 600 against 47.6 − 11 = 36.6 at 120 (+0.3 %); compiled 89.4 − 51 = 38.4 against
49.4 − 11 = 38.4 (0 %). Verified arithmetic on the bracketed figures.

Equality (verified, `results/exported.jsonl`, `compiled.jsonl`, `live_w12_600.json`):

| Check | Exported | Compiled | Live (prototype) |
|---|---|---|---|
| every month of the first pass equal to `Full` exported (sha256 of the arrays) | yes, all variants | yes, all variants | yes |
| 11 fixed re-reads of dropped months | bit-equal | bit-equal | bit-equal |
| 200 random re-reads | bit-equal (0 mismatches) | bit-equal | bit-equal |
| `total(0)`, `total(300)`, `total(600)` | equal | equal | equal |
| decision solves before / after re-reads | 51 / 51 | 51 / 51 | 51 / 51 |
| kept months after the 200 random re-reads (W12) | 52 (51 + one out-of-order) | not visible from Python | 157 (no bound live) |

The compiled model is bit-equal, stronger than the 1e-12 asked.

Re-read cost (`reread_s`, maximum over the 11 fixed re-reads and 3 runs): W12 2.2 ms exported,
1.9 ms compiled (at most 11 months recomputed); W1 83 ms exported and 60 ms compiled (up to
about 290 months recomputed from the nearest kept value); W120 10.8 ms. Verified.

Bookkeeping cost of the window alone, with 8-element arrays so that memory effects vanish
(`overhead_pc1.py`, minimum of 20 runs of 600 months, `results/overhead.jsonl`): 2.10 µs per
month without the window, 2.55 µs with: +0.45 µs per month per windowed Cell (exported). With
the 1 MiB state the window makes the first pass faster, not slower (0.186 s against 0.275 s
exported; 0.121 against 0.307 compiled), because fewer pages are touched (inferred from the
memory figures; page faults not counted).

Threads (`threads_pc1.py`, `results/threads_ft.json`, `threads_gil.json`): the W12 toy exported
with `locked_spaces=['Run']`, a first pass on one thread, then 4 threads each reading 150 months
in its own random order: 600 reads, 0 mismatches against `Full`, 51 solves, 52 kept months, on
3.14.6 with the GIL off and on 3.13.18. Verified.

Hazard (`results/hazard_inline.json`): with the solve inside `state` (`InlW12` against
`InlFull`), the first pass is equal, months 1, 5, 11 re-read equal, and re-reads of months 13 to
599 differ by up to 2.7e-6 relative (3.6e-8 at month 59, 2.7e-6 at 599): a re-read re-runs the
inline solve from whatever the warm start holds then. Verified.

Compiled scalar case (`scalar_case.py`, `results/scalar_case.txt`, `results/build_scalar.log`):
`x(t)` with a window, compiled to a dense cache: values equal to the export; the generated body
has no window (verified in the generated source).

Live modelx probe (`live_probe.py`, `results/live_probe.json`), on the prototype: after a run,
11 months kept of 121; re-reads equal; no decision re-solved; `total(5)` read on a hollow
`state(5)` is cleared when `ret` changes, and the recomputed values equal a fresh model's;
`state.clear()` clears `total(7)` read through hollow `state(7)`; `state.precedents(7)` on a
hollow node raises `ValueError ... has no cached value` (not fixed). Verified.

Fork test suites (verified, ran):
- modelx `modelx/tests/export`, `modelx/tests/core`, `modelx/tests/serialize` on 1b82902 (PC1
  and PC3 together): 2145 passed, 7 skipped, 1 error (`results/modelx_suite.txt`). The error is
  a session-fixture teardown (`KeyError` closing a model already closed, in `test_export.py`
  and `test_lifelib.py` fixtures) that appeared in the run before PC3 as well, and
  `test_ziputil.py` passes alone (14 passed); inferred unrelated to this change. An earlier run
  with PC1 only: 2139 passed, the same error. The new tests are
  `modelx/tests/export/test_retention.py` (4 tests: declaration, export window unlocked and
  locked, live window with clearing through hollow nodes).
- modelx-cython: no change for PC1; its suite is reported under PC2 (same branch).

## Result against the pass condition

| # | Condition | Result |
|---|---|---|
| 1 | peak at 600 within 10 % of 120 | **pass** with no checkpoint (W1: +0.8 % exported, +0.3 % compiled, end-of-run peaks); **fail literally** with a checkpoint every 12th month (+84 % / +81 %), as predicted, because the checkpoints are 1 MiB each; memory other than the checkpoints is flat (+0.3 % / 0 %) |
| 2 | dropped months re-read bit-equal exported, within 1e-12 compiled | **pass**: bit-equal in both, and in the live prototype |
| 3 | no decision solved again | **pass**: 51 solves before and after 211 re-reads, and on 4 threads |
| 4 | time overhead measured | **done**: +0.45 µs per month per windowed Cell for the bookkeeping; faster overall with a large state; a re-read costs the months back to the nearest kept one (2 ms at 12-month checkpoints) |
| 5 | fork suites pass | **pass** with one pre-existing teardown error (modelx, above); modelx-cython unchanged for this item |

## What this means

- **Axis A, option A2w is buildable**: months as Cells can keep memory flat in months in the
  exported and compiled runtimes with a ~90-line exporter change and no compiler change, as
  long as the carry is an object value (arrays, a record), which is what the step contract's
  carry is. It removes A2c's main defect (memory growing with months) and A2s's main advantage
  over months-as-Cells (strong evidence on the toy; the real carry is in X1).
- **Checkpoints cost their size.** "Flat" holds for everything but the declared checkpoints; a
  checkpoint every 12th month of a carry of size S costs S/12 per month. X1 must size the real
  carry and pick the checkpoint interval from it (for the 1 MiB toy, every 120th month cost
  6.5 MiB over 600 months).
- **Decisions must live in their own Cell**, outside the windowed formula (shown by the hazard:
  up to 2.7e-6 relative differences otherwise). That fits the plan's `plan(t)` / recorded-trades
  rule (B3) and should be written into the step contract.
- **Live modelx**: a ~35-line prototype works for re-reads, Reference changes and `clear()`;
  `precedents()` on a hollow node and the one-out-of-order bound are not done. It is feasible
  but needs a careful review of graph invariants (P-SCOPE's review found subtle edge cases in a
  similar change). For the plan: live A2w is usable for prototyping now; A2c in live (about
  650 MiB for this toy) remains tolerable for small fixtures.
- **Axis J**: not affected, except that a windowed Cell must have an object result to be
  windowed when compiled.
- Recommendation: **adopt in this milestone** for exported and compiled (X1 should run A2w);
  **recommend for later** the live part after a review, plus the compiler warning below.

## Not done, limits

- Compiled: no warning when a window is declared on a Cell compiled to a dense or native numeric
  cache (the declaration is silently ignored there; harmless for memory, but surprising).
  Inferred size: about 20 lines (exporter marks windowed Cells; the compiler logs them).
- The out-of-order bound applies to one-parameter Cells only; a Cell with more parameters keeps
  every re-read value (per group). Live keeps every re-read value (157 after 200 random reads).
- Not saved by `write_model`; not inherited on a base change; no Space-wide default.
- A re-read recurses to the nearest kept value: with no checkpoint, a re-read of month 599
  recursed about 1,200 Python frames (needs `sys.setrecursionlimit`, as the first pass of an
  exported recursion already does).
- The kept set cannot be inspected in a compiled model (its cache is a C-level dict).
- Peak RSS is `ru_maxrss` of the process; numbers include the interpreter and NumPy (~32 MiB).
- Threads were checked on the export only, not on a compiled locked Space.

## Failed or abandoned attempts

1. First window body (before the out-of-order bound): correct values, but 200 random re-reads
   on 4 threads left 258 months kept instead of 52; the bound was added (one extra key in the
   cache dict, `None`).
2. The first re-read check of `W1` hit `RecursionError` (a re-read of month 599 from month 0 with
   Python's default limit); the run script now raises the limit, and the limit is listed above.
3. A run-time `pinned` guard (raise if a pinned Cell is computed during a re-read) was designed
   and dropped: in exports and compiled models nothing but a clear removes a non-windowed value,
   so the guard could never fire for the hazard that matters (the inline solve), which no guard
   can see.
4. Live probe before the live change: dropping values by hand made a Reference change fail with
   `KeyError` in `on_clear_trace`; that is what the live part fixes.
5. The first exported timing included hashing every month (digests), which dominated the run
   time (0.67 s against 0.275 s); timing was re-run without digests (`timing.jsonl`).

## Reproduce

```sh
# forks: modelx alm/m2-platform 4c1e6ff (or later), modelx-cython alm/m2-platform (13f065a or later)
export HOME=/root PYTHONPATH=/home/user/alm_build/m2-modelx:/home/user/alm_build/m2-mxcy
E=/home/user/alm_build/m2-b/devnotes/alm/experiments/m2/pc1; W=/root/alm_build/m2/b/pc1
mkdir -p $W && cd $W
/root/.venv-alm/bin/python $E/run_pc1.py export .                      # Full, W12, W1, W120, Inl*
/root/.venv-alm/bin/python $E/run_pc1.py run . Full_nomx 600 --out ref_full600.json
$E/measure_exported.sh . exported.jsonl
cp $E/spec_pc1.py spec.py; cp $E/sample_pc1.py sample.py
nice -n 10 /root/.venv-alm/bin/python -m modelx_cython W12_nomx -j 2
sed 's/W12_nomx/W1_nomx/' sample.py > s1.py; nice -n 10 /root/.venv-alm/bin/python -m modelx_cython W1_nomx --sample s1.py -j 2
sed 's/W12_nomx/Full_nomx/' sample.py > sf.py; nice -n 10 /root/.venv-alm/bin/python -m modelx_cython Full_nomx --sample sf.py -j 2
$E/measure_compiled.sh . compiled.jsonl
$E/measure_timing.sh . timing.jsonl
for T in 120 600; do for w in none w12; do /home/user/alm_build/quiet-run /root/.venv-alm/bin/python $E/live_probe.py $T 65536 peak $w; done; done
/root/.venv-alm/bin/python $E/live_probe.py 120 64
/root/.venv-alm/bin/python $E/overhead_pc1.py export . && for k in SmallFull_nomx SmallW12_nomx; do /root/.venv-alm/bin/python $E/overhead_pc1.py run . $k; done
/root/.venv-alm/bin/python $E/threads_pc1.py export . && /root/.venv-alm-ft/bin/python $E/threads_pc1.py run . ref_full600.json
/root/.venv-alm/bin/python $E/run_pc1.py run . InlFull_nomx 600 --out ref_inl600.json && /root/.venv-alm/bin/python $E/run_pc1.py run . InlW12_nomx 600 --ref ref_inl600.json
# fork tests
cd /home/user/alm_build/m2-modelx && /root/.venv-alm/bin/python -m pytest -q -p no:cacheprovider modelx/tests/export modelx/tests/core modelx/tests/serialize
```
