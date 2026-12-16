- Check exactly `ids.bin`, `flags.bin`, `discrete.bin` and `values.bin` with the pinned little-endian sizes and shapes or an independently verified equivalent. Require exact ordered Int64 IDs, exact Boolean/integer decisions, no errors and finite FP64. For every continuous entry require exact reference zero and `abs(error) <= 1e-6 + 1e-10 * abs(reference)`. Preserve padding. Validate error reporting even where a wrapper synthesizes a zero flag file after an aggregate check. Log first mismatch, counts by column and affected IDs.
- Bind model, helper, assumptions, schema, plan, artifacts or loaded methods, runtime flags and output digests to the same run. Test stale source, wrong key type, altered dependency, swapped rows, changed shape with equal element count, nonzero flags, missing rows, nonfinite output, failed edit and old binary. Reuse the fault injectors. Distinguish safe refusal, wrong internal result blocked by the checker, and wrong answer returned or accepted.
- Test fresh builds with no foreign model or schedule access. A scratch folder alone is weak evidence. Use the P4/P5 namespace and file-open audits or an equivalent permitted isolation mechanism. If unavailable, identify the unverified claim. Keep empirical results, unsupported cases, invalid runs and infrastructure gaps separate.

## 7. Comparable timing and value of another experiment

### Measure the business workload once per purpose

| Comparison | Workload | Use |
|---|---|---|
| Recursive evaluation | Same 14-policy MYGA transfer, all 16 continuous fields, W1, new policy state each pass. Repeat full books to a common stable interval if needed. | Compare actual authoring engines, including live modelx. |
| Common scheduled workload | MYGA transfer, 11,200 cyclic policies × 16 columns at W1 and W4 | Main full-product throughput. The helper is included. |
| Difficult scheduled workload | VA `amount2`, 6,647 policies × 22 columns at W1 and W4 | Assess how much of the speed survives real VA semantics. Credit only genuinely derived loops. |
| Out-of-sample and failure checks | Distinct policies and ULSG base, 9,000 × 15 at W4 where decision-relevant | Recheck validity and expose a collapse hidden by the simpler MYGA case. Do not silently drop known adverse evidence. |
| Startup and repeated use | One real edit and 1, 10 and 100 total uses with changed input sets | Show the economic crossover and the appropriate platform by workload. |

- Use one host and numerical policy. Capture actual available cores, CPU model and quota, affinity, frequency/load disturbances, thread count, runtime settings, package versions, math flags and worker identity. No timing alongside builds or profilers. Use the original cyclic policy order, `PILOT_CPU_SORT=0` where applicable, one complete warmup and the same measured synchronized pass per process. Include reset, per-policy calculation, synchronization and final reduction. No policy deduplication. No comparing a minimum of three to a single pass. If using a legacy driver with only the minimum, add timing-only instrumentation or match that statistic on all sides and disclose it.
- Validate the exact timed code on individual shipped rows before accepting each series. Check every aggregate against independent cyclic accumulation and the pilot's `Refs.totals_tol(N)`. Report strict discrepancies separately. Preserve the relevant output columns, pass counts, diagnostic differences, runtime specialization, cutoffs and reductions. Keep computations of extra columns visible even if discarded on output.
- First run six complete randomized blocks covering all six P/C/J orders once wherever three routes qualify. Use balanced AB/BA for two. Freeze finalist code. For a difference that can decide funding, collect 20 **new** fresh-process pairs, ten AB and ten BA in randomized order with recorded seed. For multi-route confirmation use paired comparisons against the frozen fastest reference and confirm a close finalist pair directly. Preserve raw runs and predefined exclusion rules. Revalidate each resume by hash.
- Report median elapsed times, policies/s, interquartile range and ratios with paired 95% bootstrap intervals using at least 10,000 resamples of entire pairs or blocks. Check order and first/second-half effects. Intervals describe individual comparisons. Show sensitivity to load and exclusions. Existing `bench.py` has useful locks, manifests and summary routines. Its historical 90% own-language criterion is diagnostic here. Any formal claim of PoC 5 recovery still requires that original protocol.
- For capital budgeting report `T(N) = checked time to first report + (N − 1) × matched cost of another report`. Both terms must include the same workload and process lifecycle. If first report is shipped and additional uses are cyclic, instead label `setup + N × cyclic time`. For two versions solve for the first integer N that changes the winner. Validate at least one multi-run session. Separate warm model changes, artifact restart and complete rebuild. Do not score the same timing again via crossover.
- Reuse historical device results as context. If physical hardware, a compatible existing path and a decision-changing question are all present, run matched edited FP64 GPU tests for the finalists. Include transfers, setup, reductions and validation. Separate CUDA, AMD, offline PTX and CPU emulation. If GPU-intensive work would reverse the recommendation and edited hardware tests are unavailable, leave that scenario unresolved. Do not invent a GPU throughput or develop a new backend in this trial.

