# Laptop benchmark under WSL2: recursive, loop and GPU forms

One run on **one Linux environment**: Ubuntu 24.04 under WSL2 on the Windows 11 laptop (8 cores, RTX 3070 Laptop
GPU 8 GiB, 24 GB for WSL). It covers:
- **the recursive form** of every platform that has one: julia, rust, dotnet, codon, mojo and the modelx incumbent
  (the baseline). The code is the toolkit's harmonised code at ref cac62ffa (`eval/harmonised`), driven with the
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
- Python 3.13, if missing (Ubuntu 24.04 has 3.12): `uv`, in user space, installs it; and `toolkit-python` beside
  `lifelib`: Python 3.13 with numpy 2.5.3 and pandas 3.0.5, as the cloud machine's `python3` on which the recursive
  set-ups were proven. It goes first on PATH for the recursive set-ups and for the run: Mojo's set-up makes its venv
  with `python3 -m venv` and installs hash-pinned locks whose wheels are the Python 3.13 ones (on 3.12 pip refuses
  them), and the kit's prep tools and checkers import numpy and pandas from `python3`. The toolkit's locks and hash
  checks are not changed;
- git asks for the private repository's credentials once: an in-memory credential cache (2 hours) for the set-up,
  set through the environment only. Every fetch from the private repository happens at the start;
- the ULSG and VA input folders are checked one by one: a missing or empty one is fetched again on a rerun, and a
  fetch that brings nothing stops with an error;
- the recursive tool chains as the kit does it: kit phases `machine setup` (`./run.sh setup` of each platform in
  `toolkit-recursive/src/pilot/<platform>`). In the kit's cloud proving run the six took about 26 minutes, the
  incumbent 13.5 of them;
- each loop/GPU back end's own `backends/<platform>/setup.sh`. No CUDA Toolkit is needed;
- writes `backends/results-laptop/setup.txt`.

A part whose set-up fails is reported, and the rest goes on.

**No telemetry.** Nothing about the person or the machine goes to outside services. `setup_wsl.sh` and the runner
set each tool chain's opt-out for everything they start (recorded in `environment.json`):
- Mojo/MAX: `MODULAR_TELEMETRY_ENABLED=0` (named by the mojo binary itself) and `MODULAR_CRASH_REPORTING_ENABLED=0`
  (its `crash_reporting.enabled` setting, by Modular's rule that a setting `a.b` is the variable `MODULAR_A_B`).
  Checked in the cloud: without them a Mojo build and run contacted telemetry.modular.com (twice); with them, a
  build and a run on every platform contacted no host outside the allowed list;
- .NET: `DOTNET_CLI_TELEMETRY_OPTOUT=1`, `DOTNET_NOLOGO=1`;
- pip: `PIP_DISABLE_PIP_VERSION_CHECK=1` (no self-update check).

No switch exists for: Julia's Pkg (at set-up it sends its version, platform triplet, CI-variable flags and an
interactive flag as request headers to the package server, pkg.julialang.org; not using the server would change the
download route, an owner decision); pip and uv (their user agent, with OS and Python version, to PyPI with each
download); NuGet (its user agent). cargo/rustup, JAX, Codon and gcc send no telemetry.

**Hosts contacted, all by the set-up (package and tool-chain downloads only); the benchmark run itself contacts
none:**
- github.com and its download hosts: the lifelib and toolkit clones, the incumbent's modelx, modelx-cython and
  lifelib clones, uv's Python build, Julia artifacts;
- astral.sh (the uv installer, only if Python 3.13 is missing);
- pypi.org, files.pythonhosted.org: numpy, Mojo/MAX, JAX, NVIDIA's NVRTC, nvJitLink and libdevice wheels, the
  incumbent's packages;
- static.rust-lang.org, index.crates.io, static.crates.io: rustup, Rust, the crates;
- julialang-s3.julialang.org, pkg.julialang.org: Julia, its registry, packages and artifacts (CUDA.jl);
- dot.net, builds.dotnet.microsoft.com, api.nuget.org: the .NET SDK, ILGPU;
- the Ubuntu archive (apt).

