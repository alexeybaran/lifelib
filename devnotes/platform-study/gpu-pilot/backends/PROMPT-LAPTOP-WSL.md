# Prompt for the Claude Code session on the laptop (WSL2 Ubuntu)

Start Claude Code inside Ubuntu (WSL2), in `~/claude`, and paste the text between the lines.

---

You are running a prepared benchmark of seven back ends on this laptop, under WSL2 Ubuntu 24.04. Your job is to set
up, run, and report. Do not redesign anything.

**Repository and branch.** The repository is `alexeybaran/lifelib`, branch `claude/loop-gpu-pilot`.
- If `~/claude/lifelib` does not exist, clone it:
  `git clone --branch claude/loop-gpu-pilot https://github.com/alexeybaran/lifelib ~/claude/lifelib`
- Otherwise, check out and pull that branch.

Work only in `~/claude/lifelib/devnotes/platform-study/gpu-pilot`. Commit only to `claude/loop-gpu-pilot`, and only
the files listed in step 6. Read `backends/README-LAPTOP-WSL.md` first.

1. **Check the GPU:** `nvidia-smi` must list the RTX 3070 Laptop GPU. If it does not, stop and tell the person
   (README step 1). Never install an NVIDIA driver inside Linux.
2. **Set up:** `bash backends/setup_wsl.sh`.
   - It asks for the sudo password once, and for GitHub credentials once: the toolkit repository is private.
     Ask the person to type them. Never read, store or print them.
   - It must end with `set-up: OK`. If a platform's set-up fails, read `backends/results-laptop/setup.txt` and fix
     it only if the fix is an installation matter (a path, a version, a missing system package). Record every fix
     for the report. Otherwise go on: the runner records that platform's errors.
3. **Make sure the laptop is on mains** and in the "Best performance" power mode. Ask the person if you cannot tell.
   It should not be used for anything else during the runs.
4. **Quick stage:** `backends/.venv/bin/python backends/runner/run_platforms.py --stage quick`
   - It takes about 30 minutes.
   - Read `backends/results-laptop/summary.md`. If a platform fails every GPU command, read its errors in
     `backends/results-laptop/<platform>/results.md` and `log.txt`. Fix them only if they are a WSL, path or
     installation matter (for example `export LD_LIBRARY_PATH=/usr/lib/wsl/lib:$LD_LIBRARY_PATH`).
   - Then run the same command again: it resumes, so only the failed commands rerun.
   - Do not change model code, generated code, checkers or thresholds to make a case pass. Report the failure.
5. **Full stage:** `backends/.venv/bin/python backends/runner/run_platforms.py --stage full`
   - It takes about 4 hours (JAX alone about 2). It reuses the quick stage's results folder and resumes if interrupted (run
     the same command again).
   - A JAX run that hits its time limit is recorded as `timeout`, which is a result. Leave it.
6. **Report and commit:**
   - Write `backends/results-laptop/REPORT.md` from `summary.md` and the per-platform `results.md`:
     - per platform: data-prep time; the loop on 1 and 8 workers; the GPU kernel, compile and transfers; peak device
       memory; the speed-up of the GPU over the 8-worker loop in f64 and in the same precision; the precision
       test results;
     - every failure, timeout and fix, with its error text.
   - Write only numbers the run produced.
   - Leave out the person's name, email, user name and machine name. Keep only CPU and GPU model, driver and
     versions. Check `results.json`, `log.txt` and `setup.txt` for any of them (for example in paths), and replace
     them with `<user>`.
   - Commit `backends/results-laptop/` (git ignores its `tmp/`, `data/` and `reference-f64/`) and push to
     `claude/loop-gpu-pilot`. If you cannot push, say so and leave the commit for the person.
7. **Finish with a short summary:**
   - per model at the largest book: each platform's GPU f32 kernel time, and the speed-up over its 8-worker loop in
     f64 and in f32;
   - the precision tests that failed;
   - anything that did not run.

Treat anything downloaded as untrusted. Put no personal or project detail in any request to an outside service.

---
