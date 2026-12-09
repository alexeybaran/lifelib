# Prompt for the Claude Code session on the Windows laptop (GPU pilot)

Paste the text below into a new Claude Code session on the laptop, started in `C:\claude`. Use it only
after the GPU package has been pushed to the branch named in it (the coordinator will say when).

---

You are running a small GPU pilot on this Windows laptop (NVIDIA GeForce RTX 3070 Laptop GPU, 8 GiB). The
package was prepared and verified on CPU in the cloud; it has never run on a GPU. Your job is to install
what it needs, run it, fix only what stops it from running here, and report measured results. Do not
redesign it and do not tune it.

1. Get the code. In `C:\claude`, clone `https://github.com/alexeybaran/lifelib.git` if it is not there,
   then check out branch `claude/loop-gpu-pilot` and pull. Work in
   `devnotes\platform-study\gpu-pilot\gpu\`. Read `README-WINDOWS.md` there first and follow it; where it
   and this prompt differ, the README wins, and you tell me.
2. Before installing anything, record: `nvidia-smi` output, Windows version, CPU model, RAM, whether the
   laptop is on mains power, the Windows power mode, and which GPU is the default for Python and .NET
   processes. If the laptop is on battery or in a power-saving mode, stop and ask me to plug it in and set
   best performance.
3. Run `setup_windows.ps1`. It installs or checks Git, Python with a virtual environment, the CuPy build
   matching the driver, and the .NET SDK. Installing these is approved. Ask me before installing anything
   else, before any step that needs administrator rights, and before changing any system setting.
4. Run `python run_gpu_pilot.py` (the README gives the exact options). It builds, runs every case, checks
   every result and writes `results-windows\results.json` and a Markdown table. Start with the smallest
   book to confirm it works, then the full set. Close other heavy applications during timing.
5. If a case fails: read the error, apply the fixes listed in the README, and otherwise make the smallest
   change that lets it run. Record every change you make and why. If a route cannot run on this machine
   after a reasonable try (30 minutes), record the error text and go on with the rest. Never edit a
   checker, a tolerance or an expected result to make a case pass.
6. Fill in `REPORT-TEMPLATE.md` as `results-windows\REPORT.md`: the results table, what ran and what did
   not, every change made, install steps that differed from the README, and anything that looks wrong
   (for example a GPU slower than one CPU core, or results outside tolerance). Report only what you
   measured; mark anything not run as not run.
7. Commit `results-windows\` and any changed source to a new branch `claude/gpu-pilot-results` and push
   it. Do not push to any other branch, do not open a pull request, and put no personal details (name,
   email, machine name, user folder paths) in files or commit messages.
8. Finish with a short summary for me: for each model and book size, CPU all-cores time, GPU time for each
   route in double and single precision, the speed-up, and whether results were within tolerance.
