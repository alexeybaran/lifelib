*Returned by the experiment agent; saved verbatim by the orchestrator.*

## Recommendation: Option B, with D as the way to contribute upstream

Use BondPortfolio for the step from contract to dated cash flows, and as the oracle. Run repeated valuation and risk through our own batch kernels, reading its prepared flows (the `Legs` arrays). Keep its contract schema, conventions and test discipline as they are. Deviate only on the valuation engine, per-unit quantities, cohorts created during a run, scenario arrays and several curves per date.

**REPORT.md was not written.** The tool policy blocks report files from this agent. The full report text is below: please save it as `/home/user/lifelib/devnotes/alm/experiments/x-upstream/REPORT.md`.

Code, raw results and `rerun.sh` are in that directory.

Three results decide it:
1. **Exact match.** My batch kernel (474 lines of Python-authored Cython) reads BondPortfolio's own flow arrays and curve inputs. It gives bit-identical results to the model's `npv(b)` on all 130,000 of 130,000 bond-points, on every one of the four compiled builds.
2. **Speed: the kernel is 15–31 times faster than the compiled model on the same work.**
   - The kernel takes 0.58–0.64 µs per bond-point, about 20 ns per live flow.
   - The model takes 9.0 µs on our baseline modelx-cython and 18.0 µs on the released 0.1.0.
   - Both ran back to back in one process under the lock.
   - Workload: 10,000 bonds × 13 dates × 1 scenario, 31.8 live flows per bond-point, load 2.6.
3. **Its design does not fit our unit economics (§3).**
   - Each (scenario, date) is a separate model item: one curve, no shock dimension.
   - Each item has a fixed creation cost (about 3–5 ms provisionally, on released builds).
   - Array sizes are fixed when the model is compiled (at most 12,000 bonds).
   - The bond universe is fixed once the flow arrays are built.
   - Key-rate risk for 10,000 bonds × 15 shocks would take about 1.35 s on the model (best build), against a 25 ms budget. The kernel would take about 90 ms, which is still 3.6 times over budget.

---

# X-UPSTREAM — BondPortfolio vs our asset/ALM design (REPORT)

## 1. What it is and where it is going

**Scope.** Version 1 (plan phases 0–5) is done:
- Instruments: fixed-rate and zero-coupon bonds.
- Schedules: Backward generation only.
- Calendars: NullCalendar, TARGET, UnitedStates (Settlement, GovernmentBond).
- Day counters: Act/360, Act/365F, and three 30/360 variants.
- Curves: zero curve, flat forward, and a spread on top of either.
- Outputs: NPV, settlement value, dirty and clean price, accrued interest, z-spread and yield solves, durations, convexity, BPV, YVBP, and cash flows bucketed between valuation dates.

**Plan from phase 6.** More schedule rules, ex-coupon, amortizing bonds, ActualActual, more calendars, "bond chunking", and "scenario-dependent flows (calls, defaults, trading)".

**What is not planned.** Nothing on floaters, swaps, FX, multi-currency, portfolio actions, rebalancing, liabilities or ALM. pureql itself covers only QuantLib's fixed-rate bonds.

**Design principles.**
- Every formula is transcribed from pureql statement by statement, with provenance comments enforced by lint tests.
- Results must equal pureql exactly in modelx, export and compiled modes.
- Everything is in Cells: no external kernels, and no import of pureql or QuantLib.
- Speed is to come from improving modelx-cython, not from restructuring the model.

**Structure.**
- Spaces: `Data`, `Lib`, `Dates`, `Bond[b]`, `Legs`, `Proj`, and `Valuation[scen_id, t]`.
- `Legs` holds every bond's flows in one CSR layout: `cf_lo`, `cf_date`, `cf_amount`, the notional schedule `ns_*`, and per-bond fields `bk_*`.
- Valuation Cells are keyed by bond `b`, flow `p`, day offset `kd` and curve node. The quantity held is the `face_amount` input.

**Scenarios.** Curve settings, nodes and spreads are CSV rows per (scenario, date), on a dense grid of dates shared by all scenarios.

**lifelib-economic.** Its G2++ and LMM generators produce deflator and P(t,T) arrays. There is no adapter between the two libraries and no plan for one.

