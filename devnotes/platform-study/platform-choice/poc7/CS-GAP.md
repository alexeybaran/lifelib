# C# scheduled worker investigation

The residual speed gap is unresolved. The following observations identify code to investigate. They provide no measured attribution of elapsed time.

## Observed W1 development gap

The first 22 pairs include three scheduled workloads with a common block across all three routes. These are fresh process observations from block zero. The times below are microseconds per policy from the median of the three warm passes. The percentage is C# throughput divided by the best observed peer throughput. The own-control ratio uses the fastest warm pass on each side.

| Workload | .NET control | Python | C# | Julia | C# share | C# gap in µs | Own ratio |
|---|---:|---:|---:|---:|---:|---:|---:|
| MYGA base | 224.26 | 90.64 | 1,295.40 | 1,397.17 | 7.00% | 1,204.76 | 0.172 |
| MYGA transfer | 203.22 | 156.77 | 681.97 | 1,430.22 | 22.99% | 525.20 | 0.250 |
| ULSG base | 146.21 | 82.42 | 1,033.98 | 2,157.43 | 7.97% | 951.56 | 0.134 |

The full checked C# schedule trailed both Python and its own prepared .NET control in these observations. The historical MYGA transfer result concerned another build. With one block, order effects are unresolved. VA and W4 have no complete three-route block in this sample. No interval or parity verdict can be inferred. No finalist was selected. The differences in the table remain unattributed.

The source is evidence/screen/screen-pairs.jsonl. Run `python cs_gap.py screen --receipts evidence/screen` with RUN set to scratch and compare the resulting cs-gap-screen.csv with cs_gap_screen.csv. The table retains all 15 workloads and leaves the time fields empty when no common block exists.

## Checked full-report workers

The .NET 10.0.405 SDK built the checked driver and the additional three-pass instrumentation without warnings. For each base product the driver reopened the verified policy image, compiled with tiering disabled for inspection, ran a single full report, and compared its results with the independent oracle. The output image hashes, JIT text hashes and numerical receipts are in evidence/jit.jsonl. Generated source counts are in evidence/cs-structure.csv.

| Product | Scheduled instances | Catch sites | Deferred reads | JIT Run bytes | Static call sites | Range failure helper sites |
|---|---:|---:|---:|---:|---:|---:|
| MYGA | 92 | 92 | 92 | 23,082 | 618 | 19 |
| VA | 194 | 195 | 194 | 95,161 | 1,606 | 60 |
| ULSG | 95 | 95 | 95 | 27,623 | 703 | 27 |

The VA Run method is over four times the MYGA code volume with about twice as many scheduled instances. These counts include cold paths. A static call site may execute zero or many times. In particular a range failure helper does not establish that a bounds check failed. The ULSG fee and withdrawal runs have identical generated source hashes. The native driver also verifies the loaded image.

ScheduledEmitter.cs writes a speculative phase value and any deferred exception to corresponding history slots. A downstream read can observe the error only when it consumes that value. Simply deleting catches can change which policies fail. Keep the error semantics in any timing candidate. The existing diagnostic exception ablation cannot establish a safe improvement. The initial hypothesis to test is that separate checked phase calls and duplicated exception paths inhibit inlining and increase code size. The next controlled comparison needs a matched report width, identical histories and aggregation, a generated nonthrowing status path with the same conditional failure propagation, JIT captures and paired W1 timings. No conclusion about a language limit follows from these counts.

## Replay

After verifying C base cases in CPU mode, run `bash "$p7/jit.sh"` and `python "$p7/diagnostics.py" "$RUN"`. Assembly stays under RUN in a unique jit directory. Source counts can include other completed CPU cases. The loaded report is revalidated independently of the original run.

## Matched C# experiments

All eleven MYGA base variants compiled and passed their shipped 16-column checks. Each of the 110,880 FP64 values matched the reference exactly. Both power variants generated seven eligible cache sites. The plan, formulas, source and report were identical across variants. See cs_gap_builds.jsonl and the offline checks in cs_gap_test.py. These shipped checks do not determine elapsed savings or runtime cache hits.

Run the following from the PoC 7 directory in the same shell as replay.sh, after preparing the benchmark-width controls and verifying both modes. Keep these runs separate from the benchmark campaign. Both use the same exclusive lock. This harness writes its drivers, generated code, images and results beneath a new directory in RUN.

```bash
source runtime.sh
python -m unittest cs_gap_test
python cs_gap.py experiment --workers 1 --case myga-base --blocks 2
python cs_gap.py experiment --workers 1 --workers 4 \
  --case myga-base --case base-2 --case ulsg-base \
  --case myga-transfer --case amount2-2 --case S-fee
python cs_gap.py screen
python cs_gap.py confirm
```

To build and verify shipped reports only, use `--blocks 0`. For example, the following commands first prepare the MYGA base and then use the printed directory to run two paired blocks.

```bash
python cs_gap.py experiment --workers 1 --case myga-base --blocks 0
python cs_gap.py experiment --workers 1 --case myga-base --blocks 2 \
  --prepared "$prepared" --variant short --variant vector --variant fused
```

Set `prepared` to the directory printed by the first command. Reuse verifies the staged source, host binaries, original build receipt, policy, generated source, model and plan hashes. The driver reads the current shipped data from the checked case directory. Before timing, it emits a new policy image and must reproduce the verified image, report and source hashes. The output directory is always new.