## 3. Run

```bash
P=backends/.venv/bin/python
export PATH="$HOME/claude/toolkit-python/bin:$PATH"   # python3 = 3.13 with numpy, pandas (made by the set-up)
$P backends/runner/run_platforms.py --predict          # predicted minutes; runs nothing
$P backends/runner/run_platforms.py --stage full
```

One stage, `full`, in three phases. If it is interrupted, run the same command again: it resumes.

### What runs

| phase | what | form, books |
|---|---|---|
| 1 | builds and shipped-book checks | the recursive builds of all six platforms **at once** (one kit process per platform: kit phases `setup build prep`; their wall time is information only); then per platform, **serially and timed**: data-prep, loop-build f64 and f32, gpu-build f64 and f32; the shipped book of the recursive form (1 worker, the kit's check), of the loop f64 (1 worker) and of the GPU f64 and f32. A failure shows within minutes; the rest goes on |
| 2 | timed CPU runs, nothing else running | recursive: the kit's timing book (`timing11200`, `timing9000`, `timing6647`; DV01 `twins1050`) on 1 and 8 workers; **the asset step** (seven implementations, 3 processes each); loop f64: timing book on 1 worker, 100,000 on 8 (DV01: twins1050 on 1 and 8); loop f32: 100,000 on 8 (DV01: twins1050 on 8); loop f64 on **16 workers** at 100,000 (DV01 twins1050), information; the drift calibration at the start, after each platform and at the end |
| 3 | GPU runs | f32 and f64 at 100,000 and 1,000,000; DV01: twins1050, then 35,000 (f32) and 10,500 (f64); the precision test of the GPU form; the GPU drift calibration; then the **labelled extras** |

- **Clean start.** Phase 1 begins by removing every loop/GPU back end's build and cache outputs (`<platform>/build`,
  which holds JAX's XLA cache; .NET's generator `gen/Gen/bin` and `obj`; cpp's `asset/asset_step`; JAX's
  `__pycache__`), and this folder's journal, data and outputs of that platform, so nothing is reused from set-up
  attempts or an earlier pull. What was removed is printed and written to `clean.json` and `runs.jsonl`. A
  platform whose builds all finished in this folder (a resumed run) is kept. Every build is stamped with the hash of
  the schedule file and the back-end commit (`<platform>/stamps.json`); a run whose build's stamp differs from the
  current pair, or has none, is **refused** and listed in DIAGNOSTICS.md. A run that reports building something
  (a build field in its JSON line, or "Compiling"/"Building" in its stderr) is flagged "implicit build". The
  recursive builds are the kit's, at the pinned ref (a ref change sets the kit's step record aside).
- **Sizing.** Before each timed command the runner predicts one pass from the per-policy rate of the same platform,
  model, form, precision and workers: measured in this run (CPU from books of at least 1,000 policies, GPU at least
  50,000), else the seed `backends/runner/rates.json`. A run whose pass is predicted above 30 s is **skipped** and
  recorded as `skipped: predicted N s`. Warm-up plus 3 timed passes where the predicted pass is under 3 s, else
  warm-up plus 1 (`PILOT_REPS`). The time limit per command (300 s, JAX the same) is only a safety net.
- **JAX on the CPU** steps its 8-worker cells down 100,000 -> 25,000 -> timing book until the predicted pass is under
  3 s. From the seeds: myga f64 -> 25000; myga f32 -> 25000; myga f64 -> 100000; ulsg f64 -> 25000; ulsg f32 -> 25000; ulsg f64 -> 100000; va f64 -> timing; va f32 -> timing; va f64 -> 25000 (the last of each model is the 16-worker cell).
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
- **Asset step**, its own part and table: julia, rust, dotnet, codon, mojo and the incumbent through the kit's
  asset entry (ref cac62ffa: 25 warm repeats), cpp through `backends/cpp/asset` (its `build.sh`, whose flags are
  recorded); JAX: not implemented. Three separate processes per platform, each a first run and the warm runs, 1
  worker, **placement left to the operating system** (not pinned). Reported: first run (median of the 3), warm
  minimum and median over all warm runs, 10th-90th percentile, the per-process medians, checker counts (months,
  units, solve), build time and peak memory, run peak memory, start-up. Flagged if the process medians differ by
  more than 5%, or if a process's first five warm runs differ from its last five by more than 5%. No loop or GPU form
  ("not applicable").
