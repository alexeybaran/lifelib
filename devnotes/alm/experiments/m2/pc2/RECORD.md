# PC2 + PC3 A compiled block as a component of a live and an exported model

| | |
|---|---|
| Plan reference | PLAN-M2 v7 §6 axis J (J1 to J4), axis A (A2s), axis K (PC2, PC3); P0 item B1 |
| Worker, dates | worker B, 2026-12-08 |
| Branches and commits | lifelib `alm/m2-b` (this folder); modelx-cython `alm/m2-platform` 2bcf366 (PC2), 52ed2a8 (tests for PC3), on 13f065a; modelx `alm/m2-platform` c9b11dd (PC3), 1a8e836, 0df12a3, 3ceb3a6, 1b82902, on cf0da32 |
| State | done: pass |

## Question

PC2: can a compiled block (liability Cells over model points and months) be used from another
model, live or exported, with its inputs bound from a mapping and a step input (the credited
rate of month t, computed by the host from its own state at t-1) written month by month, and
give the same values as the same block compiled inside the whole model? At what cost per call?

PC3: does an exported model recompute after a Reference changes (critique PC3: P-FIX defect 6,
"exported models keep stale values after a Reference change")? Verify the defect; fix it.

## Pass condition (fixed before running)

1. The host with the block as a component (live, exported, and a plain Python loop) gives asset,
   liability cash flow and credited rate for months 0 to 600 equal to the whole model compiled
   as one (J1) — bit-equal expected, since the arithmetic is the same.
2. Changed inputs give fresh values: after a host Reference and the block's inputs change, the
   values equal a fresh instance given the new inputs first (PC3), in live and exported.
3. The per-month call overhead of the component is measured.
4. The platform diff is given with line counts; the fork's suites pass.

## Setup

- Toy (`model.py`): `Liab` holds 2,000 model points; scalar Cells `pol(i,t)`, `av(i,t)`,
  `death`, `surr`, `premcf`, `qx`, and `net_cf(t)`, `reserve(t)` summing over points; its
  `cred(t)` is the step input `rates[t]` (block) or the host's `A.cred(t)` (whole model).
  `Asset` (host): `cred(t)` depends on `asset(t-1)` through `tanh`; `asset(t) = asset(t-1) *
  (1 + ret(t)) + liab_cf(t)`; `liab_cf(t)` is `L.net_cf(t)` (whole) or
  `blk.step(t, rates=cred(t))[0]` (component). The two models differ in these two one-line
  formulas only.
- Compiled with mx2cy at 13f065a + 2bcf366 from 20-point exports (`export_small.py`), ranges
  declared to 2,000 points and 600 months (`spec_pc2.py`, `require_declared_ranges`), inputs
  bound at run time for 2,000 points (`bind_mapping`). Build logs `results/build_block.log`,
  `results/build_whole.log` (7 s and 8 s; verified).
- Runs (`run_pc2.py`, one mode per process): `whole` (reference, J1); `blockonly` (bare compiled
  block, rates of `whole` written into the bound array); `loop` (plain Python month loop with the
  host formulas, stepping the Component: J4 under A2s); `live` (live modelx host holding the
  Component as a Reference); `exported` (that host exported and imported); `stepcost`;
  `pc3`, `pc3live`. Timings under `quiet-run`, 3 repeats (`measure_pc2.sh`) and an interleaved
  in-process benchmark, minimum of 7 (`bench_pc2.py`).
- Python 3.13.18, Cython 3.3.2, gcc; `/root/alm_build/m2/b/pc2/` holds the builds (regenerable).

### Design (part of the setup: the platform change under test)

**PC2, in modelx-cython (2bcf366, 4 files, +246 / -2):**
- `binding.bind_mapping(model, {space: {name: value}})` (+52 lines): binds a compiled model's
  inputs from a mapping, through the existing `bind` checks (declared ranges, types).
- `component.Component(package, space, inputs, step_inputs, outputs)` (new, 94 lines): one
  compiled instance with inputs bound; `step(t, **values)` writes month t of each step input
  (an ordinary array Reference of the block, so the compiled code is unchanged) and returns the
  outputs at t. Months are stepped in order after the first (`StepOrderError`). Writing a month
  again with another value (the host recomputed after its own input changed) starts a fresh
  instance that keeps the months before t (`resets` counts it). `rebind(**inputs)` replaces
  inputs. It pickles as its arguments (no values), so a live model holding it as a Reference
  exports as usual and the export imports the compiled package by name.
- `cli._strip_export_hooks` also strips `BaseModel.__setattr__` (added by PC3) from the runtime
  copy that is compiled (+3 / -2).
- `tests/compiled/test_component.py` (97 lines).

