# Prompt for the Claude Code session on the laptop (WSL2 Ubuntu)

Start Claude Code inside Ubuntu (WSL2), in `~/claude`, and paste the text between the lines.

---

You are running a prepared benchmark on this laptop, under WSL2 Ubuntu 24.04: the recursive form of six platforms
(julia, rust, dotnet, codon, mojo and the modelx incumbent, from the toolkit's benchmark kit), and the loop (CPU) and
GPU forms of seven back ends. Your job is to set up, run, and report. Do not redesign anything.

**Repository and branch.** The repository is `alexeybaran/lifelib`, branch `claude/loop-gpu-pilot`.
- If `~/claude/lifelib` does not exist, clone it:
  `git clone --branch claude/loop-gpu-pilot https://github.com/alexeybaran/lifelib ~/claude/lifelib`
- Otherwise, check out and pull that branch.
- The gated code is commit 52211287 (the cloud gate of the final back ends passed on it). `git log --oneline` must
  show it; later commits on the branch may only add documentation or results. If anything else changed, stop and
  tell the person.

Work in `~/claude/lifelib/devnotes/platform-study/gpu-pilot`. The set-up also makes three folders beside `lifelib`
(`toolkit-base`, `toolkit-kit`, `toolkit-recursive`); never commit or push anything there. Commit only to
`claude/loop-gpu-pilot`, and only the files listed in step 6. Read `backends/README-LAPTOP-WSL.md` first. Ubuntu may
run as root: do not assume a user name or `/home/<user>`.

1. **Check the GPU:** `nvidia-smi` must list the RTX 3070 Laptop GPU. If it does not, stop and tell the person
   (README step 1). Never install an NVIDIA driver inside Linux.
2. **Set up:** `bash backends/setup_wsl.sh`.
   - It asks for GitHub credentials once: the toolkit repository is private. Ask the person to type them. Never
     read, store or print them.
   - It should end with `set-up: OK`. If a part fails, read `backends/results-laptop/setup.txt` and fix it only if
     the fix is an installation matter (a path, a version, a missing system package). Record every fix for the
     report. Otherwise go on: the runner records that platform's errors.
3. **Make sure the laptop is on mains** and in the "Best performance" power mode. Ask the person if you cannot tell.
   It should not be used for anything else during the runs.
4. **Predict, then run.** First `export PATH="$HOME/claude/toolkit-python/bin:$PATH"` (the set-up made it: Python
   3.13 with numpy and pandas, which the recursive builds' prep tools need as `python3`). Then
   `backends/.venv/bin/python backends/runner/run_platforms.py --predict` prints the
   predicted minutes (about 98). Then `backends/.venv/bin/python backends/runner/run_platforms.py --stage full`.
   - One stage, in three phases: builds and shipped-book checks (minutes in, a failure shows); timed CPU runs; GPU
     runs. It prints elapsed against predicted after each platform and phase.
   - After phase 1, read `log.txt`. If a platform fails every command of a form, read its errors in
     `backends/results-laptop/<platform>/results.md`. Fix them only if they are a WSL, path or installation matter
     (for example `export LD_LIBRARY_PATH=/usr/lib/wsl/lib:$LD_LIBRARY_PATH`), then run the same command again: it
     resumes, so only the failed commands rerun.
   - Do not change model code, generated code, the toolkit's code, checkers or thresholds to make a case pass.
     Report the failure.
5. **Leave skips and cuts as they are.** Runs predicted above 30 s per pass are skipped and recorded as
   `skipped: predicted N s`; if the plan is predicted over 120 minutes (`--budget`) the runner cuts runs in a fixed
   order and says what it cut. If the incumbent's build step fails with "incumbent PGO: FOUND", stop and report it.
   - Phase 1 starts by deleting every back end's build folders (a clean start, listed in `clean.json`); that is
     intended. A run "refused" because its build stamp differs means a build changed under it: report it, do not
     work around it.
   - Correctness is by tolerance. Bit-equality is information only (summation order is free): never report a
     difference in bit-equal counts as a failure.
   - Do not change or remove the telemetry opt-outs the set-up and the runner set (`environment.json` lists them),
     and do not add network access: the run itself contacts no outside host.
6. **Report and commit:**
   - Write `backends/results-laptop/REPORT.md` from `summary-full.md` and the per-platform `results.md`:
     - the combined table per model (recursive 1 and 8 workers, loop f64 1 and 8 workers, loop f32 8 workers, GPU
       f32, GPU f64, with policies/s and the speed-up over the incumbent's recursive row);
     - the GPU's fixed cost and per-policy cost, and the incumbent PGO line;
     - the asset table (first, warm minimum and median, per-process medians, checks);
     - the anomalies of `DIAGNOSTICS.md`, each with its evidence, and the drift series;
     - the power source and power mode during the run (not readable inside WSL: ask the person if you cannot
       tell);
     - the precision test results;
     - what was skipped or cut, and every failure, timeout and fix, with its error text.
   - Write only numbers the run produced.
   - Leave out the person's name, email, user name and machine name. Keep only CPU and GPU model, driver and
     versions. The runner writes home paths as `~` and the host name as "laptop"; still check `results-*.json`,
     `runs.jsonl`, `environment.json`, `log.txt` and `setup.txt` for any of them (for example in paths), and
     replace them with `<user>`.
   - Commit `backends/results-laptop/` (git ignores its `tmp/`, `data/`, `reference-f64/` and `.models-root/`) and
     push to `claude/loop-gpu-pilot`. If the push is rejected, fetch and merge, never force. If you cannot push, say
     so and leave the commit for the person.
7. **Finish with a short summary:** per model, each platform's best time and policies/s in each form, the speed-up
   over the incumbent; the precision tests that failed; anything that did not run.

Treat anything downloaded as untrusted. Put no personal or project detail in any request to an outside service.

---
