# legacy-c: the first route (C back ends) and the parked GPU material

**Not a deliverable; not maintained.** The coordinator's instructions moved the pilot to emit C# for .NET (see
`../README.md` and `../REPORT.md`). What is here is kept as a record and as a cross-check. Its paths were not
updated when it was moved here, so it does not run as it stands.

| path | what | state when moved |
|---|---|---|
| `emit_c.py` | the C generator, loop and recursive forms, from the same schedule as `../looptool/` | MYGA and ULSG: both forms reproduced every shipped value and every timing-book total bit for bit (gcc 13.3 and clang 18.1, `-std=c99 -pedantic-errors`, zero warnings) |
| `runtime/` | Python semantics in C (`pyrt.h`); drivers for the loop and recursive forms; the CUDA driver `drv_gpu.cu` and its CPU shim | as above |
| `pilot/` | build, harness, orchestrator and the GPU host code (`gpu.py`: CuPy and cuda-bindings routes, and a CPU-simulated device) | as above |
| `results_cloud_cpu/` | the C route's results for MYGA and ULSG on the timing books (4-core cloud Xeon): loop against recursive 4.35x / 4.41x on 1 thread and 4.26x / 4.35x on 4 threads | measured 2026-12-09 |
| `run_pilot.ps1`, `windows/` | **parked**, unverified: the Windows package for the GPU run (private NuGet Python 3.13.17, hash-locked CuPy 14.2.0 or cuda-bindings 13.5.1 with NVRTC 13.5 wheels, MSVC through vswhere) | parked by the coordinator before any run on Windows; never run |

The GPU work that was done before parking:
- The CUDA kernel compiled for sm_86 with the real NVRTC 13.5.79: 166 registers, a 624-byte stack frame, no spills.
- The GPU host logic was verified on the CPU shim. On the 14 MYGA policies it was bit-equal; on the timing book
  and a perturbed book it was within tolerance.
- That shim check found and fixed a kernel bug: stale block partials past a block's longest horizon.
- No GPU run took place.
