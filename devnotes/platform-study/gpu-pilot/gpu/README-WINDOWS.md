# GPU pilot on the Windows laptop: install, run, report

This runs the loop pilot's three models (MYGA, ULSG, VA) on the laptop's GPU along two routes. Both are generated
from the same schedule as the CPU loop form:
- **Route a:** CUDA C++, compiled at run time by NVRTC through CuPy.
- **Route b:** C# compiled by ILGPU.

Each route runs in float64 and float32. The C# CPU forms run on the same machine as the baseline. The books are each
model's timing book, 100,000 policies and 1,000,000 policies, built in memory by repeating the shipped policies.
Nothing large is downloaded or stored.

**No GPU was used in preparing this.** The cloud machine has none, so everything here that runs on a GPU has been
checked only by CPU stand-ins (see the last section).

## Steps

The repository is cloned under `C:\claude`, so the pilot folder is
`C:\claude\lifelib\devnotes\platform-study\gpu-pilot`. Open PowerShell (not as administrator) there.

1. **Set up** (about 5–10 minutes, roughly 400 MB of downloads):

   ```powershell
   powershell -ExecutionPolicy Bypass -File gpu\setup_windows.ps1
   ```

   It checks for Git and Python 3.12+, installing them with winget if missing. It also installs:
   - `gpu\.venv` with numpy, psutil and CuPy for the driver's CUDA version: `cupy-cuda13x` 14.2.0 with NVIDIA's
     NVRTC 13.5, runtime-header and crt wheels, and `cuda-bindings` 13.5.1 as a fallback;
   - the .NET 10 SDK 10.0.405 in `C:\claude\dotnet`.

   No CUDA Toolkit and no Visual Studio are needed. At the end it compiles and runs a tiny double-precision kernel
   and prints `nvidia-smi`. Everything is logged to `gpu\results-windows\setup.txt`.
2. **Quick check** (timing books only, one timed run; about 5–10 minutes):

   ```powershell
   $env:PILOT_DOTNET = 'C:\claude\dotnet\dotnet.exe'
   gpu\.venv\Scripts\python.exe gpu\run_gpu_pilot.py --quick
   ```

3. **Full run.** Every model, the timing book, 100,000 and 1,000,000 policies, float64 and float32, CPU and both GPU
   routes; a warm-up then 3 timed runs per case. It takes about 40–90 minutes, mostly the 1-thread CPU runs on
   1,000,000 policies.

   ```powershell
   gpu\.venv\Scripts\python.exe gpu\run_gpu_pilot.py
   ```

   Use `--reps 1` to shorten it; `--routes cupy,ilgpu` runs the GPU alone; `--models myga` runs one model.
4. **Report.** Copy the numbers from `gpu\results-windows\results.md` into `gpu\REPORT-TEMPLATE.md`, saved as
   `gpu\REPORT-WINDOWS.md`. Send back, or commit to the branch:
   - `gpu\results-windows\results.json`, `results.md`, `log.txt` and `setup.txt`;
   - `gpu\REPORT-WINDOWS.md`.

Plug the laptop in and use the Windows power mode "Best performance". Close other programs. The run records the
power plan and whether the laptop is on mains, but nothing that identifies the person or the machine beyond the
CPU and GPU model, the driver and the versions.

## What a run records, per case

- **Kernel time:** the whole book, every chunk; the transfers are kept apart. Best of 3 after a warm-up.
- **Throughput:** policies per second.
- **Transfers:** host-to-device time (book data) and device-to-host time (totals).
- **Compile time:** NVRTC for route a; the ILGPU kernel load for route b.
- **Memory and chunking:** the chunk size (chosen so that one launch takes about 0.25 s, well under Windows' 2 s
  display watchdog), the device data and the peak device allocation.
- **Correctness:**
  - each total checked against the expected totals with the model's tolerance (1e-6 + 1e-10 × |reference|). The
    expected totals are those of the shipped policies, each counted as often as the book repeats it;
  - for float32, the largest relative difference;
  - on the timing book, route a is also checked policy by policy against the shipped references.
- **Errors:** a failing case is recorded with its error text, and the run goes on.

**Device memory.** These figures were measured on the cloud machine from the arrays the runner uploads.

| | MYGA | ULSG | VA |
|---|---|---|---|
| per-policy data, float64 / float32 (bytes per policy) | 320 / 248 | 224 / 172 | 432 / 316 |
| book data at 1,000,000 policies | 0.32 GB | 0.22 GB | 0.43 GB |
| shared tables | 5 kB | 5 kB | 2 MB |
| partial sums per block of 128 policies (quantities × months × 8 B) | 63 kB | 91 kB | 118 kB |
| partial sums at the largest chunk (262,144 policies) | 124 MB | 177 MB | 230 MB |

