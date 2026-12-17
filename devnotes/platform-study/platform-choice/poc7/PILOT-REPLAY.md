# Native reproduction of the GPU pilot's CPU paths

Use `POC7_REPLAY=1` for the native generators described here. The earlier profiles and their results remain available. This is a CPU comparison against the GPU handover's recursive and FP64 loop implementations. It does not measure GPU execution.

## Run without Python

Follow [native prerequisites](NATIVE.md) and use a separate empty RUN. KIT must contain toolkit commit cac62ffaca21f09b3815764fb4bd4c7c3d3231f7 and the lifelib clone must contain loop commit 0925d0bcbf2df6463226c3f0ef8d5129e7c94c1c. Keep the same environment between verification and timing.

```bash
export POC7_REPLAY=1
./replay.sh standalone C verify-bench myga-base recursive
./replay.sh standalone C timing myga-base recursive 4 11200 "$RUN/c.bin"
./replay.sh standalone J verify-bench myga-base cpu
./replay.sh standalone J timing myga-base cpu 4 11200 "$RUN/j.bin"
./test_replay.sh
```

Substitute C or J and recursive or cpu. The other base books are base-2 (VA, 6,647 policies) and ulsg-base (9,000). Their edited cases are amount2-2 and S-fee. The edited MYGA case is myga-transfer. The workers read the source CSVs directly. The JSON configuration supplies report and assumption metadata. Native formulas and edits determine calculations in both modes. The control schedule, generated models, expected outputs and Python are absent from this build path.

## What the generators reproduce

* **C# recursion.** Roslyn binds the editable methods. RecursivePilot.cs emits their bodies behind full per-item scalar and keyed caches from the pinned toolkit, plus cell ID dispatch and a month-major gather. It retains cycle and key guards for editable code. Resetting the worker replaces the toolkit's registry lookup and pool round trip. Timing.cs expands the policy table before the passes, uses dedicated large-stack threads and merges quantity-major partial sums in worker order.
* **Julia recursion.** pilot_space.jl emits the editable bodies as toolkit Cells. stage_replay.jl takes the original projection driver, policy selection helper and policy field declarations from the pin. It bounds the projection before entering the unchecked gather. Each pass creates models, distributes policies by stride, releases items between policies and reduces the per-worker sums. Verification compares the toolkit's shipped gather to the generated native report byte for byte.
* **C# loops.** PilotSchedule.cs and HandoverSchedule.cs derive the order, clock offsets and ring addresses from Roslyn operations. Pure functions with guarded failures can stay lazy. Caches retain all key arguments. A state struct carries policy values and ring arrays across monthly calls. Large schedules split into groups of 24. The full and guarded months share the native formula source. Direct month-major accumulation is checked with zero and nonzero seeds. CPU timing checks the actual scheduled policy count and rejects fallback.
* **Julia loops.** loop.jl transforms Julia expressions using the pinned arithmetic runtime, hoists policy constants and emits typed history slots, lazy monthly reads, guarded and full months and delayed writes. replay_driver.jl accumulates into a quantity-by-month matrix per worker, then transposes and merges in worker order. The contiguous partitions follow the matched deterministic control. The original archive also supported dynamic scheduling.

The two compilers still analyze their own expressions. Different key domains, guard proofs and time dependencies can change the number of scheduled expressions and history slots. Matching counts alone cannot establish equal code or equal cost.

## External evaluation

Prepare the independent books, gold results and matched controls as in [the study](README.md). From the study scratch environment, use a fresh report directory. Each command below checks one combination. Keep timing serial and use an idle host.

```bash
POC7_REPLAY=1 RUN="$RUN/pilot" ./replay.sh csv-check C myga-base recursive
python csv_compare.py run C myga-base recursive 4 --order FH --replay-native --reports "$RUN/pilot/csv-reports"
```

After verifying both routes, all six revisions and both modes, extract the 24 receipts and validate the pairs against them.

```bash
python pilot_evidence.py "$RUN" "$RUN/pilot/csv-reports" > "$RUN/proofs.jsonl"
python pilot_evidence.py "$RUN" "$RUN/pilot/csv-reports" --pairs --proofs "$RUN/proofs.jsonl"
```