**PC3, in modelx (c9b11dd: 5 files, +184 / -14; 1a8e836: +8 / -8; 0df12a3: 3 files,
+40 / -32, mostly tests; 3ceb3a6: +2 in `_mx_sys.py`, the 0df12a3 `test_slots.py` edits reverted; 1b82902: +56 / -4;
in all, from 4c1e6ff: 6 files, +271 / -39, of which code `_mx_sys.py` +138, `exporter.py` +12,
`api.py` docstring 17 lines):** an exported model has no dependency graph, so a
Reference set on a loaded model clears every computed value of the model (Cells caches,
ItemSpaces, `collect()` results of every static Space; inputs given as values are kept), as live
modelx would clear the dependents. Setting the object a Reference already holds clears nothing.
- `_mx_sys._mx_clear_model(model)` does the clear, each Space under its lock if locked.
- A Reference set on a static Space: at load, each static Space gets a subclass of its class
  whose `__setattr__` clears; the subclass reports the original class as `__class__`, so
  ItemSpaces (made with `_mx_base.__class__(self)`) are of the original class and pay nothing.
  It also pickles and copies as the generated class (a copy is not watched), reports the
  generated class's `__slots__`, and clears only for a built static Space. A compiled runtime
  (where modelx-cython strips the model's `__setattr__`) watches nothing.
- A Reference set on the model (`BaseModel.__setattr__`): also copied into the Spaces that read
  it; the exporter writes `_v_model_refs_<Space>` lists for that (they were never updated
  before: a model-level Reference set on an export did not reach Space formulas at all).
- References assigned while loading change nothing (a counter around `_mx_assign_refs`).
- `export_model`'s docstring states the new contract.

## Results

Equality (verified; `results/pc2_*.json`, `results/timing.jsonl`, 3 repeats each):

| Run | asset 0..600 | liab_cf 0..600 | cred 0..600 | other |
|---|---|---|---|---|
| `loop` (Python host loop + Component, J4/A2s) | bit-equal | bit-equal | bit-equal | `reserve(600)` bit-equal |
| `live` (live host, Component as a Reference) | bit-equal | bit-equal | bit-equal | 0 resets |
| `exported` (that host exported) | bit-equal | bit-equal | bit-equal | 0 resets |
| `blockonly` (bare block, rates of `whole`) | — | bit-equal | — | |

PC3 (verified; `results/pc2_pc3_before_fix.json`, `pc2_pc3.json`, `pc2_pc3live.json`):

| | exported, cf0da32 | exported, with PC3 | live modelx |
|---|---|---|---|
| `asset(600)` before | 529,557,613.20 | 529,557,613.20 | 529,557,613.20 |
| after `Asset.a0 = 4e8` | 529,557,613.20 (**stale**) | −81,675,242.66 | −81,675,242.66 |
| equal to a fresh instance given `a0 = 4e8` first | no | yes | yes |
| Component resets on the change | 0 | 1 | 1 |
| after the block's Reference is replaced (lapse 0.006) | 529,557,613.20 (**stale**) | −175,094,493.58, equal to fresh | equal to fresh |

The reset count shows the mechanism: the host recomputes `cred(t)` with the new `a0`, steps the
block with another rate for a month already stepped, and the Component starts a fresh instance.

Time per month (in-process, interleaved, minimum of 7 runs of 600 months, loadavg 1.36 at
start; `results/bench.json`): whole compiled model 904 µs; bare block 878 µs; Python loop
stepping the Component 909 µs. Process runs (3 repeats, minimum, `results/timing.jsonl`):
whole 0.550 s, blockonly 0.633 s, loop 0.690 s, live host 0.614 s, exported host 0.597 s (the
spread between repeats is up to 0.2 s on the shared machine, so these differences are noise
except as an upper bound). Verified.

Cost of the Component itself (`stepcost`, minimum of 20 passes of 600 cache-hit months,
`results/pc2_stepcost.json`, `timing.jsonl`): `step(t, rates=...)` 0.83 to 0.85 µs per call;
the bare compiled `net_cf(t)` 0.035 µs. So the component costs about 0.8 µs per month per
block, against about 900 µs of work per month in this block (0.1 %). Verified.

PC3 cost (`setattr_cost.py`, 20,000 ItemSpaces each computing two Cells without parameters and
one with; minimum of 5; `results/setattr_cost.jsonl`, `setattr_cost_v2.jsonl`): a first design
with `__setattr__` on every exported Space cost 5.37 and 5.52 µs per ItemSpace against 2.08 and
1.96 on cf0da32 (+165 %); the watched-subclass design costs 2.18 and 2.08 against 2.11 and 1.97
(+3 % and +5 %, within the run-to-run spread). Verified.

Fork suites (verified, ran) at the final commits (modelx 1b82902, modelx-cython 52ed2a8):
- modelx `modelx/tests/export`, `core`, `serialize`: 2145 passed, 7 skipped, 1 error
  (`results/modelx_suite4.txt`); the error is a session-fixture teardown (`KeyError` closing a
  model already closed) that was also there before PC3 (PC1-only run); inferred unrelated.
- modelx-cython `tests/compiled` (all): 120 passed (`results/mxcy_compiled3.txt`).
- modelx-cython `tests` without `compiled/`: 432 passed, 8 skipped (`results/mxcy_unit3.txt`).
- Earlier runs that failed are kept: `modelx_suite1.txt` (8 failed), `mxcy_suite.txt` (1),
  `mxcy_compiled.txt` (2), `mxcy_compiled2.txt` (2); see "Failed or abandoned attempts".

PC3's tests:
`modelx/tests/export/test_reference_clears.py` (4 parametrised tests, with and without slots,
locked: a Space Reference, a child Space's Reference, a model Reference, a fresh instance); they
fail on cf0da32 (verified).

## Result against the pass condition

| # | Condition | Result |
|---|---|---|
| 1 | component equal to the block compiled whole | **pass**: bit-equal over 601 months in the Python loop, the live host and the exported host |
| 2 | changed inputs give fresh values | **pass** with PC3 (exported was stale before: defect verified); live passes on cf0da32 already |
| 3 | per-month overhead measured | **done**: 0.8 µs per `step` call; process and in-process totals equal within noise |
| 4 | diff with line counts; suites | PC2: modelx-cython 4 files +246 / -2, plus 2 test files +15 / -4 for PC3's contract; PC3: modelx 6 files +271 / -39 (code ~150 lines). Suites **pass** at the final commits, with the one pre-existing modelx teardown error |

## What this means

- **Axis J**: J2 (a compiled block as a component of a live model) and J3 (of an exported model)
  work, with the same values as J1 and an overhead of about 1 µs per month per block. J4 (a
  plain Python loop stepping compiled blocks) is the same mechanism without a host model. The
  choice among J1 to J4 can be made on other grounds (build time, testability, who owns the
  month loop); the platform does not force J1. The step-input pattern needs the host to pass
  values month by month, which is the A2s step contract's shape.
- **Axis A**: under A2s the Component is the step function of a compiled block (state inside the
  compiled instance, month t stepped after t-1); under A2c/A2w a host Cell calls `step` as here.
- **PC3 changes a documented contract**: exports now clear on a Reference set. Two existing modelx
  tests asserted the opposite and were updated (see "Failed or abandoned attempts"). A Reference
  set during a calculation is not supported (as in live modelx). A compiled model has the hook
  stripped: Reference sets on a compiled model still do not clear (its inputs are bound, or a
  Component is rebound); this is now the only runtime where a Reference set is silently stale.
  Verified: modelx-cython's `test_compiled_contract.py` runs one probe on the export and on the
  compiled package; after `Base.offset = 99.0` the export now gives 99.5 and the compiled
  package the old 10.5. The probe now states that difference. Closing it needs a clear in the
  compiled runtime (not designed).
- Recommendation: **adopt in this milestone** (PC2 Component and `bind_mapping`; PC3 clear),
  both marked experimental in the forks until X-tests use them.

## Not done, limits

- Components with several step inputs, outputs that are arrays, or blocks stepped by two hosts
  were not tried (the code handles several names; not tested beyond the unit test).
- A Component's reset recomputes from month 0 on demand; on a host input change late in the
  projection this costs a full block run (inferred; it is the same as a live clear).
- PC3 clears the whole model, not just dependents: correct, but a Reference set in a loop of
  scenarios costs a full recomputation each time (that is what a fresh instance costs anyway).
- PC3's watched subclass is visible to `type(space)`: code that patches or inspects
  `type(static_space)` sees a subclass private to that Space (ItemSpaces are not affected);
  `space.__class__` returns the generated class, and the subclass reports the generated
  class's `__slots__`. Tests that patched `type(e.P)` were changed to `e.P.__class__`; a
  monkeypatch on `type(static_space)` does not reach ItemSpaces.
- Compiled models: Reference sets do not clear (above).
- A copied or unpickled export: its static Spaces are not watched, so a Reference set on one of
  its Spaces does not clear (a model-level Reference set still does). Re-watching on unpickle
  is not done (about 5 lines, inferred).
- Timing on a shared 4-core machine; numbers are minimums, with the load average recorded.

## Failed or abandoned attempts

1. `numpy.tanh` in the exported host was not resolvable (the formula's `np` was not a Reference
   of the Space); the toy uses `math` as a module Reference.
2. The first Component required month 0 to be stepped; the host never steps month 0
   (`asset(0) = a0`), so every run raised `StepOrderError`. The first step may now be any month.
3. Writing a month that held NaN counted as a change and reset the block; NaN history now
   counts as not set.
4. PC3, first design: `__setattr__` on the exported `BaseSpace`: correct, but +165 % per
   ItemSpace (above); replaced by the watched subclass.
5. PC3 golden-export tests failed because every Space got a `_v_model_refs_` line; it is now
   written only when non-empty and the golden file was regenerated (only `ConstExample`
   changes).
6. A compiled final Space class raised `TypeError` from the subclass creation, outside the
   guard (fixed in 1a8e836).
7. The first full modelx suite run after PC3 (1a8e836; `results/modelx_suite1.txt`) had 8
   failures: 2 tests asserted the old contract (a reassigned `collect()` domain does not clear an
   export; a repeated read of an equal new tuple returns the cached result), 4 patched
   `type(e.P)` (the watched subclass, see limits), 2 read `type(space).__slots__`. Fixed by the
   same-object rule (no clear when the Reference is set to the object it holds), tests updated
   to the new contract and to `__class__` (0df12a3).
8. modelx-cython's suite then showed 3 more (`results/mxcy_suite.txt`, `mxcy_compiled.txt`):
   `bind` read `type(space).__slots__`, which was `()` on the watched subclass, and silently
   bound nothing (`test_compile_small_run_large`: 17.99 instead of 11,269,847.43): a wrong
   number with no error, the worst kind. Fixed by giving the subclass the generated class's
   `__slots__` (modelx 3ceb3a6; the 2 `test_slots.py` edits of 0df12a3 reverted, they
   pass unchanged). `test_compiled_contract.py` asserted the old no-clear contract for the
   export (see "What this means"); `test_samples.py::test_locked_spaces` asserted the text
   `_mx_lock` is absent from an unlocked export's runtime, which `_mx_clear_model` now names
   (it takes a Space's lock only if the Space has one); the check now skips that function.
   These two test edits are modelx-cython 52ed2a8 (2 files, +15 / -4).
9. The full compiled modelx-cython suite then failed 2 tests (`results/mxcy_compiled2.txt`):
   pickling and copying a compiled package built with heap types (`CYTHON_USE_TYPE_SPECS=1`),
   whose classes accept `__class__` assignment and so had been watched: "args[0] from
   `__newobj__` args has the wrong class" and "Can't pickle `_c_Data`: it's not the same object";
   and a class derived from `type(space)` reported the generated class as its `__class__`.
   Fixed in modelx 1b82902 (reduce with the generated class; `__class__` reports it only for
   the watched instances; the hook clears only for a built static Space; a compiled runtime
   watches nothing), with a new test `test_watched_space_class_pickle_and_copy`.
   The watched-subclass design has now needed four fixes for ways `type(space)` leaks
   (`__slots__`, patching, pickling, derivation); more may exist in code not covered by the
   suites (inferred). The alternative, a hook on every exported Space (attempt 4), leaks
   nothing but costs +165 % per ItemSpace.

## Reproduce

```sh
export HOME=/root PYTHONPATH=/home/user/alm_build/m2-modelx:/home/user/alm_build/m2-mxcy
E=/home/user/alm_build/m2-b/devnotes/alm/experiments/m2/pc2; W=/root/alm_build/m2/b/pc2
mkdir -p $W && cd $W && /root/.venv-alm/bin/python $E/export_small.py .
cp $E/spec_pc2.py spec.py; cp $E/sample_block.py $E/sample_whole.py .
nice -n 10 /root/.venv-alm/bin/python -m modelx_cython LiabBlock_nomx --sample sample_block.py -j 2 > build_block.log 2>&1
nice -n 10 /root/.venv-alm/bin/python -m modelx_cython Whole_nomx --sample sample_whole.py -j 2 > build_whole.log 2>&1
for m in whole blockonly loop live exported stepcost pc3live; do /root/.venv-alm/bin/python $E/run_pc2.py . $m; done
rm -rf HostPC3_nomx; /root/.venv-alm/bin/python $E/run_pc2.py . pc3   # with modelx at cf0da32 on PYTHONPATH: the "before" run
$E/measure_pc2.sh . timing.jsonl
/home/user/alm_build/quiet-run /root/.venv-alm/bin/python $E/bench_pc2.py . 7 > bench.json
mkdir -p setattr && for tag in base1 pc31; do /root/.venv-alm/bin/python $E/setattr_cost.py setattr $tag; done  # PYTHONPATH switched between /home/user/modelx and the fork
```
