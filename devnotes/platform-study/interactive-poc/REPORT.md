# Julia and Codon actuarial PoC results

## Correctness

The recursive and generated CPU implementations share the editable model files for each language. The CPU runner lowers the active revision in memory. The scheduler uses the published storage schema and native cell signatures, and both compilers infer local and expression types.

| Check | Julia | Codon |
|---|---|---|
| Recursive FP64 shipped books | MYGA, ULSG and VA bit-equal | MYGA, ULSG and VA bit-equal |
| Generated CPU FP64 shipped books | All 551,175 values pass | All 551,175 values pass |
| Generated CPU FP32 shipped books | All three pass the pilot thresholds, including discrete cells | All three pass the pilot thresholds, including discrete cells |
| MYGA intermediate recursive cells | All 43,177 equal | All 43,177 equal |
| Generated CPU FP64 timing books | MYGA with two workers, ULSG and VA with one worker pass | All three with one worker pass |
| Optimized assumption and two formula edits | All three products pass across all revisions | All three products pass across all revisions |
| Reload in a fresh process | All three Julia package images pass | All three native executables pass |
| Native GPU execution and throughput | Requires NVIDIA hardware | Requires NVIDIA hardware |

The FP64 tolerance is `1e-6 + 1e-10 × abs(reference)`. The original scheduler and exporter produced identical schedules before and after the extension for all three products. The FP32 checks use the pilot thresholds for monthly totals, cash-flow sums, per-policy states and discrete cells. Codon also passed the FP32 timing-book precision checks on all three products.

## Compilation and model editing

The following development measurements came from the Cloud Linux environment while other builds were running. Use them to understand which steps recompile. Repeat on the same idle CPU/GPU machine before comparing throughput or selecting a platform.

- Julia's incremental MYGA recursive test registered the first method replacement in 0.78 s and recompiled the next query in 0.074 s. The dependency-changing edit replaced the same method and produced the next result in about 0.091 s, including 0.080 s of compiler time. Recomputing after the assumption edit compiled zero seconds of model code.
- Julia's optimized MYGA test observed 24.21 s and 14.00 s of first-pass compilation after the arithmetic and dependency edits, respectively. It reuses the loaded, compiled revision when only the assumption changes or when the original source is restored. The optimized loop currently creates a fresh module for a new revision. On the one-worker VA timing book, automatic inlining reported 22.70 s of first-pass compilation and a 7.46 s warm pass. Forced inlining reported 99.80 s of compilation and a 1.79 s warm pass. Both outputs passed. The runs shared the machine with other builds, so the timings should be repeated in isolation. The live optimized demo defaults to automatic inlining. Both verified VA edits completed in 14.21 s and 16.11 s in that mode, including capture, lowering, compilation and execution. The standard build retains the pilot configuration, so the two modes can be measured on the same machine.
- A Julia MYGA package image took 17.53 s to build after generation, occupied 6.29 MB, and loaded in 0.050 s in a new process. The one-worker shipped calculation incurred 0.009 s of residual compilation. The two-worker timing book incurred 7.94 s because the image was warmed with the one-worker shipped path.
- Codon's optimized MYGA development test rebuilt a release executable in 8.99 s and 8.90 s after the two formula edits. The executable was about 196 kB, excluding compiler runtime libraries. The assumption and restored-source steps reused the executable and took 0.090 s and 0.019 s end to end.
- Codon's in-memory optimized MYGA JIT also passed the shipped checks. The C JIT interface reports a combined compilation and execution interval. During that run, the combined call took 17.27 s and the best internal projection pass took 0.00174 s. The release executable is the measured alternative for production.
- Codon's recursive JIT registers each new revision and compiles a typed command dispatcher once. With the dispatcher warm, the MYGA repeat query took about 41 μs and the assumption edit and next query took about 8 ms. The same run spent 15.4 s preparing the first dispatcher and inputs. It spent 33.1 s registering the first formula edit and preparing its dispatcher and inputs.

## GPU and platform assessment

Julia's native GPU path compiles through CUDA.jl. The official Codon 0.20.8 Linux compiler successfully uses NVPTX with the CUDA libdevice artifact. The pilot's X86-only Codon build reports `invalid target 'nvptx64'`. The official Codon smoke test reached runtime startup, where it could not load `libcuda.so`. CUDA.jl reported `CUDA.functional() == false` on this workspace. Both compilers built MYGA, ULSG and VA in FP32 and FP64. The Codon device storage and policy function also passed the MYGA shipped checks when exercised on CPU. GPU device correctness, FP32 and FP64 device throughput, transfer cost and device artifact reuse require the hardware run.

Julia shows a practical route to interactive method edits with native invalidation and short feedback after warm-up. Codon provides small reusable CPU artifacts and an in-memory compiler API. Its command-wrapper and formula-refresh costs remain significant in the release JIT workflow exercised here. For optimized execution, both platforms reuse prepared data and compiled code after an assumption edit. New optimized formula revisions still perform whole-model analysis and compilation. Reuse across changed optimized revisions remains unproven.

The prototype adds about 2,020 lines of handwritten glue, excluding actuarial formulas and tool-generated source. That includes roughly 1,130 lines for shared Python orchestration, validation and lowering, 530 for Julia session and compilation integration, and 360 for Codon JIT and GPU integration. The four extensions in the legacy pilot add 29 lines and remove 11. The scheduling algorithms and compiler source are reused directly.

The common layer adds a narrow Julia expression adapter and typed storage interfaces around the existing scheduler. Codon adds JIT bindings and a native device storage adapter. Both still use the pilot memoization runtime, the ULSG and VA lowering adjustments, and the prepared fixture data. The working prototype covers the benchmark output cells. The current laptop-style large-book comparison has an executable harness. A decision about the unified production platform depends on an end-to-end hardware comparison and isolated lifecycle timings.

## Comparison sources

- Pilot revision and numerical methodology. [GPU pilot at 9786dece](https://github.com/alexeybaran/lifelib/tree/9786dece/devnotes/platform-study/gpu-pilot)
- Historical throughput and hardware. [Original laptop results](https://github.com/alexeybaran/lifelib/blob/9786dece/devnotes/platform-study/gpu-pilot/backends/results-laptop/summary-full.md)
- Recursive runtime baseline. [Toolkit at cac62ffa](https://github.com/alexeybaran/modelx-benchmark-toolkit/tree/cac62ffa/pilot)