**Memory.** One `Valuation` item is alive at a time; the driver frees it with `del` plus `gc.collect()` (mx2cy issue #4).

**What it asks of modelx-cython.** The upstream branch `bondportfolio/mx2cy-improvements` is one commit, d1d28ad, on main 0f3e564. It adds:
- typed uncached Cells (#1);
- a `compiler_directives` spec key (#2) and a `use_libm` key (#3);
- widening of {float, np.float64} argument mixes to `double` (#7);
- `param_type` overrides (#8);
- errors for reserved names (#6).

Upstream main has since merged a reworked #1 (PR #54).

**Against our baseline.**
- Our baseline contains upstream main, so it has #1.
- It compiles `math.exp` to native calls, including the two zero-curve sites the branch leaves as Python calls (#10). I checked this in the generated `_mx_classes.py`.
- It fixes #4: the compiled memory test skips with "items were freed without the cyclic collector".
- It has no equivalent of `compiler_directives`, `param_type` or the reserved-name check.
- A trial merge of d1d28ad into our HEAD, in a scratch worktree, conflicts in 8 source files with 50 hunks (tracer.py 19, cli.py 10, builder.py 8). I aborted it.

## 2. Measured here

Common to the table:
- Machine: 4 cores, CPython 3.13.18, gcc 13.3, Cython 3.3.2.
- Portfolio: generated, seed 1, 10,000 bonds, 408,290 flows.
- Conditions: under the lock, pinned to core 0, load 2.1–2.7, minimum of 2–3 runs.
- µs/bp is run.py's `valuation` stage per bond-point; it includes creating the item, `result_frame`, and `del` + `gc.collect()`.
- "Flows µs/bond" is the inputs/Legs/limits stage per bond: reading the CSVs, checks and generating the flows.

| Build | modelx-cython | L1, 10k×13×1 (µs/bp) | L2, 1k×13×1 (µs/bp) | npv only (µs/bp) | Flows (µs/bond) | Peak RSS L1 / L2 (MB) |
|---|---|---:|---:|---:|---:|---:|
| rel | PyPI 0.1.0 | 29.3 | 269.7 | 18.0 | 163–175 | 469 / 203 |
| bp | branch d1d28ad | 23.4 | 192.4 | 14.7 | 154–157 | 471 / 203 |
| bp+both | branch + `infer_types` + `use_libm` | 22.3 | 150.5 | 12.6 | 134–139 | 471 / 203 |
| base | our `pr/collect-10` HEAD | **15.5** | **114.4** | **9.0** | 160–164 | 482 / **144** |
| export | none | 105–109 (1k bonds) | — | — | 430–470 | 122 |

Upstream's own figures are 12.8 µs (L1) and 82.2 µs (L2) on an i7-12700KF, on a 10k × 121 × 2 grid; the machine and date grid differ from ours.

**Builds.** All four compile and pass upstream's type audit of the generated `.pxd` files.
- The released build leaves all 52 uncached Cells untyped.
- The baseline warns that 14 caches exceed its dense-cache ceiling of 65,536 entries and go to the hash store: `zdisc(p)`, `ystep(p)`, `Dates.*(d)` and `is_business_day`.
- Even so, the baseline is the fastest build and uses the least memory.

**Outputs.** The CSV outputs are byte-identical across all builds and export (SHA-256 over 31 runs, 3 input sets).

**Upstream's default test suite**, run with released modelx, directory by directory: 843 passed, 8 failed. A whole-suite session was killed for lack of memory at 2.7 GB in the shared cgroup, hence the split.
- All 8 failures compare against frozen golden values: 2 in pv, 2 in future, 4 in analytics (z-spread round trip).
- In every one, **pureql itself on Linux differs from the golden** by 1–3 ulp, and the model equals live pureql. Example: `108.4123062052001` here against the golden `…20007`.
- So the goldens are Windows/MSVC values, and "bit-exact" holds per platform.

**Mode parity.**
- `-m compiled`, one test per process to bound memory: 17/17 passed on rel, bp and bp+both. On base, 16 passed and 1 skipped because issue #4 is fixed. Whole sessions were killed at 4–9 GB.
- `tests/modes` + `tests/lint` on our baseline modelx (export == modelx): 71 passed.
- `-m oracle` against QuantLib 1.41 at the T2 tolerance (relative 1e-12): 64 passed.
- quantlib-migration cloned publicly, so the pureql oracle tests ran.

## 3. The batch kernel on BondPortfolio's prepared flows

`kernel/bpkernel.py` is written in Cython's pure-Python mode. The annotated output shows no Python interaction in the hot path.

**What it reads.**
- Flow arrays: `cf_lo`, `cf_date`, `cf_amount`, `cf_ex_date`, `bk_spread_idx`.
- The curve and spread arrays from `Data` for each (scenario, date).

**What it re-implements.**
- The curve day counters, including 30/360 through year/month/day tables.
- Zero-curve setup: node conversion, slopes, `locate`, flat-forward extrapolation.
- Flat forward, and the five InterestRate compoundings.
- The spread round trip, without the algebraic shortcut.
- The occurrence flags R, T and F, the ex-coupon skip, expiry and the range check.

It keeps the model's operation order and caches curve values per day offset.

**Two variants, for reference:**
- *memo* also caches per (day offset, spread id);
- *cont* uses D(t)·e^{-zt}. This is not QuantLib's convention.

| Build | Bit-equal | Model npv (µs/bp) | Kernel (µs/bp) | Ratio | Kernel memo | Kernel cont | Load |
|---|---|---:|---:|---:|---:|---:|---:|
| rel | 130000/130000 | 18.01 | 0.58 | **31.3** | 0.37 | 0.24 | 2.7 |
| bp | 130000/130000 | 14.74 | 0.59 | **24.9** | 0.36 | 0.22 | 2.6 |
| bp+both | 130000/130000 | 12.63 | 0.64 | **19.9** | 0.43 | 0.26 | 2.7 |
| base | 130000/130000 | 8.99 | 0.61 | **14.8** | 0.40 | 0.26 | 2.6 |

An earlier locked pass at load 4.9–6.0 gave ratios of 13.8–34.8. Kernel times include building each item's market context in Python.

**What the comparison shows.**
- **The gap is all representation, since the answers are identical.** Keeping every formula as a scalar Cell still costs 15× on our best compiler: cache checks on every call, C-array reads per bond, flow and day offset, and building each item.
- **"cont" is not a valid shortcut.** It changes values by up to 57% relative wherever the spread is not quoted continuously compounded.

**Fidelity the fast path took from BondPortfolio.** Everything that defines the dated flows: schedules, calendars and business-day adjustment, coupon amounts under accrual day counters, redemptions, the notional schedule and leg order.

**Fidelity it would still need for prices.**
- Settlement dates per item; BondPortfolio could export these as a small table.
- Notional at settlement, which is already in `Legs`.
- Accrued interest, using the coupon day counters.
- The yield and z-spread solvers with stepwise time.

That is roughly 1,000 more lines of transcription. The ALM needs NPV and curve risk, not bond-yield analytics.

## 4. Fit to our use cases

| Use case | BondPortfolio | Why |
|---|---|---|
| Repeated valuation, funding trials, many scenarios and dates (§3) | Conflicts at scale | Unit values don't depend on quantity, so it could fill V once per path. But it costs 9–18 µs per bond-date against 0.6 µs, plus each item's fixed cost. |
| Key-rate risk | Conflicts | Each shock has to be an extra "scenario" on the dense grid. Its risk measures are yield-based, not curve key-rate. |
| Evolving universe, cohorts, candidate pools (§4.2a) | Conflicts as is; could be extended | `Legs` is built once from `bonds.csv`. Compiled sizes are fixed. Exported models never invalidate caches. |
| Floaters, derivative legs | Out of scope | No fixings or indices, and none planned. |
| Multi-currency | Conflicts | One curve per (scenario, date), no currency column. |
| ABS in Cells, portfolio recursion, rebalancing | Absent | It values and buckets flows only. `Proj` buckets could serve as R rows. |
| Bermuda nested valuation | With extension | One `Valuation` item per inner path and month works, at full per-item cost. |
| Contract to dated flows, conventions, oracle | **Fits well** | Bit-exact with pureql and within T2 of QuantLib, tested extensively. |

## 5. Options

| Option | For | Against | Cost and divergence risk | What must be true |
|---|---|---|---|---|
| **A** Build on BondPortfolio and extend it | One code base, aligned with upstream, shares compiler gains | 15–31× slower per valuation. Cohorts, per-currency curves, shocks, units and floaters all change its core contract. All-in-Cells rules out a batch kernel. | High; likely to end in a fork | fumitoh accepts these changes, and the compiler closes a 15× gap |
| **B** Flows and oracle from BondPortfolio; our kernels value its `Legs` | Reuses the hard part exactly; measured 15–31× faster; matches choice C1(a) | Two layers to keep in step; generating flows costs about 150 µs per bond | Low to medium; divergence limited to the `Legs` interface | `Legs` becomes a stable contract, and flows can be generated per contract table |
| **C** Independent asset layer, BondPortfolio only as a test oracle | Full freedom | Re-implements validated calendars, schedules and day counts; two vocabularies | Most duplication; drifts from upstream | — |
| **D** Contribute our kernels and portfolio layer to lifelib-assets | One home for everything | Contradicts its "everything in Cells" principle; ALM is outside its scope | Depends on fumitoh | He wants an optional fast path |

**Licensing.** BondPortfolio's Space files are BSD-3-Clause, derived from QuantLib through pureql. The rest of the project is MIT.
- Calling BondPortfolio, or reading its `Legs`, does not make our code derived.
- A kernel that reproduces its zero-curve, spread or InterestRate formulas bit for bit is derived. My `bpkernel.py` is one.
  - It must carry the QuantLib notice in the source and in any wheel, plus the non-endorsement clause.
  - BSD-3 is compatible with MIT (lifelib) as long as the attribution is kept.
- Textbook continuous-compounding kernels need no notice.
- BondPortfolio's own legal question (QLM §6.10) is still open.

**Deviations I recommend:**
1. Repeated valuation and risk run in batch kernels over prepared flows (C1(a)), not in one model item per date.
2. Flows are per unit (face = 1) and fill the R, V and K matrices; holdings live in Portfolio.
3. `Legs` per cohort, created during the run.
4. `ScenarioSet` arrays with curve roles per currency, plus an adapter that writes BondPortfolio's `curve_params` and `curve_nodes` CSVs for oracle runs.
5. Floaters and derivative legs in our own `FloatBook`, until pureql covers them.

**What to adopt from upstream, as is:**
- The `bonds.csv` columns and names.
- QuantLib's integer date serials, pureql enum codes, and tri-state flags.
- The occurrence roles (ENGINE, SETTLE, EXPIRY with R, T and F), T+n settlement and forward start.
- `market_value = npv`, and the roll-forward identity against the period buckets.
- The `Legs` CSR column names as our `FixedBook` fields.
- The test strategy: exact match against an oracle, T2 against QuantLib, compiled == export == modelx, lint tests, and **golden values kept per platform**.
- The docs layout (README, DECISIONS, plan, model-contract, performance, technical-notes) and `run_summary.json`.

**Placement.**
- Keep lifelib-assets as a separate repository. It carries BSD-3 files, needs Python ≥ 3.13 and its own build tools, while lifelib's CI runs Python 3.10–3.14 with modelx as the only dependency.
- Draft the ALM templates as a lifelib `alm` library in a mirror repository, the route lifelib-economic took.
- Ship the kernels as their own wheel (C12), using lifelib-assets for tests and, once it has an API, for generating flows.

## 6. Questions for fumitoh

1. Will lifelib-assets merge into lifelib, or stay a separate project? How would its Python ≥ 3.13 requirement and BSD-3 files be handled?
2. Can `Legs` become a stable public contract? Could flows be generated from a contract table without a fresh model instance and a CSV directory, for cohorts created during a run?
3. Would you accept an optional batch-kernel fast path for NPV and risk on `Legs`? It is bit-exact here and 15–31× faster.
4. Is "bit-exact" meant per platform? The Windows goldens fail on Linux for pureql itself.
5. Are several curves per (scenario, date) for currency and CSA, a shock dimension, and per-unit valuation in scope?
6. Does quantlib-migration plan floating coupons and indices?
7. How should d1d28ad be merged relative to our `pr/collect` series, given 50 conflicting hunks? Which of its spec keys should stay, now that native math covers #3 and #10? Should the dense-cache ceiling be raised for caches keyed by flow and date?
8. Is there a planned adapter from lifelib-economic scenarios to BondPortfolio's curve inputs?
9. Is the derived-file and BSD-3 status final, given the open QLM §6.10 question?

## 7. What was not run, what failed, and uncertainties

**Not run:**
- The full 10k × 121 × 2 grid. It was started outside the lock and stopped when the protocol changed.
- Free-threaded 3.14 and multi-worker runs.
- A one-pass kernel that applies all shocks together.
- Kernels for settlement value, prices or analytics.
- The slow and perf test markers.

**Provisional numbers.** Everything in `results/runs/*` and `results/cmp_*.json` was measured without the lock, at load 8–15, and is about 2–3× slower in absolute terms. Bit-equality still held throughout: 26,000 × 3 and 260,000 × 3 bond-points.

**Failures:**
- The 8 golden-value tests (§2).
- Out-of-memory kills of whole test sessions in the shared cgroup.
- gcc pointer-type warnings in Cython's array conversion (upstream issue #9).
- The first `-m compiled` runs did not record results because `/usr/bin/time` is missing here; they were rerun.

**Uncertainties:**
- Absolute µs depend on the machine. I am inferring that upstream's i7 is roughly 1.5–2× faster per thread; I did not measure it.
- The `use_libm` build matching `math` exactly is confirmed only through byte-identical outputs on this glibc.
- The kernel's lead may shrink as dense caches and item construction improve. Our baseline already halved the gap from the released build.

---

The orchestrator can run `rerun.sh` alone to reproduce every headline number from the built artifacts, in about 8 minutes:
- `rerun.sh kernel`: about 1.5 minutes.
- `ROUNDS=1 rerun.sh run`: about 1.7 minutes per round.

Both print a compact table via `bench/table.py`. The locked results are in `results/rerun_20261201_*`.

Files are in `/home/user/lifelib/devnotes/alm/experiments/x-upstream/`:
- `rerun.sh`
- `kernel/bpkernel.py`
- `kernel/compare.py`
- `kernel/build_kernel.py`
- `bench/runbench.sh`
- `bench/table.py`
- `bench/summarize.py`
- `bench/summarize_rr.py`
- `results/headline_table.txt`
- `results/logs/` (tests, builds, audits)
