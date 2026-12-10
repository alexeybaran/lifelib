# Laptop benchmark under WSL2: recursive, loop and GPU forms

One run on **one Linux environment**: Ubuntu 24.04 under WSL2 on the Windows 11 laptop (8 cores, RTX 3070 Laptop
GPU 8 GiB, 24 GB for WSL). It covers:
- **the recursive form** of every platform that has one: julia, rust, dotnet, codon, mojo and the modelx incumbent
  (the baseline). The code is the toolkit's harmonised code at ref 8b846804 (`eval/harmonised`), driven with the
  toolkit's own benchmark kit (branch `pilot/benchmark`, `benchmark/kit`), as it is. cpp and JAX have no recursive
  form: "not applicable";
- **the loop form on the CPU** (f64 and f32) and **the GPU form** (f32 and f64) of julia, rust, dotnet, codon, mojo,
  cpp and jax (`backends/<platform>/run.sh`, the commands of BACKEND-TASK.md);
- every checker and the precision tests, unchanged.

Models: MYGA, ULSG, VA and DV01 at 1 bp (`dv01`). The 25 bp DV01 variant is not run.

## 1. Enable WSL2 with GPU support (the owner, once)

1. **NVIDIA driver on Windows:** keep the current Windows driver (a CUDA 13 driver, R580 or later). WSL2 GPU support
   comes from it. **Install no NVIDIA driver inside Linux.**
2. **PowerShell as administrator:** `wsl --install -d Ubuntu-24.04`. Reboot when asked.
3. **PowerShell (normal):** `wsl --update`, `wsl --set-default-version 2`, `wsl -l -v` (Ubuntu-24.04 must show
   VERSION 2).
4. **`.wslconfig`** in the Windows user folder: all cores and 24 GB:
   ```ini
   [wsl2]
   memory=24GB
   processors=16
   ```
   Then `wsl --shutdown` and reopen Ubuntu.
5. **In Ubuntu:** `nvidia-smi` must list the RTX 3070 Laptop GPU (`/usr/lib/wsl/lib/nvidia-smi`, from the Windows
   driver).

Ubuntu may run as root (home `/root`, no sudo prompt). Nothing below assumes a user name or `/home/<user>`.

## 2. Set up (in Ubuntu)

Work in the **Linux file system** (`~/…`), not under `/mnt/c`.

```bash
mkdir -p ~/claude && cd ~/claude
git clone --branch claude/loop-gpu-pilot https://github.com/alexeybaran/lifelib
cd lifelib/devnotes/platform-study/gpu-pilot
bash backends/setup_wsl.sh
```

What the script does (details in its header). It is idempotent: a rerun skips what is in place.
- apt packages (without sudo when run as root);
- `backends/.venv` with numpy, for the runner, the checkers and the precision test;
- the toolkit repository (`modelx-benchmark-toolkit`, private: git asks for the owner's GitHub credentials), as
  sparse clones **beside `lifelib`** (in `~/claude/`):
  - `toolkit-base`: branch `pilot/base`, Codon's tool chain for the loop back end;
  - `toolkit-kit`: branch `pilot/benchmark`, the benchmark kit;
  - `toolkit-recursive`: the kit's run folder. Its `src/` is the harmonised code at ref 8b846804 (sparse: `pilot`,
    `pilot-package`, `eval`), with the ULSG and VA inputs placed as the kit's own source phase places them;
