# Hold the platform decision

[Source CSV results](CSV-RESULTS.md) cover all six shipped revisions, including the native file traces and the separate compiled modelx check.

Keep the incumbent in production. No challenger qualifies for selection. None has a measured complete engine cost, a qualified speed reference or a selected build F. Do not rank platforms by the number of development cases tried. Each route passed all 122 primary checks and both sides of each benchmark-width report. These development results span multiple builds.

## Development coverage

| Route | Positive reports passed | Expected refusals verified | Missing |
|---|---:|---:|---:|
| Python | 118 | 4 | 0 |
| C# | 118 | 4 | 0 |
| Julia | 118 | 4 | 0 |
| Total | 354 | 12 | 0 |

The two C# V-invalid exceptions were indirect. The first inspection classified both as failed. Reinspection checked the single guard change from the passing amount2-2 control, source and image identities, and the absence of a published report. In the scheduled worker, the changed branch calls the Premiums reader at month −1 and that reader throws on negative months. In recursion the stack runs from Expenses through Premiums to an invalid negative scenario month. See trial.py, evidence/attempts.jsonl and evidence/runs.jsonl. This establishes rejection for these inputs. It leaves the quality of the diagnostic and rollback as separate issues.

The Julia recursive V-invalid worker also failed indirectly. The only formula difference from the passing control is the guard at revision.jl line 8. At month 1 it requests premiums at −1. The error appears further down the stack in the scenario lookup at −26. Reinspection matched the original source, the changed branch, the generated worker digest and the premiums caller before accepting this refusal. The scheduled worker reported the unscheduled month −1 in premiums directly.

## What changed

* P fixed two silent pricing errors. With both preview and release flags the old guarded fee missed 16 values on the changed book. The monthly predicate missed 332 values on the shipped book and 340 on the changed book. The repaired compiler produced zero mismatches on all six comparisons under each flag set. Every report also agreed with an independently constructed cash-flow ledger. The fuller 22-field screens are recorded separately. See evidence/before-*.json and evidence/after-*.json.
* C passed the two new VA fee revisions on both books in both modes. The stale-source and swapped-image probes blocked activation. Static JIT inspection found 95,161 bytes in the VA Run method, with 1,606 call sites. CS-GAP.md explains why the remaining speed gap has no causal estimate yet.
* J progressed past the earlier unsupported subaccount key, bounded month and quarterly recurrence. Ignoring calls inside month arguments caused an unscheduled anniversary read. Treating a returning guard as applying to its body produced a bounds failure. The corrected planner visited the argument and limited the guarded treatment to the continuation. Four quarterly variants initially failed because an additional conditional return preceded the recurrence base case. The planner now recognizes the guarded prefix while rejecting predecessor reads within it. All four passed on retry. Both edited VA scheduled workers passed on the shipped and alternate books using the same loaded function per revision. See evidence/attempts.jsonl for earlier failures.
* All three routes checked all seven ULSG cases in both modes. These are separate development invocations. S-restore establishes output equality with the base in a new invocation. The independent two-model test in evidence/session7.jsonl also restores an inherited grace reference and helper edit in live modelx. Atomic native service restoration is outstanding.

## Portfolio evidence

The benchmark-width grid in portfolio.csv separates the two sides of each build. All 72 shipped reports passed, including the compiled Python VA fee revision. The compiled MYGA base processed 11,200 policies with four worker processes. This was an integration test during concurrent development. It provides no matched speed estimate. The checked-session probe demonstrated atomic publication, rejection of superseded work and restoration on saved reports. An interrupted native projection and an independent blind evaluation remain open.

## Remaining gates

| Gate | Decision blocker |
|---|---|
| G1 | Adversarial and held-out trials, session interruption and rollback evidence remain incomplete. |
| G2 | Live modelx is the P recursive screen. The separate mx2cy path has compiled and validated all six benchmark revisions. Compiled demand proofs remain open. Native checked reports and the earlier MYGA release configuration have separate scopes. |
| G3 | All 72 W1/W4 and 18 W8 comparisons remain unresolved. The host has four CPUs of quota. Matched control reports passed. The timing campaign and confirmation remain outstanding. No historical rate enters the grid. |
| G4 | The production dependency closure, E1–E8 allocation, pre-cleanup and finalist reduction trials, common optimization transfers and independent human replay are outstanding. |

