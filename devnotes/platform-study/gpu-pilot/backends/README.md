# Back ends from the neutral schedule

| file | for |
|---|---|
| `BACKEND-TASK.md` | **the task** for each platform agent (Julia, Rust, .NET, Codon, Mojo, Python/Cython, JAX) |
| `BACKEND-SPEC.md` | the schedule format and its exact semantics |
| `schedule/{myga,ulsg,va}.json` | the three models' schedules (regenerate: `python3 backends/export_schedules.py`) |
| `reference/interp.py` | the executable reference: plain Python, reproduces every shipped value and timing total bit for bit (`results/backends/interp_check.txt`) |
| `reference/run.sh` | the pilot's own routes (C# loop; CUDA via CuPy; ILGPU) behind the common commands |
| `runner/run_platforms.py` | one runner for every platform: calls `run.sh`, checks every output, writes tables |
| `setup_wsl.sh`, `README-LAPTOP-WSL.md` | the laptop run under WSL2 |
| `REPORT-TEMPLATE.md` | each platform's report |
| `PRECISION.md`, `precision/` | the f64 / f32 / mixed builds: the precision test (`precision_check.py`, `thresholds.json`), the double sets per model and how they were found (`find_double_set.py`), and a method note for model writers |
| `BACKENDS-NOTES.md` | what will be hard per platform; what is not finished |
