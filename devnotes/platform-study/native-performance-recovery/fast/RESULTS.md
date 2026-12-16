# Fast-worker generation results

## The generated programs

The C# bridge derived both VA edits from the same native model declarations used by its recursive bridge. The entire CPU worker source matched the independently hand-amended prepared controls byte for byte for `amount2` and `new1`. All 339 compiled method bodies also matched, including their exception tables and stack metadata. The generated worker and the hand-amended control used distinct build metadata. [Amount2 IL receipt](cs/evidence/amount2-equivalent-il.jsonl) [New1 IL receipt](cs/evidence/new1-equivalent-il.jsonl)

Julia's optional prepared-equivalent lowering generated source byte-identical to the independently amended original emitter for both `amount2` and `new1`. Its native-helper lowering also ran the edited fee through the original packed history layout. A rate-only edit changed the generated program while retaining the same layout. The author files in [models](jl/models) are shared with the recursive bridge. [Julia evidence](jl/evidence/)

## Checks and timings

The loop checks compare 371,910 FP64 values, 371,910 discrete values, exact IDs and clear error flags per full VA report. The edited cases ran against shipped and perturbed data with the same per-edit build identity. The lag-two edit generated a four-slot premium ring. The lag-five edit generated eight slots. Both recursive drivers reproduced all 371,910 continuous values exactly for each edit. Their stock report interfaces expose continuous fields. [Independent checks](evidence/) [Recursive receipts](recursive/evidence/)

One C# equivalent build spent 3.78 seconds binding and lowering the native edit after the prepared source was available, and 11.75 seconds building the worker. In the Julia `new1` independent check, the first report from the loaded module took 98.69 seconds including JIT and the second report on perturbed input took 0.038 seconds with the same loaded method. These are individual build and first-use observations under shared load. [C# build receipt](cs/evidence/amount2-equivalent-compile-timing.json) [Julia paired validation](evidence/fast-jl-independent-paired.jsonl)

| Exploratory VA `amount2` comparison | Policies | Workers | Manual tuned seconds | Generated seconds | Recovery |
|---|---:|---:|---:|---:|---:|
| C# tuned recursion | 6,647 | 1 | 6.224 | 6.963 | 89.4% |
| Julia tuned recursion | 6,647 | 1 | 8.155 | 6.486 | 125.7% |
| C# prepared-equivalent loop | 6,647 | 1 | 1.899 | 1.752 | 108.4% |
| Julia prepared loop with native helper | 6,647 | 1 | 1.408 | 1.437 | 98.0% |

Each timing row is one matched pair. The two loop pairs ran under a shared exclusive timing lock. Both recursive and both loop comparisons produced byte-identical aggregates. Treat these rates as exploratory, with code equality providing separate evidence that the generator can reproduce the tuned implementation. [Recursive pairs](recursive/evidence/fast-recursive-pairs.jsonl) [C# loop pair](cs/evidence/amount2-equivalent-pair.jsonl) [Julia loop pair](jl/evidence/locked-amount2-w1-pair.json)

The prepared plan remains a dependency for unedited phases of the loop bridge. Grow the native front end from the proved read and storage changes toward full schedule derivation while checking the generated worker against the original fast emitter. The full PoC 5 product and worker acceptance matrix remains open.