## 8. Explicit selection criteria

This is a **proposed research funding scorecard** reflecting the latest discussion. Freeze it as the PoC 6 default before running the experiment. Report the repository's original criteria separately. Use the final amendments summarized in `next/ASSESSMENT.md`. These require full nested and asset work, unseen ports and other evidence outside this brief. Leave unsupported official items open. This score never supersedes owner-authorized G1–G4 requirements, C1–C9 amendments or a production decision. Give hiring zero weight. Apply no incumbent handicap. Present migration effort separately.

### 8.1 Qualification before points

| Gate | Minimum to advance |
|---|---|
| Q1 · Safety and identity | No wrong or stale answer returned or accepted in final tests. All supported builds are tied to the effective source. Unsupported edits fail explicitly before use. A prior defect is eligible for recovery after a root-cause repair and clean independent replay. |
| Q2 · One editable source | Demonstrate a native or live authored change, assumption override, helper edit, rollback and independent sessions. Require positive recursive VA `amount2`, V-upstream and V-start. Require the exact same effective MYGA revisions in both modes. |
| Q3 · Genuine transformation | Full MYGA base, transfer, M-forward and M-reverse pass in both modes from an isolated fresh build. The combined M-cycle is rejected on activation. No prepared model bodies, fixed schedule, evaluator callback or recursive fallback in the accepted loop. |
| Q4 · Evidence | Reproduce final results from a clean checkout, with independent checks of model identity, the two MYGA orders, faults, required plain-source edits and validated common timing. No hidden runtime or manual postprocessing. |

Classify each gate as **pass**, **failed capability**, **unsafe**, or **unverified**. An incorrect result caught before any user-visible answer fails that positive feature. A wrong answer exposed by an interactive endpoint is unsafe even if an offline checker later notices. A precise refusal is safe but cannot pass a required positive case. A missing SDK, quota or interrupted run is unverified. Report the exact constraint and what worked independently. A gate failure blocks the *tested implementation* from lead funding this round. Do not generalize to language impossibility. Always report the baseline and the repaired attempt.

### 8.2 Scoring, out of 100

Use underlying measurements and the following rules. A demonstrated inability on an optional feature earns zero for that feature. A genuinely unknown result has a range from zero to its maximum. Keep raw scores to full precision, show one decimal and link every award to a receipt. Do not assign arbitrary confidence multipliers or rescale away missing items.

| Dimension | Points | Main question |
|---|---:|---|
| Compiler simplicity and long-term maintenance | 25 | How much special machinery must we own at matching coverage? |
| Modelling flexibility and expressiveness | 20 | Which hard model changes work from ordinary source? |
| Interactive development | 15 | How long before the modeller receives the right answer? |
| Execution performance | 20 | How fast is the same verified business workload? |
| Data and application integration | 10 | Can a small application use the engine effectively? |
| Deployment and operational simplicity | 10 | Can another user run and reproduce the model? |

**Compiler, 25.** Provide a file- and rule-level inventory reconciled to actual use. Include inherited code, partials, templates, scripts, reference mapping, declarations and project-owned generated-code producers. Split model, engine, one-time migration, runtime, orchestration, tests, third-party and generated output. Show both full maintained and reachable code. Classify handwritten rules for signature discovery, overloads, coercion, operators, control flow, keyed calls, guards, retiming, memory and error handling. Trace one fee, one keyed calculation and one annual case through every transformation. Prove what the host compiler handles.