- **Rebuild, no change**: MYGA's loop-build f64 and gpu-build f32 are run a second time at once, nothing changed,
  and timed: one sample per platform and form (in the cloud test a rebuild took as long as the first build).
- **16 workers**: loop f64 at 100,000 (DV01 twins1050), information only, so 8 workers can be read against the 16
  logical processors.
- **Labelled extras** (not in the main tables), each built with its switch, run, then rebuilt without it: .NET
  `PILOT_HOIST=1` and JAX `PILOT_JAX_MEMO_ALL=1` on MYGA and DV01, loop f64 on 1 worker and GPU f32; Rust
  `RB_GPU_MATHS=libm` on MYGA and DV01, GPU f32; and, per platform, MYGA 1,000,000 f32 on the GPU with the book's
  horizon order turned off: Julia `PILOT_SORT=0`, Rust `RB_GPU_SORT=0`, .NET, Codon and Mojo `PILOT_GPU_SORT=0`,
  C/C++ `PILOT_GPU_UNSORTED=1`, JAX `PILOT_JAX_SORT=0` (for JAX set for the GPU run only: it also acts on the CPU
  loop form). Not run: cpp's `PILOT_PGO=1` (off), Julia's `PILOT_CPU_SORT` (left at its default).
- **Worker placement**: at the start of phase 2, for each back end with a placement switch, MYGA 100,000 f64 on 8
  workers runs with its default placement and with the alternative (Julia and Mojo `PILOT_PIN=0`, Codon
  `PILOT_BIND_CORES=1`, C/C++ `OMP_PLACES=cores OMP_PROC_BIND=spread`, JAX `PILOT_JAX_CPU_PIN=none`); the faster is
  used for its 8- and 16-worker loop cells, and both times and the choice are reported. .NET and Rust have none. A
  task size is reported where the back end prints one; no back end has a task-size switch.
- **Drift**: a fixed calibration command (cpp, MYGA, timing book, 1 worker, f64) at the start of phase 2, after each
  platform and at its end; in phase 3 its GPU twin (cpp, MYGA, 100,000, f32). A series moving more than 5% is
  flagged.
- **PGO**: the no-PGO assertion applies to the incumbent only; the C/C++ and Rust loop builds record `pgo` and
  `pgo_train_s` as they report them.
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
| julia | 0.6 | 2.3 | 1.8 | 1.6 | 6.6 | 4.9 | 17.7 |
| rust | 0.4 | 0.5 | 0.5 | 0.8 | 2.2 | 4.9 | 9.4 |
| dotnet | 0.3 | 0.5 | 0.5 | 0.8 | 3.2 | 5.4 | 10.7 |
| codon | 0.8 | 2.0 | 1.3 | 0.8 | 2.6 | 4.8 | 12.4 |
| mojo | 0.7 | 1.8 | 1.7 | 0.8 | 4.2 | 4.9 | 14.2 |
| cpp | n/a | 0.8 | 0.6 | 0.8 | 1.6 | 4.7 | 8.5 |
| jax | n/a | 1.5 | 1.5 | 1.6 | 5.9 | 7.5 | 17.9 |
| incumbent | 3.0 | n/a | n/a | 0.2 | 1.8 | n/a | 5.0 |
| (calibration) | n/a | n/a | n/a | n/a | 0.7 | 1.3 | 2.0 |
| **all** | **5.8** | **9.4** | **8.0** | **7.4** | **28.9** | **38.5** | **97.9** |

Predicted total 97.9 minutes. The increase over the 83 minutes before the diagnostics: the asset processes, the 16-worker cells, the placement trials, the labelled extras, the calibration commands and the sampled no-change rebuilds. Nothing is skipped by prediction and nothing is cut (the cut order applies above `--budget`, 120 minutes).

