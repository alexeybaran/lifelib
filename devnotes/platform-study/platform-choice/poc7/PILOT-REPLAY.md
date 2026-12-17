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

## First measured build

Commit `137521d6` produced [24 verified reports](evidence/pilot-reports.jsonl). Each worker read the original product tables under trace. Across 4,544,640 report values the maximum absolute difference was 7.96 × 10⁻⁷ rounded upward. All entries passed their individual thresholds and all IDs and flags matched. Verification included the three edited books. The checks cover the benchmark fields. The earlier full decision suite remains separate.

See [warm and process timings](PILOT-MEASUREMENTS.md) and [raw matched pairs](evidence/pilot-pairs.jsonl). Each side runs one warmup followed by three passes. The host allows four CPUs by quota. This sample uses four workers and the three original books. Loop pairs run control first and recursive pairs run candidate first. With one pair per case the order effect and host variation cannot be separated from a code difference.

| Base book | Monthly instances H / C# / Julia | Maximum output delay H / C# | Julia first full tick |
|---|---:|---:|---:|
| MYGA | 79 / 79 / 79 | 0 / 0 | 0 |
| VA | 175 / 191 / 201 | 11 / 11 | 22 |
| ULSG | 95 / 94 / 95 | 0 / 0 | 1 |

A scheduled instance represents a calculation at one fixed set of selector keys. Some calculations are only evaluated on demand. Some scheduled instances are guarded and skipped on the actual book. Counts therefore describe emitted code, not executed instruction counts.

### Residual differences observed in generated code

* **C# recursive.** All three candidates took over twice the best warm control time. The VA image has 221 cells including 57 scalars, 121 MemoF, 25 MemoL, 17 MemoF2 and one MemoN. H has 195 cells. The candidate contains 65 cycle guards and 163 sparse overflow paths. H's typical wrapper only probes, computes a miss and stores it. The native wrapper also supports keys outside the compact domain and exact cache sentinel values. The control pools items through a registry. The candidate resets a worker in place. Both visit report quantities inside the month loop and run with server GC.
* **C# loops.** VA and ULSG won the initial best-pass comparison. MYGA lost despite matching the phase count. The MYGA candidate initializes 29 policy constants against 47 in H. In particular its nested credit calculations still call policy accessors inside monthly evaluation. One keyed cache alternates between scenario inputs that have separate slots in H. A slower second measured pass also makes this row sensitive to the summary statistic.
* **Julia loops.** MYGA's outer lazy calls have three month slots. H also caches seven nested calls. VA expanded a dynamic fund selector into sixteen caches. The control leaves those calls generic. Its four declared caches include one shifted read that does not hit a same-month slot. The native annual withdrawal scan can reach eleven months forward. The planner adds a second eleven-month allowance for the anniversary argument in changes.jl. The control recognizes the tighter combined bound. The dense plan can skip 56 VA instances for the observed selector domain.
* **ULSG.** The native lapse calculation can read next month's lapse status, whereas H can use the current grace expiry. The native schedule starts full execution one tick later even though the C# report columns themselves are undelayed. The S-fee revision introduces another scheduled dependency in each native implementation.

These differences locate extra or missing operations. The timing pairs alone cannot assign a number of seconds to any one of them.

### Julia recursive allocation and startup

The candidate and control created the same number of projection items in each pass. The generated Julia spaces declare 144, 221 and 158 cells for MYGA, VA and ULSG. The corresponding toolkit files declare 127, 195 and 130. Unrequested cells need no formula evaluation, but the per-item cache layout and reset work can still differ. The timed candidate allocates 4,455,912 bytes on MYGA, 22,472,120 on VA and 684,813,496 on ULSG in each warm pass. The control does not expose a directly comparable allocation counter.

The control runs from a prepared Julia package. The candidate stages code and compiles the new expressions in a fresh process. The candidate process walls are 95–108 seconds for the base recursive cases, including all four passes. Compilation statistics on a multithreaded worker can include overlapping work. They must not be subtracted from elapsed time as a serial phase.

A [sampled allocation profile](evidence/pilot-ulsg-allocations.txt) on 270 cyclic ULSG policies located the largest allocations in the toolkit's native Julia decimal rounding routine. Both coi_rate and sg_coi_rate format a fixed decimal string and parse it back. The pinned control uses the same helper in both places. This explains a source of allocation in F. It cannot establish that the control allocates less or that rounding explains the elapsed time gap.

To repeat the diagnostic, use a disposable copy of the replay worker with [the Julia probe](profile_allocations.jl) loaded via `-L` and call `allocation_probe(run)` at the start of replay_times. Run one worker on 270 policies. The probe warms once and samples one percent of allocations during a second pass. Its rows show sampled bytes by type and stack. This instrumented process exits after profiling and supplies no benchmark times.

## Changes after the first measurements

* The C# generator now keeps the toolkit lookup on the cache-hit path. Dense misses handle cycle detection, reserved values and large sparse keys separately. The same guard rules govern edits and verification.
* The Roslyn loop generator follows nested pure calls and passes the policy state through them. MYGA now carries 38 policy constants and 21 pure methods, up from 29 and nine. It still uses a shared typed scenario-key cache. The checked fallback retains the original methods in case policy initialization fails.
* Julia now allocates same-month slots inside pure methods. A forwarded generic selector stays dynamic. A shifted month bypasses the slot. The generator verifies constant selector assumptions at runtime before sharing a slot. The first implementation treated attained age as a clock argument and moved two additional MYGA mortality calculations out of the schedule. That intermediate report passed numerically. A regression test now distinguishes clock arithmetic from lookup keys computed by other cells.

For the second comparison, rerun the six C# revisions in each mode and the three original Julia loop cases. Pass the original 24 receipts to `--proofs` and the new receipts to `--updates`. The external checker requires the same source CSVs, control identity and verified output digest for a replacement build. The initial Julia recursive timing remains separate. The follow-up changes to loop.jl affect its input manifest even though the recursive generator has not changed.

[Follow-up measurements](PILOT-FOLLOW-UP.md) use the [replacement reports](evidence/pilot-updates.jsonl) and [raw timing records](evidence/pilot-follow-up.jsonl). All 15 report digests match the originals. The timings are separate process launches on a shared host.

The C# MYGA loop best pass fell from 1.2941 to 0.9520 seconds as H moved from 0.7084 to 0.7955 seconds. VA was within 1% on the second best-pass comparison, but its median ratio was 0.849. ULSG changed from ahead to behind. Repeated control measurements also moved, so the change in either result cannot be attributed entirely to the generator.

The Julia MYGA schedule now has 79 monthly instances and ten lazy slots. VA has 200 instances and three active same-month slots. Its fourth control declaration is read with a shifted month. ULSG has 92 instances and two lazy slots for rop_rate and rop_ratio. The native analysis follows the local anniversary variable into the checked return-of-premium table helpers. H schedules all three related calculations monthly. The native report digest remains unchanged.

The [rejected ULSG attempt](evidence/pilot-failures.jsonl) produced [8,000 recoveries](evidence/pilot-ulsg-rejected.json) across four passes. Its elapsed times do not enter the comparison. A diagnostic rerun identified an out-of-range speculative read in pols_lapse_grace on zero-based rows 2 and 7, after 732 and one committed ticks respectively. Only the prior month's value feeds the requested fields. Clamping the last-use bound to the horizon caused one unused calculation to read is_lapsed past that horizon.