- **10 points for delegation.** Award 0–2 each for lexical/name resolution, type and overload resolution, numeric conversions, arithmetic/operator behavior, and control flow/short circuit. Give 2 for a native facility or one authoritative implementation with direct reuse and no re-encoding of semantics, 1 for a narrow checked mapping with one maintained rule set, 0 for duplicate semantic implementations, brittle per-product syntax or unsafe unsupported behavior. Require a positive and negative test for each. Count external compiler technology as a dependency, and all project-owned bindings as owned.
- **10 points for avoiding ongoing engineering.** For each of five change families (new dependency direction, upstream change, independent guard and lag, dormant fee branch, annual consumer) award 2 if both modes work using model-only edits on the frozen baseline, 1 if one generic engine fix works for the original and a second independent variation without more intervention, 0 if another special case, duplicated business rule or unresolved failure remains. Use this row for engineering intervention. Score the final hard-feature outcomes separately below.
- **5 points for comparable owned size.** For the common MYGA vertical slice measure unique maintained nonblank noncomment compiler/runtime lines, including shared reachable transformations and build-time glue. Score `5 × smallest eligible count / candidate count`. Hold the five points open if boundaries cannot be reconciled. Show a sensitivity with all five size points removed. Demonstrate one actual deletion or bypass per candidate, or a tested reason why the proposed simplification failed. Never delete validation for a size advantage.

**Modelling, 20.** Five families at 4 points each. Award 2 for full live/recursive support and 2 for full independently derived loop support per family. For multi-case families each mode earns its two points only if all required members pass. Give no loop credit for control overlays.

1. Annual truth and consumers across `annual-2`, `annual-3` and future-event books.
2. Finite and dynamic keys, quarter/credit widths 2–4 as defined in the manifest, distinct book and `new4` widths 2/3.
3. Typed helper interoperation, inheritance and override/restore, long lag `new3`, fractional values, typed keys and signature replacement.
4. First withheld change, on the frozen engine within its modeller window.
5. Second withheld change, same rule. Report AI assistance, diagnostics, number of correction attempts and the actual source diff. When tasks were visible in advance flag the result as lower confidence and show sensitivity without these eight points.

**Interactive, 15.** For each item award `points × min(1, target / measured median seconds)` for a correct result. These are working targets proposed for this trial, not production SLAs. Record p95 separately and rerank using it. Exclude timed cache restores from unseen changes.

| Item | Points | Target |
|---|---:|---:|
| Cached local client query | 1 | 10 ms |
| Derived assumption → first checked policy result | 3 | 100 ms |
| Actual helper source edit → first checked Cell | 4 | 1 s |
| Actual lag/dependency edit → first checked Cell | 4 | 3 s |
| Resident MYGA source edit → independently verified optimized shipped report | 3 | 30 s |

**Performance, 20.** Within each same-work cell award `points × fastest eligible median seconds / candidate median seconds`. Match outputs and error semantics. Freeze the comparator after screening. Recompute the same ratios on confirmation measurements and report if the leader changes. For screening score all clean positive paths provisionally, then use a fixed eligible comparison set for final scoring. Missing competitors require sensitivity to the fastest plausible alternative. Where only one route supports a cell, show the result against the validated prepared control separately and report that no peer ranking is available.

| Cell | Points |
|---|---:|
| MYGA transfer, actual recursive engine, W1 | 3 |
| MYGA transfer, scheduled W1 / W4 | 4 / 6 |
| VA amount2, scheduled W1 / W4 | 3 / 4 |

CPU is the default workload. Treat verified hardware acceleration as a late tie-breaker in the default case. For a GPU-dependent scenario reassign ten performance points proportionally from CPU to measured end-to-end FP64 device execution of the same model. Keep unknown device results open. Never use historical prepared GPU rates in place of edited-model tests.