- the incumbent's three clones (modelx, modelx-cython, lifelib) placed at their pinned commits: its own set-up
  fetches only 50 commits of a lifelib branch that has since moved 59 commits past the pin, so it fails without
  this (found in the cloud gate; the toolkit's code is not changed);
- Python 3.13 for the incumbent's tool chain, if missing (Ubuntu 24.04 has 3.12): `uv`, in user space, installs it;
- the recursive tool chains as the kit does it: kit phases `machine setup` (`./run.sh setup` of each platform in
  `toolkit-recursive/src/pilot/<platform>`). In the kit's cloud proving run the six took about 26 minutes, the
  incumbent 13.5 of them;
- each loop/GPU back end's own `backends/<platform>/setup.sh`. No CUDA Toolkit is needed;
- writes `backends/results-laptop/setup.txt`.

A part whose set-up fails is reported, and the rest goes on.

## 3. Run

```bash
P=backends/.venv/bin/python
$P backends/runner/run_platforms.py --predict          # predicted minutes; runs nothing
$P backends/runner/run_platforms.py --stage full
```

One stage, `full`, in three phases. If it is interrupted, run the same command again: it resumes.

### What runs

| phase | what | form, books |
|---|---|---|
| 1 | builds and shipped-book checks | the recursive builds of all six platforms **at once** (one kit process per platform: kit phases `setup build prep`; their wall time is information only); then per platform, **serially and timed**: data-prep, loop-build f64 and f32, gpu-build f64 and f32; the shipped book of the recursive form (1 worker, the kit's check), of the loop f64 (1 worker) and of the GPU f64 and f32. A failure shows within minutes; the rest goes on |
| 2 | timed CPU runs, nothing else running | recursive: the kit's timing book (`timing11200`, `timing9000`, `timing6647`; DV01 `twins1050`) on 1 and 8 workers, the asset step (1 worker); loop f64: timing book on 1 worker, 100,000 on 8 (DV01: twins1050 on 1 and 8); loop f32: 100,000 on 8 (DV01: twins1050 on 8) |
| 3 | GPU runs | f32 and f64 at 100,000 and 1,000,000; DV01: twins1050, then 35,000 (f32) and 10,500 (f64); the precision test of the GPU form |

- **Sizing.** Before each timed command the runner predicts one pass from the per-policy rate of the same platform,
  model, form, precision and workers: measured in this run (CPU from books of at least 1,000 policies, GPU at least
  50,000), else the seed `backends/runner/rates.json`. A run whose pass is predicted above 30 s is **skipped** and
  recorded as `skipped: predicted N s`. Warm-up plus 3 timed passes where the predicted pass is under 3 s, else
  warm-up plus 1 (`PILOT_REPS`). The time limit per command (300 s, JAX the same) is only a safety net.
- **JAX on the CPU** steps its 8-worker cells down 100,000 -> 25,000 -> timing book until the predicted pass is under
  3 s. From the seeds: myga f64 -> 25000; myga f32 -> 25000; ulsg f64 -> 25000; ulsg f32 -> 25000; va f64 -> timing; va f32 -> timing.
- **Recursive form.** The kit's code takes named books only (`shipped`, the timing book, `twins1050`), so there is
  no quarter book on 1 worker and no 210-policy DV01 subset; each recursive process runs **one first pass and three
  warm passes**, which is fixed in the toolkit's code and cannot be changed without back-end changes. The reported
  pass is the best warm pass. One worker is pinned to core 3, as the kit does; 8 workers are not pinned. Only each
  platform's main entry is timed.
- **No profile-guided optimisation in the incumbent's build** (owner): its build step is failed if a build log, its
  build code or CFLAGS name `-fprofile-generate` or `-fprofile-use`, or if `.gcda` profiles or gcov-instrumented
  modules exist; the result reads "incumbent PGO: none (verified …)". The incumbent's per-model build prints no
  compile commands, so the check also reads the build code and the built modules. **.NET's recursive entry** is the
  kit's main entry as benchmarked: `PILOT_VARIANT` default `tuned-pgo`, the JIT's dynamic PGO on, no build-time
  PGO; the runner records it.
- **Checks.** f64: each book's checker (shipped; timing and N-policy totals for single-level models; DV01 shipped and
  twins1050). DV01 at 35,000 and 10,500 has no reference: "n/a". The device-order DV01 totals a GPU writes are judged
  against the precision threshold. **Precision test** (GPU form): f32 against the platform's own f64 GPU outputs and
  against the reference interpreter's f64; single-level models on the shipped book, DV01 on shipped and twins1050.
- **Not on the laptop:** gpu-check-cpu, the recursive rebuild after the one-formula change, a separate quick stage,
  dv01_25bp.

### Predicted minutes

`$P backends/runner/run_platforms.py --predict`, from `backends/runner/rates.json`. Seeds: recursive from the
toolkit's 8-machine medians (8b846804); loop from the cloud dry run; GPU from the laptop's first GPU run of the
reference routes (no back end has run on a GPU yet). Laptop core taken as a cloud core; 8 workers as 1 / 5.8 (the
laptop's own speed-up in its Windows run). Columns marked * are **assumptions**: the six recursive builds at once
take max(longest, sum / 3); `gpu-build` as long as `loop-build`; each `gpu-run` 2 s plus the reference route's
compile time plus its passes at the reference routes' rates (the same for every platform, hence the equal GPU
column); each precision test 3 s. The seeds predate the converter's stable forms, which slowed some CPU loops (.NET
1.7 times on MYGA); measured rates replace them as the run goes.