The most promising evidence for continuing each route is the repaired Python transformation, C# semantic binding and verified image reuse, and Julia's ability to run newly scheduled VA edits. Each still needs full safety and floor evidence. A measured qualifying build on each applicable route and a reconciled ownership ledger would change this decision. An apparent size or speed advantage on a subset cannot resolve it. Blank score and sensitivity cells are intentional.

## Replay and provenance

Follow README.md from a fresh checkout. The development checks combine several iterations since the frozen manifest. Source and artifact hashes are in builds.csv and evidence/runs.jsonl. Two overlapping Julia verification jobs left incomplete logs for new4-2 and new4-3. Separate retries passed under a per-case lock. Some early runs came from the existing screen runner or direct adapter invocations. They lack a complete per-attempt provenance record. The snapshot is suitable for diagnosing outstanding work and reproducing checks. It is not a clean finalist freeze. Independent human review was unavailable.

## Development measurements after the initial screen

The complete raw reports underlying the 366 checks, the 72 portfolio links, and the timing prefix were independently checked by independent_audit.py. Its report is independent.json. Of the 22 completed W1 development pairs in evidence/screen/development.csv, five best-pass ratios reached one. They were P recursion on all three base products and P loops on the MYGA and VA bases. No edited comparison reached one. The order was control first and the first block is incomplete. Keep all 90 confirmation rows unresolved.

The next pair was interrupted after 1,559 seconds in the Julia scheduled VA worker. The two captured stacks show exceptions in the subaccount return and account value paths. The worker scheduled calculations for missing keys and propagated errors through speculative reads. The follow-up computes the key set once per policy, retaining explicit reads and falling back to the full domain when it cannot establish a safe mask. The 46-policy probe dropped from 16.464 to 0.204 seconds on the best pass. Both outputs had identical hashes. The revised 6,647-policy diagnostic completed in 231 seconds including compilation, with measured passes of 49.53, 37.31 and 39.57 seconds. No aggregate failed the strict check. See evidence/j-key-probes.jsonl and evidence/j-key-validation.jsonl. This build requires its own matched campaign.

## Native conversion follow-up

Fund further work on the existing Python route while testing the two native converters. Confidence is limited. The five first-block recoveries were all on P. Its combined C++ change was 2.16 times as fast as its own checked baseline on MYGA in two W1 diagnostic blocks. The two effects in that change include short histories and worker-local numerical reuse. The comparison is against the prior candidate. It cannot establish recovery against H. Raw data is in evidence/experiments/cpp.

The strongest objection to continuing P is that its reviewed engine subset is larger and it maintains two compilation paths. The current CODE-COST.md includes newly imported runtime sources and separately identifies the historical census. No complete verified E or selected E exists on any route. C# and Julia now lower native expressions into toolkit-backed workers and typed local storage. New conversion reports, including fallback counts, must be assessed separately from the original timing prefix. Do not rank the languages until both the audit and matched timings cover the same candidate builds.

## Native conversion experiments after the checked screen

[Transfer diagnostics](TRANSFER.md) compare separate builds to the same pinned CPU controls. The new comparison covers the MYGA service-fee change at one worker. The original 366 checks, 72 benchmark validations and 90-row decision grid still refer to the checked snapshot. They cannot qualify another build.

The initial handover integration passed all 24 full native portfolio reports. Its C# recursive worker also passed 59 positive cases and refused the two invalid revisions. Julia's initial loop used a wrapper for each current value and protected individual steps. The compact path instead generates typed local calls, retains only histories needed across ticks and recovers at policy level. For the transfer case this removed wrappers from all 92 scheduled instances, including 80 needing no ring storage. The first matched process took 0.835 s versus the initial 23.515 s. That difference includes all changes between the two builds. Allocation counts were unchanged at 127,552 bytes per warm pass.

Compact C# passed all six portfolio revisions at both widths. The loop used no checked fallback for any of the 92 policies per width. The compact Julia transfer passed both widths in both modes. Its recursive worker uses PilotCore spaces. Recursion remains below control speed in the first compact pairs on both platforms. A better ratio alone does not establish a faster candidate when the control time also changed. For example, the C# recursive minimum moved from 8.07 s to 10.15 s while its paired control moved from 5.46 s to 7.73 s.

