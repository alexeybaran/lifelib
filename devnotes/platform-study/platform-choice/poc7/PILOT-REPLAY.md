# Native reproduction of the GPU pilot's CPU paths

The [monthly scheduling audit](SCHEDULING.md) supersedes the earlier loop phase counts and delays below. Earlier measurements describe the builds at the time of each experiment.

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

## How conditional dependencies enter the schedule

Both loop generators start from report columns and follow the editable formulas. A node is a monthly method with its fixed selector arguments. A read carries a target and a month offset or bounded range. Dynamic keys need a proved domain or a checked lookup. In Julia the generated report includes `SCHEDULE_PLAN`. Roslyn emits the order and dependencies in `plan.json`.

Julia's [reduce_branches and emit_step_body](../../native-performance-recovery/jl/loop.jl) and the [Roslyn rewriter](../../native-performance-recovery/cs/ScheduledEmitter.cs) remove unreachable branches when the bound arguments settle a condition. For policy-dependent conditions, the planner accounts for all possible reads. The generated expression preserves the original branch and short-circuit order. A scheduled producer can run even if a particular consumer skips its read. Lazy calls and checked storage prevent a speculative error from automatically becoming a report error. If the combined dependency graph cannot be scheduled, a conservative compiler can reject a model with mutually exclusive branches.

For the ULSG benchmark the dependency chain includes the following path.

```text
pols_if(t)
  pols_if_at(t, BEF_DECR)
    pols_if_at(t, BEF_NB)
      pols_lapse_grace(t - 1)
        is_lapsed(t - 1)
        is_lapsed(t)       only if the previous test was false
```

With a horizon of L, the last requested month is L−1. This path needs the lapse quantity through L−2 and the status through L−1. The updated plan keeps a one-tick delay for the lapse quantity and a last-use offset of −1, removing the extra drain tick. A direct request for the lapse quantity still requires the later status. The regression test exercises both graphs.

## Do the three compilers produce equivalent schedules?

The [VA schedule inventory](evidence/pilot-va-schedules.json) compares the actual editable Python/C++ plan with both native plans. It uses 20 fields on all three routes. Regenerate it with `python schedule_audit.py path/to/va.json path/to/plan.json path/to/report.jl`. Those files are the Python candidate's CPU schedule, the verified Roslyn plan and the verified Julia report. The inspector is outside the native workers.

| VA feature | Python → C++ | Roslyn → C# | Julia |
|---|---|---|---|
| Monthly instances | 175 | 191 | 200 |
| Subaccount balance representation | Nine positions × four states | Nine IDs × four states | Sixteen IDs × four states |
| Investment return and unit growth | On demand | Eighteen guarded monthly instances | On demand |
| Annual withdrawal check | Running prefix | Guarded scan | Bounded scan |
| Maximum delay | 11 | 11 | 22 |

**Accounting for every extra phase.** Python includes the position-to-ID resolver sa_pp_1, quarterly state phi_glwb_vix_at and entry balance rb_entry_bef_wd. The native routes implement those operations with a direct keyed request, a quarterly recurrence and an entry-month history read. C# adds 18 rate instances and an inflation calculation, giving 175 − 3 + 18 + 1 = 191. Julia adds 4 × (16 − 9) subaccount instances, giving 175 − 3 + 28 = 200. Its dense worker skips 56 phases on the observed key set. Emitted counts by themselves do not predict elapsed time.

**Where timing differs.** Python's wd_in_year retains the running result through month t. The full-year lapse request reads it at the anniversary with an eleven-month bound. Roslyn uses a guarded annual scan and matches all 20 output delays. Julia independently bounds the scan at −11 through +11 and the anniversary argument at 0 through +11. Their composition yields 22. Tightening that bound requires a proof that the scan and the caller refer to the same contract year, including edits and the partial last year. Copying the number 11 into a plan would be unsafe.

**How the quarter calculation changed.** In the first VA loop run the Julia worker allocated 1,681,650,280 bytes in each warm pass. A [one-worker allocation sample](evidence/pilot-va-allocations.txt) on 276 policies showed boxed floating-point values and exceptions in the VIX recurrence. The generated worker restarted a scan from the first quarter on each request. The handover carries the quarterly value forward. The revised worker reuses the existing native per-policy prefix slot for a proved decreasing recurrence. Requests for the same quarter read it directly, later quarters resume, earlier quarters rebuild, and a new policy invalidates it. The tests exercise all four cases.

## Results after the last-use and quarter fixes

The [recovery table](PILOT-RECOVERY.md), [pair records](evidence/pilot-recovery.jsonl) and [verification receipts](evidence/pilot-recovery-reports.jsonl) cover the corrected ULSG loop, the VA prefix change and the C# recursive cache-hit change. For each revised worker, validation requires the corresponding original control, CSVs and output digest. The Julia ULSG measurement predates the quarterly-prefix change. The MYGA loop and recursive Julia measurements predate both loop changes. Each ratio below is from the latest measured build of that particular case. This is a development history across builds.

| Best warm H/F, four workers | MYGA | VA | ULSG |
|---|---:|---:|---:|
| C# recursion | 0.394 | 0.458 | 0.528 |
| C# loop | 0.836 | 0.992 | 0.692 |
| Julia recursion | 0.657 | 0.762 | 0.728 |
| Julia loop | 1.029 | 0.917 | 0.830 |

The corrected ULSG loop completed all passes with zero recoveries. Its best warm pass was 0.976 seconds against 0.810 seconds for H. VA reduced warm allocations from 1,681,650,280 to 5,783,208 bytes per pass. The best Julia VA time fell from 5.331 to 0.741 seconds, against a fresh H of 0.679 seconds. The median ratio was 1.117. The changes removed a large measured cost. Best-pass parity remains open.

All 19 retained pairs passed independent aggregate checks with no strict deviations. The C# fast-hit change did not recover recursive parity. The generated miss paths still track active keys on recursive edges and support sparse and reserved values. Their individual contributions to time remain unmeasured.

These are four-worker screens. They do not establish parity across products, edited workloads, worker counts or the required confirmation blocks. No eight-worker measurement was attempted on the four-CPU quota. The earlier correctness suite and control receipts retain their own build identities.

[Final Julia loop reports](evidence/pilot-final-julia-loops.jsonl) cover the three base books and all three business edits with the same loop.jl SHA-256 `bb39be98a60e73d9b5ba5aff241c50aa7e51e9c8a832cd2e6c11bf59b869b4e2`. All six match the first verified numerical output digests. These report checks do not replace the earlier measured builds. Use `--mode cpu --route J` with pilot_evidence.py to collect them.
