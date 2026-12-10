# Back-end runs on the laptop under WSL2

Seven platforms run in **one Linux environment**: Ubuntu 24.04 under WSL2 on the Windows 11 laptop (RTX 3070 Laptop
GPU, 8 GiB; 8 physical cores). The platforms are julia, rust, dotnet, codon, mojo, cpp and jax; `python`, the
Python-hosted C kernels, is an optional extra. One runner drives them all, with the commands of BACKEND-TASK.md.
Why Linux: Codon and Mojo do not run on native Windows, and JAX has no GPU support there.

**What has run before the laptop:** the CPU parts of `--stage quick`, in the cloud, for every platform (results in
`results/backends/dry-run-quick/`: data-prep, the loop form in f64, f32 and mixed on 1 and 4 workers, the checks
without a GPU, the precision tests, and the DV01 device-order totals of the kernels run on the CPU). Everything
passed on every platform. The only failing test was the known one: ULSG's precision test in all single (f32), which
the converter's stable forms now fix. **That dry run predates the stable forms, one-route CS01 and the 1 bp DV01;**
the back ends are being regenerated, and the dry run will be repeated before the full laptop run (the quick stage
on the earlier commit remains useful to shake out WSL and GPU launch problems). No GPU command has run on a GPU.
See the last section.

## 1. Enable WSL2 with GPU support (the owner, once)

1. **NVIDIA driver on Windows:** keep the current Windows driver (a CUDA 13 driver, R580 or later). WSL2 GPU support
   comes from it. **Install no NVIDIA driver inside Linux.**
2. **PowerShell as administrator:** `wsl --install -d Ubuntu-24.04`. Reboot when asked; Ubuntu then asks for a
   Linux user name and password.
3. **PowerShell (normal):** `wsl --update`, then `wsl --set-default-version 2`, then `wsl -l -v`. Ubuntu-24.04 must
   show VERSION 2.
4. **`C:\Users\<you>\.wslconfig`.** All 8 cores and enough memory for the 1,000,000-policy books:
   ```ini
   [wsl2]
   memory=24GB
   processors=16
   ```
   Then run `wsl --shutdown` and reopen Ubuntu.
5. **In Ubuntu:** `nvidia-smi` must list the RTX 3070 Laptop GPU (it is `/usr/lib/wsl/lib/nvidia-smi`, from the
   Windows driver). If it fails, update the Windows driver, then `wsl --update` and `wsl --shutdown`.

## 2. Set up (in Ubuntu)

Work in the **Linux file system** (`~/…`), not under `/mnt/c`: builds and file reads there are several times slower.

```bash
mkdir -p ~/claude && cd ~/claude
git clone --branch claude/loop-gpu-pilot https://github.com/alexeybaran/lifelib
cd lifelib/devnotes/platform-study/gpu-pilot
bash backends/setup_wsl.sh
```

What the script does (details in its header):
- apt packages (it asks for the sudo password once);
- `backends/.venv` with numpy, for the runner and the checkers;
- a sparse clone of the toolkit repository (`modelx-benchmark-toolkit`, branch `pilot/base`) beside `lifelib`. It
  is private, so git asks for the owner's GitHub credentials. Codon's tool chain comes from it;
- each platform's `backends/<platform>/setup.sh`. Julia, Rust, .NET, Mojo and JAX download their tool chains;
  .NET, Codon and cpp take NVIDIA's libdevice, NVRTC and nvJitLink from NVIDIA's wheels. **No CUDA Toolkit is
  needed.**
- writes `backends/results-laptop/setup.txt`.

A platform whose set-up fails is reported, and the rest goes on.

## 3. Run

```bash
P=backends/.venv/bin/python
$P backends/runner/run_platforms.py --stage quick      # about 30 minutes: timing books and twins1050
$P backends/runner/run_platforms.py --stage full       # about 4 hours: 100,000, 1,000,000 and 35,000 too
```

**What a stage runs.** Per platform and model (myga, ulsg, va, dv01; dv01 is DV01 at 1 bp, scored; dv01_25bp is
optional), in order:
1. `data-prep` once, timed. Every platform prepares its data natively from lifelib's own model folders
   (`lifelib/libraries/uslib/products`). DV01's `esg_P` and `shock_key_months` stay shipped files.
2. `loop-build` and `loop-run` in f64 (the reference) and f32. Every published double set is empty (the converter's
   stable forms, `PRECISION.md`), so there is no mixed variant. Workers per book are in the table below.
3. `gpu-build` and `gpu-run`, per precision. (`gpu-check-cpu`, the checks without a GPU, ran in the cloud dry run;
   add `--parts loop,gpu,check-cpu,precision` to repeat them.)
4. The precision test: f32 against the platform's own f64 and against the reference interpreter's f64, for the
   loop and GPU forms. Single-level models are tested on the shipped book; dv01 on shipped and twins1050.