**Application, 10.** Give 2 for each complete, externally checked operation in section 5C. Award one for a working partial implementation with a specifically documented extra manual step, zero if unsupported. The five operations are typed import and ID validation, scenario joins and grouped export, dashboard report plus drill-down, second client or language-neutral boundary, and tracing a formula through direct numerical code. Score capability here. Report service latency under interactive results only.

**Deployment, 10.** Same 2/1/0 rubric for five operations. Assess a relocatable batch package without SDK, offline launch with externally supplied changed data, complete runtime and installation manifest, reproducible prior-version restore, and a scripted clean install/run with usable error diagnostics. Record size, resident memory and process startup separately. A benchmark in an already provisioned development tree cannot earn clean deployment credit.

### 8.3 Preserve the wider decision context

In `DECISION.md`, identify earlier conclusions that the new evidence materially changes. For each, cite the observation, give its effect on eligibility or the shortlist, and say what remains uncertain. Flag any demonstrated blocker outside the 100-point comparison. Skip historical ratings that have no bearing on the choice. Section 10.3 is optional background. Do not reconcile the old matrix or run tests to fill its gaps.

Assess greenfield and incremental adoption separately. Inspect one existing VA or MYGA port for how much formula, inheritance, reference and test code survives unchanged, what must be rewritten and whether migration can proceed product by product. The historical portfolio discussion covered 19 US and seven UK SEC models plus DV01 and asset work. Check current inventory before extrapolating. Show assumptions and ranges. Avoid invented staff-year estimates. A confirmed structural blocker for nested projections, controllable memory, model composition or actual deployment outweighs a numerical lead. An untested future feature remains a reservation.

## 9. Turn results into a decision

### Confidence and sensitivity

- **High** means direct, independently reproducible, representative evidence with the needed precision. **Medium** means a correct bounded implementation, limited sample or close proxy. **Low** means inference, an old route, open assumptions or inadequate coverage. Rate each claim, then the shortlist and eventual migration separately.
- For each score present an evidence interval. Vary uncertain timing contributions by paired or session bootstrap, observed rubric disagreements over their defensible range and unmeasured features over their full point range. Give observed minima and maxima for each comparison. Call the resulting range a decision sensitivity, not a simultaneous statistical confidence interval. Preserve paired covariance. Re-evaluate the denominator inside resamples. Report switches of leader and the assumptions that cause them.
- Use the default weights above, then rescale the six category fractions with the following fixed alternatives. No after-the-fact weight tuning. Keep each row summing to 100. Show a separate GPU scenario only when relevant.

| Scenario | Compiler | Modelling | Interactive | Performance | Application | Deployment |
|---|---:|---:|---:|---:|---:|---:|
| Default | 25 | 20 | 15 | 20 | 10 | 10 |
| Frequent model changes | 25 | 20 | 25 | 10 | 10 | 10 |
| Repeated large batches | 20 | 15 | 10 | 40 | 5 | 10 |
| Small team maintaining a deployed service | 30 | 15 | 10 | 15 | 10 | 20 |

### How to use the ranges

For example, if A scores 77 and B scores 73 with a five-point unresolved ownership item that could favor either, the observed four-point lead is insufficient. Resolve the ownership boundary or keep both. If a third candidate can score at most 61 and an eligible peer scores at least 68 in every scenario, the seven-point separation is enough to pause the third. These numbers are hypothetical.

Before pursuing another experiment, write down the specific claim it could reverse, the maximum score swing, cost of the test and whether it affects a gate. For example, an untested device feature cannot change a CPU-first 12-point lead on its own. A single ignored upstream edit can invalidate that same lead. Choose the most informative feasible test first.

### Elimination and stop rules

1. **Unsafe or ineligible.** Hold any route with an unresolved gate failure. Give the shortest concrete repair and its reversal criterion. Unverified evidence cannot support elimination on technical grounds. If all fail, keep production unchanged and fund only the smallest repair that can restore eligibility.
2. **Pause a dominated route.** If another eligible route's lower bound exceeds its upper bound by at least five points under the default and every applicable priority scenario, pause it. Also allow a pause when an eligible peer is at least as good in every category across the defensible ranges and demonstrably better in one, with no unique material capability. Publish the evidence. A missed one-off 90% ratio is never a veto.