The two-block command is a smoke test. Use repeated `--variant` arguments to narrow an experiment. The standard path always runs. Six blocks are the default. Each consecutive pair of blocks uses an independently shuffled order and its reverse. Every timed process performs one warmup and three measured passes. The driver reports the settings seen in the child, the GC mode and vector width. A requested tiered PGO setting alone cannot prove optimized PGO code executed.

| Comparison to standard | Change isolated | Safety condition |
|---|---|---|
| short | Reduce only the active range in each column | Read each active value after its store |
| vector | Add a vector of adjacent report entries, then the scalar remainder | Keep policy addition order for each column and month |
| fused | Add active output stores directly into the worker sum | Preserve per-entry order, checked failures, IDs and worker merge |
| outline | Move each protected phase to its own non-inlined method | Retain the same guard, keys, catch filter, failure slot and evaluation order |
| shallow | Replace the depth-one ring with two scalar slots selected by parity | Keep the same selector for values and exceptions. Exclude full tables |
| pow | Use one toolkit R.PowM cache per eligible generated call | Match the bound System.Math.Pow(double, double) symbol. Route signed zeros, nonpositive bases and nonfinite arguments through Math.Pow |
| fused-pow | Combine direct stores and the power cache | Compare the combined saving to the sum of individual paired savings to detect interaction |
| stable | Disable tiering and tiered PGO | Revalidate the same model, plan and outputs |

The power check compares exact return bits across repeated calls, including negative bases, integral and fractional exponents, NaNs, signed zeros and infinities. Using R.PowM on an unrestricted domain would change invalid-base semantics. R.Pow converts certain exceptions to flags, and its cache compares +0 and −0 as equal. Only finite strictly positive bases with finite nonzero exponents reach the new cache. The existing nested monthly rate implementation using LogP1 and ExpM1 remains unchanged.

The historical prepared-backend sources in gpu-pilot/backends/results-laptop/dotnet-speed/SUMMARY.md and dotnet-speed.diff show why the cache and shallow history are separate experiments. PILOT_SPEED targeted a private generator. The checked compiler already stores history-zero phases as scalars. It also retains failure history that the prepared optimization does not represent. Table<T>.Stride in native-study/cs/InputBook.cs reads precomputed strides. It does not recompute the shape product at each lookup.

In cs/models/va.cs, AvPp retrieves a subaccount by SubaccountId(j) and calls SaPp. Its finite key declaration identifies the count and membership functions. ScheduledEmitter.Add assigns active-set guards per key. A guarded phase or delayed tail triggers the explicit checked-schedule refusal in platform-choice/release/release.patch. Removing that refusal without active-set checks could evaluate invalid subaccounts. The outlined variant keeps those guards. It changes code layout and the location of exception handlers together, so its timing cannot isolate throw cost alone.

## Reading the evidence

Each builds.jsonl record includes separate model, formula, plan, generated code, contract and image digests. The driver checks the shipped IDs, flags and FP64 values against the independent reference, then checks the exact baseline output digest. A changed plan or formula rejects the comparison. Every cyclic aggregate must also match the other variants byte for byte within the same case and worker count. Errors and raw timings remain in scratch. The timing summary in diagnostic.csv uses the median of three passes and reports the median paired difference in microseconds per policy. These comparisons cannot qualify a build.

The counters trial records ticks for reset with buffer clearing, projection with ID checking, per-policy reduction and final merge. Per-worker counts cover all four passes. They include actual phase steps, history reads, caught phase and ordinal exceptions, and the sum of projection lengths. CPU time, allocation and GC counts include measurement overhead. Per-month cost uses summed worker projection ticks. The jit trial saves disassembly and selected IL for the generated candidate, plus separate disassembly for a copy of the validated prepared control. Counter and disassembly runs never enter diagnostic.csv.

The screen and confirm commands read the campaign receipts separately and produce cs-gap-screen.csv and cs-gap-confirm.csv under RUN. For each of the 15 scheduled workloads the peer table reports common complete blocks, the prepared .NET control and all three candidate times in microseconds per policy. The peer share is the fastest median time divided by the C# median time. Each bootstrap resample selects whole common blocks and redetermines the fastest route. A lower endpoint of 0.95 marks practical near parity. The separate own-control ratio uses each side's best warm pass. Full qualification still requires the 100% floor and independent review. Missing blocks leave the comparison incomplete.

No saving, transfer benefit or focal mechanism is established by these scripts alone. The comparison still needs measured before and after runs, review of emitted code and corresponding peer experiments before identifying a cause or attributing a residual gap.

## Short controlled experiments before the handover integration

The two W1 MYGA base blocks in evidence/experiments/cs reverse the variant order and verify every output. The checked driver took 741.74 microseconds per policy averaged over the two block medians. Direct accumulation reduced that figure by 110.60 microseconds, explicit vector addition by 48.53, and the bound power cache by 57.97. These single changes share a baseline. Their effects cannot be added. In the separate instrumented process the projection took 30.73 seconds and reduction 0.52 seconds across warmup and three passes. That worker performed 1.785 billion steps, 3.996 billion history reads and zero caught exceptions. See diagnostic.csv and runs.jsonl. The instrumented timing has different overhead. These observations prioritize reducing history traffic and per-step overhead in the editable converter. Two blocks cannot confirm parity.
