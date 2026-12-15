## Measured CPU results

Median warm policies per second on the 256-policy book. The original pilot is the exported-schedule loop at the inherited revision with default math settings. The native runs use the default dense cache and one or two workers. Each comparison uses the same projection months, outputs and repeated point order.

| Platform | Product | Recursive 1 | Replay 1 | Replay 2 | Pilot 1 | Pilot 2 |
|---|---|---:|---:|---:|---:|---:|
| Julia | MYGA | 92 | 465 | 311 | 15,975 | 3,989 |
| Julia | ULSG | 31 | 69 | 283 | 8,712 | 11,985 |
| Julia | VA | 21 | 236 | 359 | 1,384 | 2,116 |
| C# | MYGA | 148 | 328 | 475 | 2,522 | 2,937 |
| C# | ULSG | 343 | 252 | 423 | 2,668 | 3,272 |
| C# | VA | 122 | 197 | 195 | 940 | 727 |

Replay warm execution includes the policy loop, validation guards and output accumulation. It excludes data import, recording and JIT. The speed gap against the exported loops is large enough to rule out this replay engine as a drop-in production throughput replacement on this workload. Across the parallel runs, concurrent work prevents attributing a throughput change to worker count alone.

### Custom infrastructure

The Julia runtime and device path comprise about 1,040 lines across native expression binding, revision, replay, artifact loading and the driver. The C# path comprises about 1,250 lines across Roslyn, replay, input binding and ILGPU. Both counts exclude product formulas, project files, fixtures and external compiler libraries. The common Python process runner contributes 345 lines. At each policy’s widest point, the replay allocator needed 64 MYGA slots, 100 ULSG slots and 1,094 VA slots. The complete VA shipped block still carried about four million dependency reads per engine.

### Initial load and code generation

One-worker native replay on the 256-policy book. Registration is the Julia module load, or the sum of Roslyn analysis, generation and IL emission for C#. Analysis within registration and JIT within planning are shown separately when available.

| Platform | Product | Registration s | Analysis s | Plan s | JIT in plan s | Cold replay s | Peak RAM MiB |
|---|---|---:|---:|---:|---:|---:|---:|
| C# | MYGA | 5.58 | 3.19 | 2.84 | 1.16 | 1.09 | 359.90 |
| C# | ULSG | 5.22 | 3.03 | 2.49 | 0.92 | 0.89 | 313.10 |
| C# | VA | 7.80 | 3.42 | 7.49 | 3.25 | 1.32 | 432.98 |
| Julia | MYGA | 4.69 | — | 54.12 | 53.22 | 4.36 | 674.66 |
| Julia | ULSG | 5.86 | — | 110.17 | 106.07 | 18.12 | 706.25 |
| Julia | VA | 5.00 | 1.79 | 61.60 | 59.17 | 4.30 | 845.84 |
| C# | MYGA | 3.39 | 1.80 | 1.69 | 0.81 | 0.49 | 302.42 |
| C# | ULSG | 3.31 | 1.82 | 1.71 | 0.63 | 0.69 | 321.01 |
| C# | VA | 3.70 | 1.83 | 3.70 | 1.67 | 0.60 | 435.00 |

### Development lifecycle

Elapsed seconds from handing off one source revision to getting the checked recursive result. The replay column starts after the recursive result and includes any trace rebuild and further compilation. Assumption edits retain the specialised code in both engines.

| Platform | Product | Arithmetic edit s | Dependency edit s | Replay after arithmetic s | Replay after dependency s |
|---|---|---:|---:|---:|---:|
| Julia | MYGA | 2.71 | 0.76 | 0.34 | 4.62 |
| Julia | ULSG | 1.98 | 1.41 | 1.87 | 5.76 |
| Julia | VA | 5.72 | 1.76 | 1.24 | 13.26 |
| C# | MYGA | 5.84 | 6.32 | 0.03 | 0.19 |
| C# | ULSG | 4.49 | 4.34 | 0.16 | 0.60 |
| C# | VA | 11.02 | 10.61 | 0.58 | 0.59 |