| platform | 1 recursive builds (all at once)* | 1 data-prep, loop builds | 1 GPU builds* | 1 shipped checks (GPU*) | 2 CPU runs | 3 GPU runs*, precision | total |
|---|---|---|---|---|---|---|---|
| julia | 0.6 | 2.1 | 1.7 | 1.6 | 5.0 | 4.5 | 15.5 |
| rust | 0.4 | 0.5 | 0.5 | 0.8 | 2.0 | 4.5 | 8.6 |
| dotnet | 0.3 | 0.4 | 0.4 | 0.8 | 2.8 | 4.5 | 9.3 |
| codon | 0.8 | 1.9 | 1.2 | 0.8 | 2.2 | 4.5 | 11.4 |
| mojo | 0.7 | 1.6 | 1.6 | 0.8 | 3.8 | 4.5 | 13.0 |
| cpp | n/a | 0.7 | 0.6 | 0.8 | 0.8 | 4.5 | 7.4 |
| jax | n/a | 1.4 | 1.4 | 1.6 | 4.2 | 4.5 | 13.1 |
| incumbent | 3.0 | n/a | n/a | 0.2 | 1.6 | n/a | 4.9 |
| **all** | **5.8** | **8.6** | **7.3** | **7.4** | **22.5** | **31.5** | **83.2** |

Predicted total 83 minutes, within the 90-minute target. Nothing is skipped by prediction.

**Budget rule.** Before it starts, the runner predicts what is left to run in the folder. If that is over 90
minutes it cuts, in this order, until it fits: the f32 CPU runs; the 8-worker recursive DV01. It prints and records
(`plan-full.json`) what it cut. `--no-cuts` runs everything. It prints the predicted total before it starts, and
after each platform and phase the elapsed minutes against the predicted ones.