| stage | MYGA, ULSG, VA books | dv01 books | precisions | workers | timed runs |
|---|---|---|---|---|---|
| quick | shipped, timing | shipped, twins1050 | f64, f32 | shipped 1; others 8 | 1 after a warm-up |
| full | shipped, timing, 100,000, 1,000,000 | shipped, twins1050, 35,000 | f64, f32 | shipped 1; timing and twins1050 1 and 8; others 8 | 3 after a warm-up |

**Estimated durations** (from the cloud dry run, `results/backends/dry-run-quick/estimate.md`, f64 and f32; dv01 at
1 bp costs the same as the 25 bp variant measured there; laptop core assumed as fast as a cloud core, 8 workers 6.5
times one; the GPU part assumed to take as long as the loop part):

| platform | quick (min) | full (min) |
|---|---|---|
| codon | 3.2 | 15.2 |
| cpp | 1.4 | 15.8 |
| dotnet | 1.1 | 21.3 |
| jax | 8.3 | 111.9 (its 1,000,000 books run into the 900 s cap) |
| julia | 8.2 | 32.2 |
| mojo | 3.3 | 16.8 |
| rust | 1.1 | 14.6 |
| **all** | **27** | **228** |

`--timeout-jax 300` shortens JAX's full stage to about an hour, at the cost of more of its runs ending as `timeout`.

The 35,000-policy DV01 book is sized so that the fastest CPU loop takes 10 to 20 s on 8 laptop threads. The fastest
loop runs about 3.0 s per 1,050 policies on one cloud core. All platforms run the same N.

**Interruption and resume.** Every command's result is written to `results-laptop/<platform>/journal.jsonl` as it
finishes. Run the same command again to resume: finished commands are skipped and failed ones retried. `--fresh`
starts over.

**Time limits.** Each command has a limit, `--timeout` (default 1800 s). JAX's runs have `--timeout-jax` (default
900 s), since its CPU loop is about 5 times slower. A run that reaches the limit is recorded as `timeout`, which is a
result, and the run goes on.

**The DV01 GPU check.** The checked dv01 is the index-order sum of the per-policy liability_pv values copied back;
the checker judges it. The device-order totals, where a platform writes them (`dv01_device.bin`,
`dv01_device_order.bin` or `dv01_gpu.bin`), are judged against the precision threshold: total DV01 at time 0
within 5e-3. In the cloud dry run the same files, from the kernels run on the CPU, agreed with index order within
1.5e-12 on rust, mojo, julia and jax.

Useful options:
- `--platforms rust,cpp` runs only those platforms; `python` adds the optional extra;
- `--models myga`; `--models myga,ulsg,va,dv01,dv01_25bp` adds the optional 25 bp model;
- `--precs f64,f32`;
- `--cpu-only`;
- `--parts loop,precision`;
- `--workers 1,8`.

Plug in, use "Best performance", and leave the laptop alone during the run.

**Results:**
- `backends/results-laptop/summary.md`: pass/fail per platform; the headline, per model at the largest book: f32
  on the GPU, with its speed-up over the 8-worker loop in f64, and its precision test; then every time;
- `backends/results-laptop/<platform>/results.md`, `results.json` and `journal.jsonl`;
- `log.txt` (everything printed) and `setup.txt`.

Commit `results-laptop/` (its `tmp/`, `data/` and `reference-f64/` folders are git-ignored). Write nothing that
identifies the person or the machine beyond CPU, GPU, driver and versions.

## 4. Likely problems

| problem | fix |
|---|---|
| `nvidia-smi` not found or "no devices" in Ubuntu | Windows driver too old or WSL not updated: update the driver, then `wsl --update` and `wsl --shutdown`. Never install `nvidia-driver-*` in Ubuntu. |
| `libcuda.so` not found by a platform | `export LD_LIBRARY_PATH=/usr/lib/wsl/lib:$LD_LIBRARY_PATH` and rerun the same command (it resumes). |
| The toolkit clone asks for credentials or fails | It is private: the owner signs in to GitHub (a token or `gh auth login`). Without it only Codon is missing. |
| JAX: CUDA 13 wheels refused by the driver | `cd backends/jax && PILOT_JAX_CUDA=cuda12 ./setup.sh`, then rerun. |
| Display freezes, or `launch timed out` | The GPU also drives the display. Rerun that platform with `--stage quick` and report it. |
| Slow builds or file reads | The clone is under `/mnt/c`: clone again under `~`. |
| Out of memory in WSL | Raise `memory=` in `.wslconfig` (step 1.4), then `wsl --shutdown`. |
| A platform fails to build or run | The runner records the error text and goes on. Report it. Fix platform code on the laptop only if it is a path or version matter. |

## 5. What cannot be checked before the laptop run

- WSL2 GPU passthrough on this laptop: `nvidia-smi` and the CUDA driver API under WSL.
- Every platform's `gpu-build` and `gpu-run` on a real GPU: compilation for sm_86, launch, results, speed, device
  memory, the display watchdog.
- The platforms' `setup.sh` on WSL2 Ubuntu 24.04. They ran in the cloud on Ubuntu 24.04 without a GPU; JAX then
  installs its CPU wheels, not CUDA's.
- The 8-worker loop times: the cloud machine has 4 cores.
