# Loop-GPU pilot: run it on the Windows laptop

This folder holds a small pilot. A tool turns the MYGA liability model, written as relationships (one Python
formula per Cell), into a fixed loop over months. The loop form is then timed against the memoised-recursion form
on the CPU, and run on the GPU. What it found so far, and what the GPU run will add, is in [REPORT.md](REPORT.md).
This page is only about running it.

## The one command

Open PowerShell (no administrator rights needed) in this folder (`devnotes\platform-study\gpu-pilot` of a plain
clone of the repository) and run:

```powershell
powershell -ExecutionPolicy Bypass -File .\run_pilot.ps1
```

`-ExecutionPolicy Bypass` applies to this one run only and changes no setting. Options:

| option | effect |
|---|---|
| `-Quick` | books of 11,200 and 100,000 policies only, best of 3: a check that everything works (about 5–10 minutes) |
| `-GpuRoute cupy` / `driver` / `none` | force one GPU route, or CPU only (default `auto`: CuPy first, then cuda-bindings) |
| `-Python C:\path\python.exe` | use an installed Python (3.13 preferred) instead of downloading the private one |
| `-MaxRepSeconds 0` | always best of 5. By default, a measurement whose single run is long gets fewer warm repetitions, at least 2, so that it takes about 300 s; the number used is recorded |

Plug the laptop in, close other heavy programs, and leave it alone while it runs. The timings are only useful if
the machine is otherwise idle.

## Expected duration

About **35–60 minutes** for the full run. The estimate scales the times measured on the 4-core cloud machine by the
laptop's core count. Most of the time is the CPU baseline: memoised recursion on one thread over 1,000,000
policies takes 2–4 minutes per run on such a machine. The GPU part takes a few minutes. With `-Quick`, about
5–10 minutes.

## What it does, step by step

1. **Private Python.** Downloads Python 3.13.17 from `api.nuget.org`: NuGet package `python`, 14.8 MB, a
   plain zip of the official CPython build. It checks the file's SHA-256 and unpacks it into
   `.pilot_env\python\`. There is no installer and nothing is registered. If the download fails, it falls back to
   an installed Python (`py -3.13`, `py -3.12`, `py -3.11`, `python`).
2. **Packages.** Creates a virtual environment `.pilot_env\venv\` and installs pinned, hash-checked wheels from PyPI
   (`windows\requirements-*.txt`):
   - always: numpy 2.5.3 and psutil 7.2.2 (12.1 MB);
   - GPU route 1 (primary): `cupy-cuda13x` 14.2.0 with NVIDIA's `nvidia-cuda-nvrtc` 13.5.79 (the CUDA run-time
     compiler), `nvidia-cuda-runtime` 13.5.76 (headers), `nvidia-cuda-crt` 13.5.79 (headers) and
     `cuda-pathfinder` 1.9.1: 85 MB on top of the base;
   - GPU route 2 (fallback): NVIDIA `cuda-bindings` 13.5.1 (NVRTC and the CUDA driver API, without CuPy):
     8 MB more.

   **No CUDA Toolkit is installed or needed.** The NVIDIA display driver already provides the CUDA driver
   (`nvcuda.dll`). If one route's packages fail to install, the run continues with the other, and then with the CPU
   alone.
3. **C compiler.** Finds Visual Studio 2022 Build Tools with `vswhere.exe` or the standard paths. It loads the x64
   environment (`vcvars64.bat`) into this PowerShell process only, then compiles the generated C with `cl.exe`.
4. **Self-test.** Checks that the GPU is visible, then compiles a tiny double-precision kernel with NVRTC, runs it
   and compares it with NumPy.
5. **Correctness.** Runs every back end (recursive, loop on the CPU, loop on the GPU, and the GPU driver logic on
   the CPU) on the 14 shipped policies and on the 11,200-policy timing book, and checks each with
   `inputs\check_myga.py`. A perturbed book is then checked against the recursive form.
6. **Formula-change demonstration.** Adds a charge to the account-value formula, regenerates, rebuilds and re-runs,
   and times each step.
7. **Benchmark.** Books of 11,200, 100,000 and 1,000,000 policies, plus a perturbed 100,000-policy book, are run
   by:
   - the recursive form on 1 thread and on all cores;
   - the loop form on 1 thread and on all cores;
   - the loop form on the GPU, with block sizes 64 and 256 also tried on the largest book.

**Download: about 120 MB in total** (Python 14.8 MB, packages 105 MB). **Disk:** an estimated 0.5 GB under
`.pilot_env\`, not measured. Network use: only `api.nuget.org` (Python) and `pypi.org` / `files.pythonhosted.org`
(packages).

## Where things go, and how to remove them

| folder | content |
|---|---|
| `.pilot_env\` | private Python, virtual environment, pip and CuPy caches |
| `build\` | generated and compiled code |
| `results\` | what to send back |

Nothing is written outside this folder except files that the NVIDIA driver itself manages. To remove everything,
delete `.pilot_env\` and `build\`, and `results\` once it has been sent. Both `.pilot_env\` and `build\` are git-ignored.

## What to send back

The `results\` folder, or at least these four files:

- `results\pilot_results.json`: every measurement, error, version and setting;
- `results\pilot_table.md`: the same, as tables;
- `results\pilot_log.txt`: the full log, including every error with its text;
- `results\pilot_setup_log.txt`: the set-up steps.

`results\check\` holds the per-back-end outputs that `check_myga.py` read. It is small and optional.

The files hold nothing identifying beyond the CPU and GPU model, core count, memory size, Windows version, driver
version and package versions. No user name, host name, path outside this folder or serial number is recorded.

## If something fails

The run does not stop at the first failure. Every failed step is in `pilot_log.txt` with its error text.

- **The GPU route fails** (CuPy, then cuda-bindings): the CPU back ends are still measured, and
  `pilot_results.json` → `gpu_setup.tried` says why each route failed.
- **The C compiler is not found:** nothing can be built. Install "Desktop development with C++" (or the MSVC
  v143 x64/x86 build tools) in Visual Studio Installer and run again.
- **The private Python cannot be downloaded:** install Python 3.13 from python.org and run again, or pass
  `-Python`.

## Files in this folder

| path | what |
|---|---|
| `looptool\` | the scheduler, "convert to loop" (Python): `model.py` parsing, folding and types, `absint.py` time offsets, `schedule.py` classification, order and diagnostics, `emit_c.py` code generation |
| `runtime\` | hand-written, model-independent parts: Python semantics in C (`pyrt.h`), drivers for the loop, recursive, GPU and GPU-on-CPU forms |
| `pilot\` | build, GPU routes, harness, orchestrator (`run_all.py`), formula-change demo |
| `model_config.json` | the only model-specific declaration the tool reads (plus the harness's perturbation ranges) |
| `inputs\` | a copy of the verified MYGA inputs and `check_myga.py` |
| `windows\` | hash-locked requirement files |
| `results\cloud_cpu\` | the CPU results measured in the cloud |
| `REPORT.md` | findings |