**Interruption and resume.** Every command's result is written as it finishes (`results-laptop/<platform>/
journal.jsonl`, `recursive.jsonl`; the kit's own `toolkit-recursive/steps.tsv`). Run the same command again to
resume: finished commands are skipped and failed ones retried. `--fresh` starts over.

Plug in, use "Best performance", and leave the laptop alone during the run (phase 2 above all).

### Results

- `backends/results-laptop/summary-full.md`: the predicted table, pass/fail per platform, and **one combined table
  per model**: recursive 1 and 8 workers, loop f64 1 and 8 workers, loop f32 8 workers, GPU f32, GPU f64, each with
  seconds, policies and policies/s, with the incumbent's recursive row as the baseline and the speed-up over it
  (same number of workers; GPU against 8), and the GPU f32 speed-up over the loop f64 on 8 workers (per-policy
  rates: the GPU at its largest book, the loop at 100,000, DV01 twins1050); then the GPU's fixed cost and
  per-policy cost (a line through 100,000 and 1,000,000) with the implied time for 10,000 policies; profile
  guidance of the recursive builds; the recursive builds (information); the recursive runs (first and warm pass,
  peak memory, check); what was skipped;
- `backends/results-laptop/<platform>/results.md`, `results.json`, journals;
- `machine.json`: OS, kernel, CPU, memory, GPU, driver and CUDA version (no host name or user name); each tool
  chain's version is in its build results (`toolchain`);
- `log.txt` (everything printed) and `setup.txt`.

Commit `results-laptop/` (its `tmp/`, `data/`, `reference-f64/` and `.models-root/` are git-ignored). The kit's run
folder `toolkit-recursive/` stays outside the repository. Write nothing that identifies the person or the machine
beyond CPU, GPU, driver and versions.

## 4. Likely problems

| problem | fix |
|---|---|
| `nvidia-smi` not found or "no devices" in Ubuntu | Update the Windows driver, then `wsl --update` and `wsl --shutdown`. Never install `nvidia-driver-*` in Ubuntu. |
| `libcuda.so` not found by a platform | `export LD_LIBRARY_PATH=/usr/lib/wsl/lib:$LD_LIBRARY_PATH` and rerun the same command (it resumes). |
| A toolkit clone asks for credentials or fails | It is private: the owner signs in to GitHub (a token or `gh auth login`). Without it the recursive stage and Codon's loop are missing. |
| The incumbent's set-up fails on python3.13 | Rerun `bash backends/setup_wsl.sh --platforms none --recursive incumbent --no-apt`; check `python3.13 --version` (in `~/.local/bin`). |
| JAX: CUDA 13 wheels refused by the driver | `cd backends/jax && PILOT_JAX_CUDA=cuda12 ./setup.sh`, then rerun. |
| Display freezes, or `launch timed out` | The GPU also drives the display. Report it. |
| Out of memory in WSL | Raise `memory=` in `.wslconfig`, then `wsl --shutdown`. |
| A platform fails to build or run | The runner records the error text and goes on. Report it. |

## 5. What was checked before the laptop

The cloud gate (`--stage quick --cpu-only`, 4 cores, no GPU), on the assembled back ends (`ASSEMBLED.md`: .NET at
2866f537), results in `results/backends/gate-quick-cpu/`:
- **recursive, all six platforms** through the kit: set-up (`setup_wsl.sh`), the concurrent builds, the shipped
  checks, the timing book on 8 workers, DV01 twins1050 on 8, the asset step: every check passes; incumbent PGO none;
- **loop, seven back ends**: data-prep, loop-build f64 and f32, shipped and timing books, gpu-check-cpu (the GPU
  kernels run on the CPU), the f32 precision test of the loop form. Every checker and every precision test passes
  (16 of 16 and 10 of 10 per back end). gpu-check-cpu, the back ends' own checks of their GPU code on the CPU, has
  two findings for the back ends' owners (the runner only reports them):
  - **.NET** (2866f537): 6 of 8 not OK (MYGA, ULSG, VA in f64 and f32; DV01 ok). In each, the back end's own
    comparison "CPU accelerator (the ILGPU kernels) = CPU emulation of the kernels" is not bit-equal, for example
    MYGA f64 shipped book 55,293 of 110,880 values bit-equal, largest absolute difference 2.4e-8; f32 up to 8.25
    (shipped) and 1.2e3 (256-policy totals). Its other checks pass. Repeated twice with the same result. Each of
    these commands takes 160 to 290 s here; under load the first attempt hit the 300 s limit;
  - **Codon** (53fa9f39): ULSG f32 kernel on the CPU fails the precision test's (iii), 4.8e-3 against the 1e-3
    limit (sg_pp, policy 2, month 731); Codon's loop f32 passes the same test (ratio 0.129);
- the three-phase full stage's logic on one platform and two models (rust; MYGA and DV01; loop part only), as a code
  check, not a benchmark.

Not checkable in the cloud: WSL2 GPU passthrough, every `gpu-build` and `gpu-run` on a real GPU, the 8-worker times
(the cloud machine has 4 cores), and the GPU predictions above.
