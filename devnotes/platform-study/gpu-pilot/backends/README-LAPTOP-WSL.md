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
$P backends/runner/run_platforms.py --predict --stage full    # predicted minutes; runs nothing
$P backends/runner/run_platforms.py --stage quick
$P backends/runner/run_platforms.py --stage full
```

Run quick first: full reuses its builds and runs from the same folder (`backends/results-laptop`).

### What runs

**Sizing.** No book is run blind. Before each timed command the runner predicts one pass from the per-policy rate of
the same platform, model, form, precision and workers, measured in this run on the largest smaller book (CPU at
least 1,000 policies, GPU at least 50,000), or else from the seed `backends/runner/rates.json`. A run whose pass is
predicted above 30 s is **skipped** and recorded as `skipped: predicted N s`. `PILOT_REPS=3` where the predicted pass
is under 3 s, else 1; the warm-up stays. The time limit per command (300 s, JAX the same) is only a safety net.

| form | quick | full |
|---|---|---|
| recursive | shipped (check, 1 worker); the timing book on 8 workers; the asset step | shipped; the timing book on 1 and 8 workers; the asset step; rebuild after the kit's one-formula change |
| loop f64 | shipped (1 worker); timing on 8 | shipped; timing on 1 and 8; 100,000 and 1,000,000 on 8 |
| loop f32 | shipped (1 worker); timing on 8 | shipped; timing on 8 |
| GPU f32, f64 | shipped; timing; 100,000 | shipped; timing; 100,000; 1,000,000 |
| DV01 recursive | shipped; twins1050 on 8 | shipped; twins1050 on 1 and 8 |
| DV01 loop f64 | shipped; twins1050 on 8 | shipped; twins1050 on 1 and 8; N_big on 8 |
| DV01 loop f32 | shipped; twins1050 on 8 | shipped; twins1050 on 8 |
| DV01 GPU f32, f64 | shipped; twins1050 | shipped; twins1050; N_big |

- The recursive timing books are the kit's: `timing11200` (MYGA), `timing9000` (ULSG), `timing6647` (VA),
  `twins1050` (DV01). One round. Per platform and model: the kit's check, the clean build time (kit phases
  `build prep`), first and warm pass, peak memory; in full also the rebuild after the one-formula change and its
  verified run (kit phase `rebuild`). One worker is pinned to core 3, as the kit does; 8 workers are not pinned.
  **Each recursive process runs one first pass and three warm passes**: that is fixed in the toolkit's code and
  cannot be changed without back-end changes, so "three warm repetitions where a pass is under 3 s, else one"
  applies to the loop and GPU forms only; for the recursive form the 30 s rule applies to one pass. Only each
  platform's main entry is timed (not .NET's `extra-dynpgo-off`).
- **N_big** is one DV01 book size for every platform, chosen when the first DV01 command is reached: the largest of
  1,050, 5,250, 10,500 and 35,000 for which the slowest non-JAX loop f64 is predicted at most 30 s on 8 workers. It
  is kept in `results-laptop/n_big.json`. From the seeds it is 35,000. JAX runs it only if its own prediction is
  at most 30 s (from the seeds it is not: 92 s).
- `gpu-check-cpu` (the GPU code run on the CPU) runs only with `--cpu-only`: on the laptop the GPU form is checked on
  the GPU itself. `--parts recursive,loop,gpu,check-cpu,precision` adds it (one pass, `PILOT_REPS=1`).
- The precision test: f32 against the platform's own f64 and against the reference interpreter's f64, loop and GPU
  forms; single-level models on the shipped book and the timing book's totals, DV01 on shipped and twins1050. That
  is why the f32 loop runs the timing book in quick too, and the GPU runs the timing book beside 100,000 and
  1,000,000.

### Predicted minutes

From `backends/runner/rates.json` (`$P backends/runner/run_platforms.py --predict --stage quick|full`). Seeds:
recursive from the toolkit's 8-machine medians (8b846804); loop from the cloud dry run; GPU from the laptop's first GPU
run of the reference routes. Laptop core taken as a cloud core; 8 workers as 1 / 5.8 (the laptop's own speed-up in
its Windows run). **Assumed** where nothing was measured: `gpu-build` as long as `loop-build`; each `gpu-run`
command 2 s plus the reference route's compile time plus its passes; each precision test 3 s. The seeds predate the
converter's stable forms, which slowed some CPU loops (.NET 1.7 times on MYGA); measured rates replace them as the
run goes.

**Quick:**

| platform | recursive | loop | gpu | precision | total |
|---|---|---|---|---|---|
| julia | 1.6 | 5.1 | 4.3 | 0.2 | 11.3 |
| rust | 1.0 | 0.6 | 3.2 | 0.2 | 4.9 |
| dotnet | 0.9 | 0.6 | 3.1 | 0.2 | 4.8 |
| codon | 1.8 | 2.0 | 3.9 | 0.2 | 7.9 |
| mojo | 2.0 | 1.7 | 4.3 | 0.2 | 8.1 |
| cpp | n/a | 0.8 | 3.2 | 0.2 | 4.3 |
| jax | n/a | 5.0 | 4.0 | 0.2 | 9.3 |
| incumbent | 6.4 | n/a | n/a | n/a | 6.4 |
| **all** | **13.6** | **15.9** | **26.0** | **1.4** | **57.0** |

The quick stage is **over its 20-minute target**: about 27 of its 57 predicted minutes are one-off builds that the
full stage then reuses (recursive clean builds 11.2, of which the incumbent 5.8; loop builds 7.3; GPU builds 7.3,
assumed; data-prep 1.3). Its runs are predicted at about 30 minutes, 19 of them GPU commands whose start-up and
compile time is assumed (2 s plus the reference route's compile time per command, 154 commands).

**Full, after quick into the same folder** (what the second command runs):

| platform | recursive | loop | gpu | precision | total |
|---|---|---|---|---|---|
| julia | 2.1 | 4.8 | 3.6 | 0.2 | 10.7 |
| rust | 1.7 | 2.3 | 3.6 | 0.2 | 7.8 |
| dotnet | 1.9 | 1.8 | 3.6 | 0.2 | 7.5 |
| codon | 2.2 | 2.0 | 3.6 | 0.2 | 8.0 |
| mojo | 4.0 | 2.3 | 3.6 | 0.2 | 10.1 |
| cpp | n/a | 2.5 | 3.6 | 0.2 | 6.3 |
| jax | n/a | 3.6 | 3.6 | 0.2 | 7.4 |
| incumbent | 7.3 | n/a | n/a | n/a | 7.3 |
| **all** | **19.2** | **19.3** | **25.3** | **1.4** | **65.2** |

Skipped by prediction (pass above 30 s): .NET loop VA 1,000,000 (43 s); JAX loop 1,000,000 MYGA (39 s), ULSG
(56 s), VA (237 s); JAX loop DV01 N_big (92 s). Nothing is cut: 65 minutes is within 90.

**Full on a fresh folder** (without quick first) is predicted at 121 minutes; to fit 90 the runner cuts, in order,
the 1,000,000 CPU books, the timed f32 CPU runs and the 8-worker recursive DV01, and is still predicted at 110
minutes. Run quick first: quick then full is predicted at 57 + 65 = 122 minutes with nothing cut.

**Budget rule.** Before starting, the runner predicts what is left to run in the folder. If the full stage is
predicted over 90 minutes it cuts, in this order, until it fits: the 1,000,000 CPU books; the timed f32 CPU runs
(which also removes the loop form's f32 precision test, since it reads their totals; the GPU form's stays); the
8-worker recursive DV01. It prints and records
(`plan-full.json`) what it cut. `--no-cuts` runs everything. It prints the predicted total before it starts, and
after each model and each platform the elapsed minutes against the predicted ones.

**Interruption and resume.** Every command's result is written as it finishes (`results-laptop/<platform>/
journal.jsonl`, `recursive.jsonl`; the kit's own `toolkit-recursive/steps.tsv`). Run the same command again to
resume: finished commands are skipped and failed ones retried. `--fresh` starts over.

Plug in, use "Best performance", and leave the laptop alone during the run.

### Results

- `backends/results-laptop/summary-quick.md`, `summary-full.md`: the predicted table, pass/fail per platform, and
  **one combined table per model**: recursive 1 and 8 workers, loop f64 1 and 8 workers, GPU f32, GPU f64, each
  with seconds, policies and policies/s, with the incumbent's recursive row as the baseline and the speed-up over it
  (same number of workers; GPU against 8); then the recursive builds (clean, rebuild after the one-formula change,
  verified), the recursive runs (first and warm pass, peak memory, check) and what was skipped;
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

- The cloud quick gate (`--stage quick --cpu-only`, no GPU) on the assembled back ends: see
  `results/backends/gate-quick-cpu/`.
- Not checkable in the cloud: WSL2 GPU passthrough, every `gpu-build` and `gpu-run` on a real GPU, the 8-worker
  times (the cloud machine has 4 cores), and the GPU predictions above.
