# Back-end runs on the laptop under WSL2

Every platform's CPU loop and GPU route run in **one Linux environment**: Ubuntu 24.04 under WSL2 on the Windows
11 laptop (RTX 3070 Laptop GPU, 8 GiB). One runner drives them all. Why Linux:
- Codon and Mojo do not run on native Windows;
- JAX has no GPU support on native Windows.

The pilot's own routes (C# loop, CUDA through CuPy, ILGPU) run as the `reference` entries. They give the comparison
with the earlier native-Windows run.

**Nothing here has run under WSL2 or on a GPU yet.** See the last section.

## 1. Enable WSL2 with GPU support (the owner, once)

1. **NVIDIA driver on Windows:** keep the current Windows driver (621.47, CUDA 13.5 was used in the Windows run).
   WSL2 GPU support comes from the Windows driver. **Install no NVIDIA driver inside Linux.**
2. **PowerShell as administrator:**
   ```powershell
   wsl --install -d Ubuntu-24.04
   ```
   Reboot when asked. Ubuntu then opens and asks for a Linux user name and password.
3. **PowerShell (normal):**
   ```powershell
   wsl --update
   wsl --set-default-version 2
   wsl -l -v          # Ubuntu-24.04 must show VERSION 2
   ```
4. **Optional, `C:\Users\<you>\.wslconfig`.** By default WSL2 gets half the RAM (16 GB here), which is enough.
   For more:
   ```ini
   [wsl2]
   memory=24GB
   processors=16
   ```
   Then run `wsl --shutdown` and reopen Ubuntu.
5. **In Ubuntu:** `nvidia-smi` must list the RTX 3070 Laptop GPU. It is `/usr/lib/wsl/lib/nvidia-smi`, provided by
   the Windows driver. If it fails, update the Windows driver and `wsl --update`, then `wsl --shutdown`.

## 2. Set up (in Ubuntu)

Work in the **Linux file system** (`~/…`), not under `/mnt/c`. Builds and file reads there are several times
slower.

```bash
mkdir -p ~/claude && cd ~/claude
git clone --branch claude/loop-gpu-pilot https://github.com/alexeybaran/lifelib
cd lifelib/devnotes/platform-study/gpu-pilot
bash backends/setup_wsl.sh                    # add --cuda-toolkit if a platform's report says it needs nvcc
```

What the script does:
- installs the build tools, `backends/.venv` (CuPy for CUDA 13 with NVRTC wheels) and .NET 10 in `~/.dotnet`;
- runs each platform's `backends/<platform>/setup.sh`;
- runs a CuPy test kernel;
- writes `backends/results-laptop/setup.txt`.

It asks for the sudo password once, for apt. A platform whose set-up fails is reported, and the rest goes on.

## 3. Run

```bash
export PILOT_DOTNET=$HOME/.dotnet/dotnet DOTNET_CLI_TELEMETRY_OPTOUT=1
backends/.venv/bin/python backends/runner/run_platforms.py --quick        # timing books only, 1 timed run
backends/.venv/bin/python backends/runner/run_platforms.py --workers 1,8  # full: timing, 100,000, 1,000,000
```

Useful options:
- `--platforms julia,rust` runs some platforms only; `reference:cupy` and `reference:ilgpu` are the pilot's routes;
- `--models myga`;
- `--sizes timing,100000`;
- `--precs f32,mixed` (default `f64,f32,mixed`; the precision test runs automatically for f32 and mixed against
  the same platform's f64, so keep f64 in the list);
- `--parts loop` or `--parts gpu`;
- `--parts check-cpu` adds each platform's no-GPU checks;
- `--reps 1`.

`--workers 1,8` matches the Windows run, whose CPU baselines used 8 threads (8 physical cores). `all` means every
logical CPU WSL sees.

The run's duration is unknown: it was not measured. Each command has a 1-hour time-out (`--timeout`). The Windows
run of the reference alone took about 22 minutes for the timing and 100,000 books, with 1, 4 and 8 threads. Plug
in, use "Best performance", and leave the laptop alone during the run.

Results:
- `backends/results-laptop/summary.md`: the headline table. GPU f32 and mixed against the all-core CPU loop in f64
  and in f32, per platform, with each GPU variant's precision-test result;
- `backends/results-laptop/<platform>/results.md` and `results.json`: per platform;
- `log.txt`: everything printed;
- `setup.txt`.

Commit `results-laptop/` without its `*/tmp/` folders (git-ignored), and the set-up log. Write nothing that
identifies the person or the machine beyond CPU, GPU, driver and versions.

## 4. Likely problems

| problem | fix |
|---|---|
| `nvidia-smi` not found or "no devices" in Ubuntu | Windows driver too old or WSL not updated: update the driver, then `wsl --update` and `wsl --shutdown`. Never install `nvidia-driver-*` in Ubuntu. |
| CuPy: `cudaErrorInsufficientDriver` | The driver's CUDA must be ≥ the wheels' (13.5). Check `nvidia-smi` in Ubuntu shows CUDA 13.5. |
| `libcuda.so` not found by a platform | `export LD_LIBRARY_PATH=/usr/lib/wsl/lib:$LD_LIBRARY_PATH` |
| A platform needs nvcc / libdevice | `bash backends/setup_wsl.sh --cuda-toolkit --platforms none` (the toolkit from NVIDIA's WSL repository has no driver) |
| Display freezes, `launch timed out` | The GPU also drives the display: the chunks target 0.25 s per launch. Rerun that platform with `--sizes timing` and report it. |
| Slow builds or file reads | The clone is under `/mnt/c`: clone again under `~`. |
| Out of memory in WSL | Raise `memory=` in `.wslconfig` (step 1.4), then `wsl --shutdown`. |
| A platform fails to build or run | The runner records the error text in its results and goes on. Report it; do not fix platform code on the laptop unless it is a path or version matter. |

## 5. What cannot be checked before the laptop run

- **WSL2 GPU passthrough on this laptop:** `nvidia-smi` in Ubuntu, CuPy and the CUDA driver API under WSL.
- **Every platform's GPU route on a real GPU:** compilation for sm_86 at run time, launch, results, speed, memory.
  In the cloud each platform checks only what its `gpu-check-cpu` can: PTX or SPIR-V produced and assembled, and
  the kernel source run on the CPU.
- **Each platform's `setup.sh` on WSL2 Ubuntu 24.04** (written in the cloud, possibly on another distribution).
- **Speed under WSL2 against native Windows** for the reference routes. The rerun answers it: compare with
  `gpu/results-windows/`.
- **The display watchdog under WSL2 with the new platforms' chunking.**
- **`setup_wsl.sh` itself.** Only its syntax and a dry run were checked; its pip pins installed and ran in the
  cloud and on the laptop's Windows run.