All six demos checked a cached recursive read, an assumption change, an arithmetic edit, a new premium dependency, and the restore. They compared the recursive and replay outputs after the edits. Both runtime paths reused the recorded plan for the arithmetic edit and regenerated it for the dependency edit. A separate MYGA branch test changed an assumption so a previously scheduled Cell became unreachable. Both engines regenerated that plan without compiling new code, then reused it on the next projection. Julia installed one revised method body in each test. C# reused a loaded assembly when restoring the original source.

### Production reuse

The table reports the saved code only, without the host runtime or inputs. Load is the in-process image load. Cold JIT includes planning JIT and JIT in the first projection.

| Platform | Product | Compiled file MiB | Fresh image load s | Cold JIT s | Whole restart and run s |
|---|---|---:|---:|---:|---:|
| Julia | MYGA | 12.30 | 0.27 | 0.00 | 23.39 |
| Julia | ULSG | 12.74 | 0.19 | 0.00 | 13.54 |
| Julia | VA | 16.75 | 0.04 | 0.00 | 10.99 |
| C# | MYGA | 0.05 | 0.01 | 2.03 | 5.66 |
| C# | ULSG | 0.05 | 0.01 | 1.01 | 2.81 |
| C# | VA | 0.08 | 0.01 | 3.40 | 7.68 |

### Full VA timing book

One warm pass after restarting from the saved production artifact, with one worker on the 6,647-policy pilot timing book. Both aggregate outputs passed the original 14,700-value timing checker.

| Platform | Plan s | Warm s | Policies per second | Peak RAM MiB |
|---|---:|---:|---:|---:|
| C# | 3.98 | 27.24 | 244 | 276.12 |
| Julia | 2.53 | 37.39 | 178 | 535.45 |

The full-book runs still paid for the visit plans. Julia’s package image eliminated planning JIT for this workload. The C# assembly reload avoided Roslyn and retained about two seconds of planning JIT. The original laptop VA loops were much faster, and their hardware and parallel configurations differed. The 256-policy table supplies the same-hardware comparison.

Across the six implementations, the shipped book comprises 551,175 output values per platform and execution mode. Each emitted and reloaded FP64 variant passed the original tolerance. The additional reconciliations total 248 checks, 124 per platform.

The Julia `-O1` MYGA ablation and the C# hoisted VA pilot run overlapped other processes. The raw samples retain those observations for a subsequent isolated comparison.

### Device evidence

Offline PTX compilation succeeded for MYGA, ULSG and VA on both engines in FP32 and FP64. The CUDA device was unavailable in this environment. GPU throughput, kernel execution, end-to-end GPU time and real GPU peak memory remain unmeasured.

The FP64 device code passed the shipped reference check for all three products through the Julia host route and ILGPU’s CPU accelerator. FP32 testing reused the pilot’s monthly-total, cash-flow and per-policy state thresholds. Full discrete-cell parity and the full timing-book precision suite require additional evidence. Both host routes passed all three continuous FP32 criteria on all three shipped books. The reported ULSG discrete outputs also agreed exactly. Device FP32 uses float32 formula values with float64 reporting and accumulation. The device host checks do not establish CUDA rounding, memory or throughput.

## Recommendation

Carry C# into the next integration prototype when rapid cold startup, managed deployment and compatibility with existing services drive the choice. It had smaller product artefacts and an inexpensive revision restore. Julia remains a strong authoring choice for teams that need REPL and notebook workflows. In-place method replacement and package precompilation worked and offer different ways to amortise its higher initial JIT cost.

Use the replay engines for interactive projections and correctness work. For a production performance candidate, retain native Cell authoring and test a compact reusable month program for stable policy shapes. GPU ranking requires qualified CUDA runs on the same hardware and books. Use the benchmark’s captured output and phase timings to compare those routes.

Run samples, compile and restart metrics, and device outcomes are preserved in the [results directory](.).