Every policy's data stays on the device, but the kernels run chunk by chunk:
- Route a sizes the chunk at about 0.25 s per launch, between 1,024 and 262,144 policies.
- Route b uses 65,536 policies (`--ilgpu-chunk`).

The driver also reserves local memory for the policy state: 0.5–3.6 kB per thread (from ptxas), for the resident
threads only, at most about 0.25 GB.

The largest case is therefore under 1 GB, so 8 GiB needs no further splitting. With `--modular`, policy n reads
the shipped data row n mod P, and the per-policy data on the device is nil.

## Likely Windows problems and fixes

| problem | fix |
|---|---|
| `running scripts is disabled on this system` | Run through `powershell -ExecutionPolicy Bypass -File ...` as above. It changes no setting. |
| Long paths (`path too long` while pip installs, or in `gpu\build-run`) | Keep the clone at `C:\claude\lifelib` (short). If it still happens: `git config --global core.longpaths true`, and enable Windows long paths (an administrator sets `HKLM\SYSTEM\CurrentControlSet\Control\FileSystem\LongPathsEnabled` = 1). |
| CuPy does not match the driver (`cudaErrorInsufficientDriver`, or NVRTC errors about the architecture) | `nvidia-smi` must report CUDA 13.x for `cupy-cuda13x` and the 13.5 wheels. With a 12.x driver, the set-up installs the CUDA 12 builds. With an older 13.x driver than 13.5, install `nvidia-cuda-nvrtc==13.0.*` and matching runtime wheels, or update the driver. As a fallback, `--device-route driver` runs route a through `cuda-bindings` without CuPy. |
| `Failed to find CUDA headers` from CuPy | The `nvidia-cuda-runtime` and `nvidia-cuda-crt` wheels are missing from the venv: rerun the set-up. |
| The laptop runs on the integrated GPU (`nvidia-smi` fails, or CuPy finds no device) | Plug in. In NVIDIA Control Panel, Manage 3D settings, set the preferred processor to the NVIDIA GPU, or in Windows Graphics settings set `python.exe` and `dotnet.exe` to High performance. Some laptops have a BIOS or vendor switch (MUX, "discrete only"). |
| Display freezes or `cudaErrorLaunchTimeout` (TDR) | Chunks are sized for about 0.25 s per launch. If the GPU is much slower than expected, rerun with `--ilgpu-chunk 16384`. Raising Windows' TdrDelay (registry, administrator) is the last resort. |
| ILGPU: `no CUDA device` or PTX errors | Check the driver with `nvidia-smi`. ILGPU 1.5.3 needs only the driver; its error text is recorded in results.json. Route a still runs. |
| winget missing or blocked | Install Python 3.13 from python.org and Git from git-scm.com by hand, then rerun the set-up. `-Python C:\path\python.exe` points it at a given Python. |
| The 1-thread CPU runs on 1,000,000 policies take too long | `--reps 1`, or `--sizes timing,100000` for the CPU part. |

## What was checked in the cloud, without a GPU

- **Route a.** The CUDA C++ source of every model and precision compiles with the real NVRTC 13.5.79 for sm_86.
  The same source compiles as plain C++ (g++) into a CPU shim, which drives the model code exactly as the kernel
  does: blocks of 128 stepping through the months together, the same warp-tree reduction order, partials per
  block, and the reduction over blocks. Through the runner's own host code (Book image, uploads, chunking, both
  kernels, copies back), the shim gave:
  - float64: every shipped value bit-equal for MYGA, ULSG and VA, and the timing-book totals within tolerance;
  - float32: largest relative differences of 1.4e-4 (MYGA), 4.0e-2 (ULSG) and 2.6e-2 (VA), over all values.
- **Route b.** Every model and precision was built for ILGPU 1.5.3 and run on ILGPU's CPU accelerator, shaped like
  the GPU (warps of 32, groups of 128). It was checked on the shipped book policy by policy, and on a 256-policy
  book (two groups) as totals. Results are in `gpu\ilgpu_cpu_check.json`. ILGPU's CPU accelerator runs the .NET
  code itself, so it checks the logic, **not** that ILGPU's GPU back end can compile it. That is first tested on
  the laptop.
- **Not checked.** Anything on a real GPU: CuPy's and ILGPU's device compilation and launch, speed, device memory,
  the Windows watchdog, and the Windows set-up script itself.
