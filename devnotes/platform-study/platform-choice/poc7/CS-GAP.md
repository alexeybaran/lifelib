# C# scheduled worker investigation

The residual speed gap is unresolved. The following observations identify code to investigate. They provide no measured attribution of elapsed time.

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