**Budget rule.** Before it starts, the runner predicts what is left to run in the folder. If that is over
`--budget` (120) minutes it cuts, in this order, until it fits: the f32 CPU runs; the 8-worker recursive DV01. It prints and records
(`plan-full.json`) what it cut. `--no-cuts` runs everything. It prints the predicted total before it starts, and
after each platform and phase the elapsed minutes against the predicted ones.

**Interruption and resume.** Every command's result is written as it finishes (`results-laptop/<platform>/
journal.jsonl`, `recursive.jsonl`; the kit's own `toolkit-recursive/steps.tsv`). Run the same command again to
resume: finished commands are skipped and failed ones retried. `--fresh` starts over.

Plug in, use "Best performance", and leave the laptop alone during the run (phase 2 above all).

### Results

All in `backends/results-laptop/` (home paths are written as `~`, the host name as "laptop"):
- `summary-full.md`: the predicted table; pass/fail per platform; **one combined table per model** (recursive 1 and
  8 workers, loop f64 1 and 8 workers, loop f32 8 workers, GPU f32, GPU f64; seconds, policies, policies/s; the
  incumbent's recursive row as the baseline with the speed-up over it; the GPU f32 speed-up over the loop f64 on 8
  workers, per-policy rates at the largest CPU book); the GPU's fixed cost and per-policy cost (a line through
  100,000 and 1,000,000) with the implied time for 10,000 policies; profile guidance of the recursive builds; the
  **asset table**; the labelled extras; the drift series; loop rates on 1, 8 and 16 workers; **every precision
  test** with its value, limit and ratio; **every timed command** (best pass, number of passes and their spread,
  warm-up, start-up, user and system CPU, CPU efficiency, peak resident memory, peak GPU memory, mean GPU power,
  transfer and report time, chunk and launches as the back end reports them, the prediction, flags); **every build**
  (wall, code generation and compile time as reported, rebuild with no change, peak memory, CPU time, generated
  source lines, artefact size, PGO, log); data preparation (time, output size); the set-up (install time and disk
  per tool chain). A figure that cannot be measured reads "not measured: <reason>";
- `DIAGNOSTICS.md`: every anomaly with its evidence: failed and skipped commands; passes spread over 10%;
  disturbed or throttled commands (CPU frequency or GPU clock more than 15% under the run's median); drift over 5%;
  precision ratios over 0.8; a platform more than 2x from the other platforms' median in a cell; start-up over 10 s;
  8-worker speed-up under 4x; predictions off by more than 2x; anything outside tolerance (a checker, a recursive or
  asset check, a precision test, a back end's own check); the asset flags. Bit-equality is information only, never
  a pass or fail (owner: summation order is free, correctness is by tolerance);
- `agreement.md`: outputs (a) against the reference, with the worst relative difference and where (quantity, month,
  policy), and bit-identity; (b) loop against GPU per platform; (c) platform against platform in f64; (d) recursive
  against loop on the shipped book where the files align; the asset step platform against platform. Device-order
  against index-order DV01 totals are in the run records (`check.device_order`);
- `runs.jsonl` (one record per command, also skipped and failed ones), `samples.csv` (the machine state at 1 Hz),
  `drift.json`, `environment.json` (CPU, cores and logical processors, memory, `.wslconfig`, kernel, WSL and
  Windows versions where reachable, GPU, driver, CUDA, ASSEMBLED.md, the rates file used), `machine.json`,
  `setup.json`, `plan-full.json`, `log.txt`, `setup.txt`;
- per platform `results-laptop/<platform>/`: `results.md`, `results.json`, journals, `logs/` (every build log, the
  kit's build logs); the outputs are kept under `tmp/` (git-ignored) for later comparison.

Power source and power mode are not readable inside WSL: the laptop session states them in its report.

Commit `results-laptop/` (its `tmp/`, `data/`, `reference-f64/` and `.models-root/` are git-ignored). The kit's run
folder `toolkit-recursive/` stays outside the repository.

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
