# Monthly dependency analysis and scheduling

This describes the editable PoC 7 CPU loop path with `POC7_REPLAY=1`. Recursive evaluation remains demand driven. The Python compiler uses modelx formula source and Python ASTs, Roslyn binds C# methods and operations, and Julia expands native Cell expressions. Each compiler derives its own graph. The three generators share no serialized plan. The external audit runs after execution.

## Contract

1. Start at requested quantities and specialize reachable calls by their arguments. Retain the union of possible reads in conditional paths unless static analysis proves a path unreachable. Keep the condition at evaluation time. A sample policy cannot prove a branch dead. For instance, the value-branch fixture always selects the earlier month for the sample stock formula. Its later read must still affect the schedule.
2. For a consumer at month t reading a producer in the range t + [lo, hi], start all delays at zero. Raise the consumer delay to at least the producer delay plus hi until stable. Reject positive cycles. A delay d places logical month t at tick t + d.
3. For each read the minimum age is d_consumer − d_producer − hi. Zero requires the producer first within that tick. Reject cycles of such edges, including cycles behind a runtime condition. Independent nodes may occur in either order. The maximum age uses lo instead of hi. Reserve enough history for the largest age read from each producer. Physical ring sizes can differ.
4. Execute the guarded start and end of the projection. Conditions such as t == 0 and t == last remain part of the formula. Delay each output write back to its logical month. Stop producing temporaries once no reader needs them. Preserve checked access for unresolved dynamic reads. Bounded existential scans may reuse a proven false prefix while retaining the first witness. An unsupported optimization must preserve the original computation or reject the plan.

Python now folds constant branches before its early direct-cycle check. Roslyn verifies finite-key forwarding before emitting lazy accessors and tracks the last required month for delayed temporaries. Julia verifies the period bounds, predicate and closing-month uses before replacing a whole-period scan with a rolling prefix. The Julia tests include edits that invalidate the proof and force the general scan. The language-specific transformations implement the contract on the covered formulas. The tests do not establish equivalence for every possible source edit.

## Results

The [six-revision audit](scheduling.json) contains output delays by column, phase counts, generated source and artifact hashes, CSV identities, trace hashes and numerical comparisons. Each route checked 1,136,160 values and 92 policy projections. All 18 reports passed. The largest absolute difference was 7.953 × 10⁻⁷ or less. Checks require exact IDs, flags and expected zeros, finite values and an absolute error at most 10⁻⁶ + 10⁻¹⁰ × |reference|.

| Revision | Fields | Python phases | C# phases | Julia phases | Extra ticks after last month |
|---|---:|---:|---:|---:|---:|
| myga-base | 16 | 79 | 79 | 79 | 0 |
| myga-transfer | 16 | 79 | 79 | 79 | 0 |
| base-2 | 20 | 175 | 173 | 200 | 11 |
| amount2-2 | 22 | 175 | 173 | 200 | 11 |
| ulsg-base | 15 | 95 | 94 | 92 | 0 |
| S-fee | 15 | 96 | 95 | 93 | 0 |

All 104 ordered field delays match across the three platforms. For VA, all three have 18 phases delayed by ten months and 12 delayed by eleven. The remaining phases have zero delay. The Python base plan includes two extra diagnostics, lapse_wd_factor and bonus_pp. The audit checks their names against the reference before selecting the 20 benchmark fields. The edited report includes both.

Phase counts reflect the authored expressions, pure functions, finite-key expansion and physical storage. For example, Julia expands a larger set of fund IDs and skips inactive entries at execution. For ULSG, Python reads grace_expired(t), while Julia and C# read is_lapsed(t+1) in pols_lapse_grace. Both native planners schedule this internal cell one tick later and omit its unused final month. No ULSG output is delayed. Forcing equal internal counts would hide the different reads.

## Reproduce

From this directory use the [native prerequisites](NATIVE.md) and prepared evaluation root with gold reports and matched controls. Each test can run separately using P, C or J. The C and J commands require only their own native toolchains and shell staging. The TSV contains equivalent authored expressions and expected outcomes. It is consumed only by the tests.

```bash
source runtime.sh
./conformance/run.sh all
./test_replay.sh
export POC7_REPLAY=1
for route in P C J; do
  for name in myga-base myga-transfer base-2 amount2-2 ulsg-base S-fee; do
    RUN="$RUN/semantic$route" ./replay.sh csv-check "$route" "$name" cpu
  done
done
python semantic_audit.py "$RUN" "$RUN"/semantic{P,C,J}/csv-reports > "$RUN/scheduling.json"
python -m unittest test_semantics
```

The audit checks each direct CSV trace, verification receipts, Python plan, C# schedule and Julia generated writes. The final unit test exercises the checked-in snapshot, including deliberately corrupted counts, delays and drain lengths. Hashes of generated artifacts and traces can vary with paths and builds.

## VA timing on the aligned builds

The [matched measurements](SCHEDULING-PAIRS.md) and [raw pairs](evidence/scheduling-pairs.jsonl) cover the 6,647-policy VA base book with four workers, one control-first pair per language and three warm passes. The host quota was four CPUs. Both timed workers had zero strict aggregate deviations. The C# best pass took 1.113 s against 1.292 s for its control. Julia took 1.047 s against 0.856 s. The median ratios also favor C# and its matched Julia control respectively. These diagnostics cannot establish performance parity across the full PoC grid.

Julia reported zero recoveries and 5,757,416 allocated bytes per warm pass, close to the previous 5,783,208. Matching the delay and removing the redundant scan did not eliminate the measured gap. The Julia plan retains 25 more monthly instances than Python, including inactive keys. Instance counts alone cannot attribute the time difference.

To repeat each timing separately after verification, use the same evaluation root, environment and source files as above.

```bash
for route in C J; do
  python csv_compare.py run "$route" base-2 cpu 4 --order HF --replay-native \
    --reports "$RUN/semantic$route/csv-reports"
done
```
