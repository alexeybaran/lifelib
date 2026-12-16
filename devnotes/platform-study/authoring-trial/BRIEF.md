# PoC 3 · Which language should own the actuarial formulas?

You are the lead engineer coordinating an independently evaluated trial for an actuarial calculation engine. **Implement and run a matched three-way compiler trial. Choose one architecture to fund next.** Deliver working code, tests, raw evidence and a short decision memo. Planning alone is incomplete.

Compare **typed Python/modelx → generated C++**, **C# with Roslyn**, and **Julia with typed Cells**. Keep the existing modelx/Cython stack as the production control. The decision concerns the source the modeller maintains and the machinery required to turn it into correct loops. A common execution backend is allowed. Give no weight to hiring supply.

## 1. Pin the experiment

Use [alexeybaran/lifelib](https://github.com/alexeybaran/lifelib/tree/f67d8deb1ee9f222c7ba2a61cf2d5b77bc20b10d/devnotes/platform-study/next) at `f67d8deb1ee9f222c7ba2a61cf2d5b77bc20b10d`, branch `codex/platform-trial-handover`. Create a clean local worktree at that commit. Preserve the existing branches and their historical evidence. Put new work under `devnotes/platform-study/authoring-trial/`. Keep commits local unless publication is separately requested.

Read `devnotes/alm/NEEDS.md`. Under `devnotes/platform-study/`, read `PLATFORM-DECISION-CRITERIA.md`, `next/{README,DECISION,ASSESSMENT,TABLES}.md`, `next/manifest.json`, `verified/contract.json` and the Roslyn and Julia READMEs in `verified/`. Use the old trial as evidence. This brief defines the new scope.

Start from the repository root in an isolated environment with trusted model code.

```bash
git rev-parse HEAD
bash devnotes/platform-study/next/replay.sh audit
bash devnotes/platform-study/next/replay.sh core
```

Check the actual SDKs first. The handover used Linux x86-64, Python 3.12, NumPy 2.3.5, SciPy 1.17, GCC 14.2 with OpenMP, .NET SDK 10.0.405 and Julia 1.13.4. Use the existing environment or locally available equivalents and record deviations. If a toolchain is missing, try to provision it within the authorized environment, continue independent work and label any remaining gap **unavailable**. Do not rank missing tools as technical failures.

Run the appendix probe on the untouched handover. Preserve its receipts and write separate acceptance tests requiring zero mismatches on the repaired paths. The old probe succeeds when it reproduces the bugs. A candidate passes only by delivering the corrected values. Preserve the 14 prior VA cases as regression controls, with the original unmodified implementation retained separately.

## 2. Give the three implementations the same job

The last trial compared different helper signatures and gave only Python an integrated repair pass. Correct both asymmetries.

| Route | Implementation to exercise | Evidence to collect |
|---|---|---|
| Python → C++ | Bind effective typed Cells from the exported model or live modelx. Reuse the planner and emitter where useful. | Show where declared types survive, which adjustments disappear and what still requires product-specific code. Distinguish exported formulas from live modelx integration. |
| C# / Roslyn | Bind actual C# methods, symbols, conversions, guards and helper calls. Extend beyond the prior added-fee expression. | Show source spans, bound calls, temporal dependencies and emitted execution. Account for compilation, live assembly handling and cross-language glue. |
| Julia | Capture complete typed Cell methods, resolve the supported calls and dispatch, and lower the same control flow. | Separate native execution from restrictions of the old 1% exporter. Show method invalidation, specialization and first-use costs. |

Give each route the same implementation opportunity. Where available, run three separate implementation agents in parallel with identical briefs, fixtures, tests and tool permissions. Give a fourth agent the independent evaluation role. Keep timing runs sequential on a quiet host. Start with **four active engineering hours per route** as a proposed ceiling, excluding common setup. Record actual work, wait time, failed attempts, tool costs where available and reusable versus route-specific changes. Apply budget changes equally. Give each route one comparable repair opportunity before freezing. Avoid eliminating a route as soon as its old adapter refuses the test.

An independent evaluator should prepare the hidden tests before implementation, keep them inaccessible to implementers and publish a hash commitment. Freeze the public test list, fixture hashes and measurement boundaries first. If roles cannot be separated, use deterministic holdouts committed before the freeze and label results nonblind.

### Common boundary

Each route owns the entire effective definitions of `expenses`, `phi_glwb`, `phi_glwb_vix`, `av_pp`, `is_wd_year`, `bonus_pp`, `lapse_wd_factor` and each introduced helper or override. Keep the rest of the VA graph and data common. Require one authoritative business definition per route. The modeller must be able to change a recursive relationship without editing a schedule, cache size, exporter, generated loop or duplicate formula.

Implement two connected checks.

1. **Native authoring and binding.** Execute the native recursive formulas against the same inputs. Expose a machine-readable account of resolved symbols, typed parameters and returns, guards, source locations, keys, lag/lead bounds, domains and dependency edges. Test actual values as well as structure.
2. **Integrated loop.** Derive month order, history, delayed evaluation and memory requirements from those definitions. Execute the full VA report. A common typed intermediate representation, unchanged surrounding graph and FP64 C++ worker are allowed. A native worker may use its own representation if it meets the same checks. Track every new adapter. No saved monthly feeds, hand-entered dependency edges, formula-specific scheduler branches, precomputed answers or manual reapproval of source hashes.

Check each boundary separately. If all three front ends preserve a float and the shared exporter truncates it, charge that defect once to the exporter. Keep every affected integrated result failed until repaired. Make one shared repair and rerun all affected routes under the same conditions. Report native-only and integrated coverage separately.

## 3. Public acceptance suite

Apply the same business edits to every route. Start each independent case from a known clean revision. Also replay the sequence in one resident session to expose stale results. Before timing, prove each positive change actually affects the intended observations and leaves its controls unchanged.

| Case | Required behavior |
|---|---|
| Baseline and lag | Reproduce the original report and the guarded one- and two-month premium fees. The original shipped lag-2 change affects 24 continuous entries on 11 policies. |
| Two helper signatures | At both 1% and 2%, test a month helper that reads the lagged premium and a scalar helper that receives the premium amount. Change only the helper coefficient between runs. Both forms must agree across the complete book. |
| Typed boundary | Preserve the fractional premium `19324.641075617797`, an Int64 ID of `2^53 + 1` and distinct Boolean values. Validate types in the bound graph and generated worker. Reject unsafe implicit narrowing or mismatched calls at the original source location. |
| Quarterly recurrence | Derive the carry from `phi_glwb_vix(k - 1)`. Retain the first executable statement with and without a docstring. Include a first-quarter 10 bp increment restricted to three positions. Run the same executable first on the two-position control and then on `next/repair.py::fixture`. The control stays unchanged. The extended book must reflect 3,824 changed values, including policy 6 month 2 net cash flow near 293.535887 instead of 268.649695. |
| Position fold | Repeat the opening credit of one unit only for three positions at month zero. The reference extended fixture changes 6,125 entries. Include a valid unseen width within the declared domain and an out-of-domain input requiring safe regeneration or rejection. |
| Annual withdrawal | Derive the original bounded annual scan, including in-force initial state, partial years and truncated horizons. Replace it with constant false, then with `is_active(t) and is_wd_taken(t)` from `next/boundary.py`. Check both `bonus_pp` and `lapse_wd_factor`. Show the annual result at its actual consumer months. Remove the manual annual replacement from the tested route. |
| Lazy evaluation | Reproduce `next/preissue.py`. A helper raises if called before cover. Policy 23 must calculate correctly without evaluating that branch. Move the lag guard into a helper. Separately weaken the guard and require a source-located failure. |
| Composition | Override one scalar reference and one inherited helper for one derived model only. Resolve the effective definition, change it back, restore a saved revision and prove isolation across two concurrent sessions. Identify any simulated inheritance. |
| Faults and identity | Inject stale source, plan and executable combinations, swapped IDs with equal numeric outputs, an FP32 worker under FP64 metadata, a missing run, duplicates, truncation, NaN and a zero exit with error flags. Reject before publishing any result. Include the failing Cell, policy and month when applicable. |

Use the same guard semantics for both helper shapes. In an active month the additions are equivalent to the following expressions. Outside cover the expense remains zero.

```python
def fee_by_month(t: int) -> float:
    return 0.01 * premiums(t - 2) if t >= 2 else 0.0

def fee_by_amount(x: float) -> float:
    return 0.01 * x

# Variant A adds fee_by_month(t).
# Variant B adds fee_by_amount(premiums(t - 2)) if t >= 2 else 0.0.
```

### Independent acceptance

Use the raw unadjusted recursive model and an independently authored business change as the numerical reference. For every original-schema report check **338,100 FP64 values and 371,910 discrete entries** including padding. Require finite values, exact reference zeros, exact decisions, IDs, integers and Booleans, and `abs(error) <= 1e-6 + 1e-10 * abs(reference)`. Independently calculate a fractional fee, a quarterly charge, a withdrawal decision and a resulting cash flow.

Separate the contractual annual result from the internal running prefix `wd_in_year`. Publish the expected meaning of that additional column for each revision before execution. Derive it independently from the ledger or declared boundary semantics. If an implementation stores no prefix, expose an equivalent diagnostic projection and check the actual consumer decisions independently. Inferring expected answers from Python bytecode constants, candidate output or generated plans invalidates the check.

Each producer must emit actual policy identities in result order, schema, axes, types, input and source revisions, plan and binary identity. Bind those to the result bundle. Test an output-row swap after computation as well as an input-ID swap. Verify expected run sets and multiplicity. A zero exit or matching digest alone cannot establish correctness.

Classify outcomes as **pass**, **safe refusal**, **wrong but quarantined**, **wrong and published**, or **unavailable**. A refusal fails required positive coverage. Publishing an incorrect result as verified disqualifies that implementation. Keep the original failing evidence even after repair.

## 4. Freeze and let an independent evaluator make the changes

Freeze all three implementations, documentation and shared tools by commit or content hash. Give each route the same two previously unseen business changes, one at a time. One must cross a helper or override boundary. The other must activate a branch absent from the shipped policies using an independently constructed book. Hold back the exact formulas and inputs until the freeze.

Allow **45 minutes per change** from reveal to a verified result. Count human or agent interventions and capture failed attempts. Only modeller-facing source and intended inputs may change. Editing the engine, adapter, optimization rules, expected results or generated artifacts invalidates that blind success. Rerun the public suite after each edit. Require a trace from one changed cash flow to the correct branch and original definitions.

If two routes remain close, use a third unseen change on a small MYGA or ULSG slice to test reuse. Keep this transfer test bounded. Record every new engine rule it requires.

## 5. Measure the cost of a correct change

For routes that pass, measure cold launch to first verified result, warm single-Cell query, live assumption change, new source edit to one checked policy, incremental and clean edits to a checked report, and recurring execution. Report first-use and resident costs separately. Include all parsing, binding, compilation, cross-language transfer and validation. Record raw samples and medians over at least five rotated trials, hardware, flags, peak memory and installed dependencies.

Use the same edited 6,647-policy VA timing book at one and four workers. Verify ordered totals independently. Track generated code, handwritten model code, reused engine code, incremental compiler code, product-specific transformations and operational components separately. Count a shared executor once. Time the actual binary used for the build result. If batch speed would change the decision, confirm using 20 balanced fresh-process pairs against the matched O3 FP64 reference. Report how many paired throughput ratios exceed 0.90. The proposed floor is 15 of 20. Do not mix the fastest build with another binary's throughput.

## 6. Choose one next investment

Publish the following comparison with links to receipts. Give separate confidence levels for correctness, transferability, ownership and performance. Identify the single unresolved question most likely to reverse the recommendation.

| Route | Native binding | Integrated public cases | Blind changes / 2 | Incorrect publications | Owned exceptions | Verified edit time | Batch speed | Decision |
|---|---|---|---|---|---|---|---|---|
| Python → C++ | | | | | | | | |
| C# / Roslyn | | | | | | | | |
| Julia | | | | | | | | |

Apply this rule in order.

1. For a qualified recommendation require all mandatory public cases, both blind changes, complete output checks and no false publication. Prefer fewer duplicated rules and product-specific exceptions, then less total model, compiler and deployment machinery, then faster verified changes. Use measured recurring cost to resolve consequential trade-offs. Explain whether one language or a shared worker reduces total ownership.
2. If no route qualifies, retain the incumbent in production. Still choose one concrete next investment by verified coverage, isolating the smallest common or route-specific remaining defect. If the result depends on an unavailable contender, say how it could reverse. Do not award the win to the only route that received engineering work.
3. Keep the official owner score separate. No formal production winner without G1–G4 and the outstanding nested DV01, rebalancing, funding, deployment and performance evidence. Defer those trials and GPU benchmarking this round. Do not reopen the six-platform survey.

Deliver a single clean-checkout replay command, implementation diffs, frozen test manifest, independent oracles, failure journals, per-case results and a one-page `DECISION.md`. Open the memo with **fund X next because Y**, confidence, runner-up, decisive counterexample and one measurable reversal condition. End with the next milestone. Preserve a clear distinction between what was run and what remains hypothetical.

---

## Appendix · Reproduce two defects at the pinned commit

Save the Python block below outside the checkout as `baseline_probe.py`. From the original repository root run `OPENBLAS_NUM_THREADS=1 python /path/to/baseline_probe.py` before changing anything. It builds three isolated CPU workers. Expected mismatch counts in order are **6, 6, 0, 3,824**. Both scalar failures arise because the schedule exporter treats a floating-point amount as an integer key. The quarterly repair skips the first statement by position. The shipped book misses the new rule entirely. Inspect `gpu-pilot/looptool/export_schedule.py` and `next/repair.py` under the study directory.

```python
"""Run against the unmodified handover. Exit 0 means both known bugs reproduced."""
import ast, json, sys, tempfile
from pathlib import Path
import numpy as np

if not __debug__:
    raise RuntimeError("Enable assertions")
sys.path.insert(0, str(Path("devnotes/platform-study/next").resolve()))
from regression import e, Model, errors
import repair, acceptance

def probe(case):
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        _, book, schema = e.stage(root, "va", "base")
        file = root / "formulas.json"
        obj = e.read(file)
        cells = obj["Projection"]
        if case == "quarter":
            fn = ast.parse(cells["phi_glwb_vix"]).body[0]
            assert ast.get_docstring(fn)
            fn.body[0] = ast.parse(
                "if k == 1 and subaccount_count() == 3: return phi_glwb_curr + 0.001"
            ).body[0]
            cells[fn.name] = ast.unparse(fn) + "\n"
        else:
            cells["expenses"] = cells["expenses"].rstrip() + (
                " + (fee_helper(premiums(t - 2)) if t >= 2 else 0.0)\n"
            )
            cells["fee_helper"] = f"def fee_helper(x: float) -> float:\n    return {case} * x\n"
        file.write_text(json.dumps(obj))
        repair.prepare(root)
        acceptance.instrument(root)
        e.RULES["compiler_flags"] = "-ffp-contract=off -O1 -fno-lto -DPILOT_CPU_NOFORCEINLINE"
        e.build(root, "va")
        exe = root / "cpp/build/va/f64/bin/pilot"
        binary = e.digest(exe)
        for label in (["shipped", "three"] if case == "quarter" else ["shipped"]):
            data = book if label == "shipped" else repair.fixture(root, book)
            out = root / "out"
            out.mkdir(exist_ok=True)
            for name in ("va_results.bin", "discrete_shipped.bin", "policy.bin"):
                (out / name).unlink(missing_ok=True)
            assert e.digest(exe) == binary
            r = json.loads(e.run(root, exe, "loop-run", "shipped", "1", out,
                                 PILOT_DATA=str(data), PILOT_REPS="1"))
            assert r["ok"] and r["errors"]["flags"] == 0
            oracle = Model(root, data, False)
            raw = oracle.project(schema, [])[0]
            worker = np.fromfile(out / "va_results.bin", "<f8").reshape(23, 20, 735)
            disc = np.fromfile(out / "discrete_shipped.bin", "<i8").reshape(23, 22, 735)
            mismatch = int(errors(raw, worker).sum())
            expected = (3824 if label == "three" else 0) if case == "quarter" else 6
            assert mismatch == expected, (case, label, mismatch)
            if not mismatch:
                acceptance.validate(data, root, oracle, schema, raw, worker, disc)
            ix = (5, schema["quantities"].index("net_cf"), 2)
            print(json.dumps(dict(case=case, book=label, binary=binary,
                                  mismatches=mismatch, flags=r["errors"]["flags"],
                                  raw_id6=float(raw[ix]), worker_id6=float(worker[ix]))))

for variant in ["0.01", "0.02", "quarter"]:
    probe(variant)
```
