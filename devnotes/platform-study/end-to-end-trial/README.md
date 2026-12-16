# PoC 4 handover

Start with [the funding decision](DECISION.md), [results by architecture](COMPARISON.md), [compiler ownership](COMPILER-OWNERSHIP.md) and [raw trial requirements](BRIEF.md). These are research results. Keep modelx/Cython in production.

## Check the archived run

From the repository root, offline with Python 3 and GNU coreutils, run

```bash
bash devnotes/platform-study/end-to-end-trial/replay.sh summarize
```

This checks the file manifest, exact case sets, saved results, selected worker identities and sample counts before printing warm medians and ranges. The [evaluator](eval/README.md) separately reconciles the original logs and receipts. To repeat that reconciliation with the Python dependencies installed, run

```bash
cd devnotes/platform-study/end-to-end-trial
python eval/audit.py
python historical.py | diff -u evidence/history.jsonl -
git diff dcc22906dfa85cedc9be60ef7c3618f652ecb176 HEAD -- .
```

[Protocol freeze](FREEZE.md) was commit 23bb1397. Candidate and independent evaluator files were collected in d4dab3fc. Only this subtree changed. [Inputs](inputs.lock) are Git tree IDs. The exact pilot workers come from 0925d0bc, with final reference checks and the laptop archive from the later handover. [All 45 historical rates](evidence/history.jsonl) match the brief after rounding. Flags, samples and precision verdicts are preserved. No ratios use laptop timings.

## Rebuild

Use a full Git checkout with the three commits in [preflight](evidence/environment.log). Select a Linux x86-64 host with at least four cores. The run used 16 GiB and a four-CPU quota. Provide Python 3.12.14 with [requirements](requirements.txt), GNU g++ 14.2 and libgomp, Bash, jq, patch, strace, taskset and bubblewrap with user and network namespaces enabled. Use the .NET SDK 10.0.405 with bundled Roslyn, runtime 10.0.16, and Julia 1.13.4. The Python interpreter's prefix must remain readable inside the namespace. Provide the original Julia dependencies with

```bash
python -m pip install -r devnotes/platform-study/end-to-end-trial/requirements.txt
julia --project=devnotes/platform-study/gpu-pilot/backends/julia -e 'using Pkg; Pkg.instantiate()'
```

The trial computer also supports its provisioned /workspace tool paths. Run each rebuild with a fresh absolute POC4_HOME, or omit it to create a fresh temporary directory. An existing ready directory is for repeating measurements with the same source, inputs and SDKs only. Delete nothing from the checkout. The launcher prints the receipt directory. Filesystem paths in archived logs identify the original processes and can be absent on another machine.

| From the repository root, append a mode to `bash devnotes/platform-study/end-to-end-trial/replay.sh` | Action |
|---|---|
| preflight | Resolve tool versions and source pins, verify input trees and historical rates, report device absence. |
| verify | Stage pinned controls, generate independent raw oracles, exercise model changes and isolated builds, run the reviewer and verify all outputs. |
| cpu | Include verification, fresh process and repeated-use trials, serial timing, precision and the separate ULSG sensitivity run. |
| gpu | Require a visible NVIDIA device, rebuild and verify first, then run [the device subset](#nvidia). |
| all | Include CPU and device stages. If the device is absent, attempt PTX generation and return partial status. |
| summarize | Check and read committed evidence. A second argument names another directory for printing its measurements. |

Use `POC4_PROTOCOL=recorded bash devnotes/platform-study/end-to-end-trial/replay.sh all` for the shorter timing matrix represented here. The default [campaign](campaign.sh) requests additional native and scale rotations, which can run for hours. Both modes keep CPU jobs serial and pin the first four permitted CPUs. POC4_CORES overrides the CPU list. On this host the individual stages were run and repaired incrementally. The assembled full command has not been rerun from an empty checkout. The preflight, offline summary and no-device exit were tested. A failed implementation, missing input, missing dependency or mismatched receipt is not a pass. Exit 2 also denotes an explicitly incomplete matrix. Consult the saved verdicts, including precision failures. Earlier invalid attempts are evidence, not warm-up samples.

## NVIDIA

Install a matching driver, NVRTC 13.0.88, nvJitLink 13.0.88 and set PILOT_CUDA_LIBS to their directory. Restore ILGPU and ILGPU.Algorithms 1.5.3 through NuGet. Set PILOT_LIBNVVM and PILOT_LIBDEVICE to libnvvm and libdevice.10.bc as described in the [original setup](../gpu-pilot/backends/dotnet/setup.sh). The [Julia project](../gpu-pilot/backends/julia/Project.toml) pins CUDA.jl 6.6.0 and JSON 1.13.4. With these dependencies installed, run

```bash
bash devnotes/platform-study/end-to-end-trial/replay.sh gpu
```

[Device driver](precision_run.py) requests the original three workers and the five new Python-generated jobs. It checks FP64, shipped decisions, cyclic totals and FP32 thresholds, retaining raw worker timing, flags and precision failures. It does not substitute a CPU accelerator. The new C# and Julia engines have no edited device kernel. Real GPU rows, full-scale repetition, independent device ID output, memory limits and contested rotations remain open. No GPU host was available to validate the driver itself. A no-device invocation exits 2 before building. [Generated PTX](evidence/generated/kernel.ptx.gz) is compilation evidence only.

## Evidence map

* [Typed Python](py/README.md), [Roslyn](cs/README.md), [Julia](jl/README.md) describe authoring, compiler restrictions, declared domains, timings of repairs and source-level traces. The old lowerer failure, nonblind changes, ledger checks and independent reviewer are in [eval](eval/README.md).
* [Source and environment](evidence/environment.log), [controls](evidence/controls.jsonl), [run receipts](evidence/verified.jsonl), [new changes](evidence/changes.jsonl), [release checks](evidence/release-check.jsonl), [distinct exposures](evidence/distinct.jsonl) and [method reconciliation](evidence/audit.jsonl) support the counts. [Matched control](matched.py) is evaluator-only. Release builds use the original compiler defaults. The old C++ control is never provided to a candidate.
* Cold invocations and earlier failures are included. The initial Julia build omitted PILOT_DATA and the first VA invocation timed out during precompilation. The run command generates, loads and JITs the original Julia model itself. [Retry](evidence/julia-retry.jsonl) passed. The [Python](evidence/python-open.log.gz), [C#](cs/evidence/open.log.gz) and [Julia](evidence/julia-open.log.gz) namespace traces cover changed input, no Python executable on the native search paths and no prior schedule. The [Julia retry](evidence/julia-isolated-retry.log) used an additional [namespace wrapper](julia-isolated.sh) after normal staging. Python and C# staging restrictions are documented separately.
* The trial does not assert complete qualification for any route. The remaining experimental gaps and the reason for choosing a bounded investment are in [the comparison](COMPARISON.md).