Reversing the Julia loop order gave 0.976 s for the candidate and 1.369 s for the control. Both orders cleared parity on this revision. The measured improvement is specific to the simple schedule. It does not cover VA or ULSG.

The C# release JIT flags alone produced 97.4% and 89.9% of the control using the same compact worker. Reducing active months produced 84.3% and 108.3%. The Julia key preflight overlapped the first active-month control. Treat that pair as a diagnostic only. The recursive inline proof admitted 60 methods at both widths. Its single pair reached 69.2% with the release flags and active reduction. The original loop reduction and guarded recursion remain available. Neither C# experiment warrants promotion on this evidence.

Matching the pinned Julia recursive cache setting changed only `cells.INLINE_LIMIT[]` from 2 to 0 in the staged full and benchmark drivers. The transfer report passed and the worker reached 73.7% of its control. Its 10.888 s minimum exceeded the compact worker's 9.539 s. One pair per setting gives no evidence for switching. The memo experiment reuses the compact loop report after a byte comparison of the staged runtime files. Only recursion was timed for that variant.

## Cross-product handover checks after the development snapshot

The [wide converter receipts](evidence/wide-base.jsonl) cover 18 base workers across all products, modes and routes. They bind the editable revision to the full and benchmark reports. The [matched timings](evidence/cross-wide/results.md) and [pass sensitivity](evidence/cross-wide/sensitivity.md) are separate development diagnostics. Each comparison uses the handover CPU implementation for its own language and mode. Positive results for one workload carry no credit for another.

On ULSG at one worker the C# loop improved from 30.7% in the [earlier run](evidence/cross-compact/results.md) to 74.4%. In the emitted benchmark loop the wider schedule reduces 107 clock checks to one. The control time also changed between samples. These measurements do not isolate the effect of this optimization. The Julia loop achieved 80.2% with no policy recovery. The Python loop exceeded its matched control. For Python recursion the best warm pass reached 101.8% but the first and median pass fell short. Balanced repeats are required before treating that marginal result as recovery.

All three ULSG recursive workers exceeded their controls on the best pass of the first matched pair. C# reached 135.3% and Julia 106.4%. This W1 diagnostic used the base revision. It leaves edited and multiworker performance unresolved.

### First complete base comparison at one worker

The [wide journal](evidence/cross-wide/pairs.jsonl) now contains one matched pair per base comparison. Each cell below shows the best warm control time divided by the best warm candidate time. The [specialized worker journal](evidence/cross-turbo/pairs.jsonl) adds four separate comparisons. Dashes mean the second build was not timed.

| Product | Mode | Python wide | C# wide | Julia wide | C# turbo | Julia turbo |
|---|---|---:|---:|---:|---:|---:|
| MYGA | Recursive | 111.2% | 127.3% | 105.8% | — | — |
| VA | Recursive | 106.6% | 122.7% | 103.2% | — | — |
| ULSG | Recursive | 101.8% | 135.3% | 106.4% | — | — |
| MYGA | Loop | 263.3% | 88.8% | 135.0% | 165.9% | — |
| VA | Loop | 148.7% | 26.8% | 31.3% | 29.3% | — |
| ULSG | Loop | 226.4% | 74.4% | 80.2% | 136.2% | 125.1% |

The wide build reached the target in 13 of 18 comparisons. The additional builds exceeded three of the five missed controls. No single frozen build has demonstrated parity across this table. The remaining VA loop deficits are large. See [the converter notes](TURBO.md) for the controls, the candidate regression and first-pass reversals. These runs cover 18 of 90 configurations with one diagnostic pair each. They do not replace the six development blocks or the 20 fresh confirmation pairs.

### Subsequent VA comparisons

The [C# fast worker](evidence/cross-fast/results.md) reached 111.0% at one worker and 116.7% at four in initial pairs. The [Julia interior schedule](evidence/cross-interior/results.md) reached 82.8% and 97.9% respectively. The [full diagnostic grid](DIAGNOSTIC-GRID.md) keeps these observations separate by build, including earlier regressions. None of the individual timings establishes a lower confidence bound.

The [Julia dense build](evidence/cross-dense/results.md) subsequently reached 122.6% and 130.3% for the original VA loop at one and four workers. On the 22-field edit it reached 142.7% and 195.8%. This closes the last original one-worker shortfall in exploratory testing across different variants. The next decision depends on replicating the results with the same converter settings across products, balanced order and fresh processes.
