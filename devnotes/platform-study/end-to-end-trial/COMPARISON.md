# Comparison and limits of inference

Confidence refers to each row, not a score. A pass means the specified observations matched. All CPU rates are policies/s on this host. W1 and W4 denote one and four workers. On the edited VA row, “control → result” refers to the same 22-column evaluator C++ control paired with each route. Wall time through independent verification is separate. [Full timing logs and sample definitions](MEASUREMENTS.md)

| Dimension | Python → C++ | C# | Julia | Confidence and limiting evidence |
|---|---|---|---|---|
| Source to CPU | Python typed edits, inherited Python planner and C++/OpenMP | Roslyn, generated managed wrappers and RyuJIT | Julia syntax, methods and native threaded reports | High for actual path. [Compiler ownership](COMPILER-OWNERSHIP.md) and [artifact audit](evidence/audit.jsonl) |
| Full FP64 reports | 31 recursive + 31 CPU | 31 + 31 | 31 + 31 after helper replacement repair | High for tested outputs. [174 public](evidence/verified.jsonl) and [12 new](evidence/changes.jsonl). O1 Python matrix builds are separate from release |
| Annual defect | Repaired bounded suffix and prefix split | Original scan executed directly | Original scan executed directly | High on both books, general edits uncertain. [Old zero-flag defect](eval/evidence/regression.jsonl) and [annual ledgers](eval/evidence/oracle.jsonl) |
| Full MYGA edit | 8,378 changes | Same | Same | High. 110,880 original values per report, active 0.1875 fee and cash-flow ledger. [Independent implementation](eval/reference.py) |
| ULSG | 102,195 values plus diagnostics, stored adjustments | Same dimensions, native product | Same dimensions, native product | High on shipped rows, no unseen product claim. [Quantities and checks](eval/README.md) |
| New edits | Both model-only changes pass | Both pass | Both pass on v5 | Medium. Shared storage, nonblind. [5-month dependency and new fee tier](eval/evidence/trace.jsonl) |
| Cache-empty changed build | [Namespace and trace](evidence/python-open.log.gz) | [Namespace and trace](cs/evidence/open.log.gz) | [Namespace and trace](evidence/julia-open.log.gz) | High for the isolated amount2 test only. [Python checker](eval/evidence/isolated.jsonl), [C# checker](eval/evidence/cs-isolated.jsonl), [Julia checker](evidence/julia-isolated-retry.log) |
| Distinct rows | All products and edited VA, exact large IDs | Unmeasured | Unmeasured | Medium. [Perturbed exposures](evidence/distinct.jsonl) and [edited book](eval/evidence/distinct.jsonl), no scale extrapolation |
| Fresh source through checked VA | 35.36 s | 12.41 s | 33.28 s | Low for ranking, one process each. [Build, JIT, wall and verification logs](evidence/workflow.jsonl) |
| Edited CPU W1 | 5,405 → 5,885, paired 1.057 | 5,769 → 692, 0.120 | 6,042 → 221, 0.037 | Medium for [Python](evidence/timing-py.jsonl), low for [C#](evidence/timing-cs.jsonl) and [Julia](evidence/timing-jl.jsonl), one pair each |
| Edited CPU W4 | 17,877 → 17,481, paired 0.983 | 16,019 → 2,328, 0.145 | 19,925 → 744, 0.037 | Same limits. Ratios are per-pair control seconds divided by candidate seconds |
| First cheaper repeated use | 4 at W1, 12 at W4 | Estimated cheaper below those counts | No comparable specialization | Low. [Checked build plus warm loop calculation](MEASUREMENTS.md#repeated-use-and-crossover) |
| Recursion inside optimized loop | No monthly callback in emitted worker | Demand calls plus sparse fallback | Demand calls and world dispatch | High. [Generated C++](evidence/generated/model.h.gz), [C#](cs/evidence/Generated.cs.gz) and [Julia](jl/evidence/va-amount2.loop.jl). Neither native implementation has proved full static scheduling |
| Recursion at scale | Unmeasured | Unmeasured | Unmeasured | Correctness on full reports is separate from the missing recursive timing matrix |
| Control retention, unedited | Five rotations per product, see measurements | Limited screen | Limited screen | Low to medium, depending on sample count. [Rates and baseline receipts](RATES.md) |
| 100,000 policies | CPU W4 for three products | Original .NET W4 only | Unmeasured | Low. [One pass](evidence/timing-scale.jsonl). Quota precludes 8 and 16 workers |
| Single precision | Base and edited VA and MYGA pass on CPU. ULSG frozen build fails. Mixed helper ABI | Unmeasured | Unmeasured | Medium. [Gate](evidence/precision-py.jsonl) and [ULSG one-factor follow-up](evidence/precision-stable.jsonl), no speed credit |
| GPU | Five current FP64 PTX builds, no execution | Three managed GPU **controls** built, current route missing | Project instantiated, current route missing | All device speeds unmeasured. [PTX 1](evidence/ptx-part1.jsonl), [PTX 2](evidence/ptx-part2.jsonl), [ILGPU](evidence/ilgpu-build.jsonl), [Julia](jl/evidence/julia-setup.log) |
| Editing and dashboard | [Real modelx override, query, rollback](py/live.json), [two processes](py/sessions.json), [portfolio and drill-down](evidence/dashboard.jsonl) | Fresh revisions and rollback only | Persistent revisions and method rollback | Medium. [C# probes](cs/evidence/csprobe.log), [Julia diagnostics](jl/evidence/types.log). No complete persistent dashboard comparison |
| Compiler ownership | Largest, ~3,566 compiler/scheduler/emitter lines | Smallest, 248 compiler/cache lines | Middle, 1,285 incl. emitter, runner and inherited hooks | Medium for sizes, low for future cost. [Scope and omitted features](COMPILER-OWNERSHIP.md) |
| Release and deployment | Python, C++ compile/link and optional NVRTC. [588,392-byte CPU worker](evidence/deploy-retry.jsonl) | SDK build, Roslyn emit and JIT. 178,688-byte edited assembly plus host and runtime | Stage, regenerate and JIT in each process | Medium. [C#](cs/README.md), [Julia](jl/README.md). Comparable standalone packages and long-run memory unmeasured |
| Edit safety | Bounded guard proofs and [15 review mutations](eval/evidence/review.jsonl). Dead and inlined signature gaps | Compiler errors and exact-key probes, no universal gate | Stale method caught, fixed and retested. Restricted keys | Medium. Failure tests are route-specific. [Probe details](COMPILER-OWNERSHIP.md) |
| CPU and GPU eligibility | Neither fully qualified | Neither fully qualified | Neither fully qualified | High. No production switch, no G1–G4 or nested ALM conclusion |

## What a modeller edits

The new line is in active expenses. The condition guards the history read. No schedule or history size appears in the author's expression. The same [independent trace](eval/evidence/trace.jsonl) starts at policy 4 month 74 in all three reports, reads month 72 premiums of 19324.641075617797 and adds 386.49282151235593 to expenses. Net cash flow falls by exactly that charge within tolerance.

| Source | Recursive expression added | Scalar helper | Override mechanism | Device result |
|---|---|---|---|---|
| [Python](../authoring-trial/py/model.py) | `fee_by_amount(premiums(t - 2)) if t >= 2 else 0.0` | `def fee_by_amount(x: float) -> float: return 0.02 * x` | A [derived modelx Space](py/live.py) overrides phi_glwb_curr | Typed double helper in kernel.cu, compiled only |
| [C#](cs/Models.cs) | `month >= 2 ? FeeByAmount(Premiums(month - 2)) : 0.0` | `double FeeByAmount(double x) => 0.02 * x` | [SetAssumption](cs/Program.cs) on a fresh book | No edited ILGPU form |
| [Julia](jl/evidence/va-amount2.jl) | `t >= 2 ? fee_by_amount(premiums(t - 2)) : 0.0` | `fee_by_amount(x::Float64)::Float64 = 0.02*x` | [Merge](jl/main.jl) into typed references | No edited CUDA.jl form |

The native data overrides establish changed and restored outputs. They do not demonstrate the same interactive object inheritance semantics as modelx. The second evaluator change activated a 20,000 premium threshold on three rows and changed six original entries. Neither change required a second target implementation.
