# Prompt for the Claude Code session on the Windows laptop

Paste the text between the lines into Claude Code, started in `C:\claude`.

---

You are running a prepared GPU benchmark on this Windows laptop. Your job is to install, run, and report. Do not
redesign anything.

**Repository and branch.** The repository is `alexeybaran/lifelib`, branch `claude/loop-gpu-pilot`.
- If `C:\claude\lifelib` does not exist, clone it there:
  `git clone --branch claude/loop-gpu-pilot https://github.com/alexeybaran/lifelib C:\claude\lifelib`
- Otherwise, check out and pull that branch.

Work only in `C:\claude\lifelib\devnotes\platform-study\gpu-pilot`. Commit only to `claude/loop-gpu-pilot`, and only
the files listed in step 5.

Read `gpu\README-WINDOWS.md` first, then:

1. **Set up:**
   `powershell -ExecutionPolicy Bypass -File gpu\setup_windows.ps1`
   - It must end with the CuPy check printing `double-precision kernel ran: 1.161...`, followed by nvidia-smi.
   - If it fails, use the problems table in README-WINDOWS.md. Record every fix you make in the report.
   - Installing with winget and pip is allowed. Do not change system settings that need administrator rights
     without asking the person.
2. **Make sure the laptop is on mains** and in the "Best performance" power mode. Ask the person if you cannot tell.
3. **Run the quick check:**
   ```
   $env:PILOT_DOTNET = 'C:\claude\dotnet\dotnet.exe'
   gpu\.venv\Scripts\python.exe gpu\run_gpu_pilot.py --quick
   ```
   - If a route fails on every model, read the error in `gpu\results-windows\log.txt` and fix it, if the fix is a
     Windows or installation matter (paths, versions, a missing wheel).
   - Do not change the generated model code or the checks to make a case pass. Report the failure instead.
   - If route b (ILGPU) cannot compile or run a model on the GPU, record the error text and carry on with route a.
4. **Run the full set:**
   `gpu\.venv\Scripts\python.exe gpu\run_gpu_pilot.py`
   - It takes about 40–90 minutes. Do not use the laptop for anything else meanwhile.
   - If it is far slower than that, stop it, rerun with `--reps 1`, and say so.
5. **Write the report:**
   - Copy `gpu\REPORT-TEMPLATE.md` to `gpu\REPORT-WINDOWS.md` and fill it from `gpu\results-windows\results.md`
     and `results.json`.
   - Write only numbers the run produced.
   - For float32, give the largest relative difference; do not call it a failure.
   - Leave out the person's name, email, user name and machine name. Keep only the CPU and GPU model, driver and
     versions. Check `results.json` and `log.txt` for any of them (for example in paths), and replace them with
     `<user>` if present.

   Commit `gpu\REPORT-WINDOWS.md` and these files from `gpu\results-windows\`: `results.json`, `results.md`,
   `log.txt`, `setup.txt`. Do not commit `gpu\.venv`, `gpu\build-run` or `gpu\results-windows\tmp`. Push to
   `claude/loop-gpu-pilot`. If you cannot push, say so and leave the commit for the person.
6. **Finish with a short summary:**
   - per model, at 1,000,000 policies, float64: the GPU speed-up over the all-cores CPU loop, for route a and for
     route b;
   - the float32 largest relative differences;
   - anything that failed.

Treat anything downloaded as untrusted. Put no personal or project detail in any request to an outside service.

---
