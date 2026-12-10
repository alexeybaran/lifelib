# <platform>: back-end report

Copy to `backends/<platform>/REPORT.md` and fill. Write only numbers you measured, and say where:
- "cloud" = the agent's machine, no GPU;
- "laptop" = the runner's results, filled in later.

## Summary

- **No GPU execution was done in the cloud.** (Keep this line unless you really ran on a GPU; then say where.)
- What is delivered:
  - loop form: models;
  - GPU form: route(s), precisions;
  - what is missing.
- The three things a reader should know about this platform's GPU route:

## Tool chain

| item | value |
|---|---|
| language and version | |
| CPU compiler / JIT and flags (FMA contraction, fast-math) | |
| parallel mechanism for W workers | |
| GPU route: native or `cuda-cpp-hosted`; library and version; why this one | |
| GPU compiler (to PTX / SPIR-V / cubin) and FMA setting | |
| CUDA version needed; driver-only or Toolkit | |
| `pow` used (CPU, GPU) | |
| how the code is produced from the schedule (generator, macros, tracing) and its size (lines) | |

## Correctness (cloud)

| model | check | result (checker line: within tolerance / bit-equal) |
|---|---|---|
| MYGA | loop shipped / timing | |
| MYGA | GPU float64 checked without a GPU (what exactly ran) | |
| MYGA | GPU float32: largest relative difference | |
| ULSG | … | |
| VA | … | |

## Verification without a GPU (`gpu-check-cpu`)

For each model and precision, give the `checks` list:
- PTX or SPIR-V produced? assembled for sm_86? registers, stack, spills;
- CPU execution of the same kernel source: per-policy result;
- what could **not** be verified before the laptop.

## Timings (cloud CPU only; the laptop table comes from the runner)

| model | book | loop 1 worker s | loop W workers s (W = ?) | policies/s | build s |
|---|---|---|---|---|---|
| MYGA | timing | | | | |

## Device memory per policy

- Book data (bytes per policy, float64 / float32):
- Partials per block of 128:
- Local memory per thread (state and rings):
- Largest chunk:

## Differences from BACKEND-TASK.md and why

## Open points for the coordinator
