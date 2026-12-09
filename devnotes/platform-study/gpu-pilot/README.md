# Loop pilot: from relationship-style formulas to a fixed loop (C# / .NET), three products

A tool (`looptool/`) reads a liability model written as relationships, one Python formula per Cell. It finds when
each Cell reads each other Cell (this month, earlier months, later months), orders one month, works out the state to
carry between months, and generates C# in two forms from the same schedule:

- **`loop`**: per policy, a loop over months in which every Cell is one assignment in dependency order. The state is
  kept in small fixed arrays; there is no recursion and no allocation.
- **`recursive`**: compiled memoised recursion, one method per Cell with a dense cache and a cache check: the form
  the platform prototypes ran.

The models are MYGA, ULSG and VA (`../round2/*-inputs/`, used in place).

Findings: [REPORT.md](REPORT.md). Every formula adjustment, original and adjusted side by side:
[ADJUSTMENTS.md](ADJUSTMENTS.md). Measured results: [results/pilot_table.md](results/pilot_table.md) (and
`results/pilot_results.json`, `results/pilot_log.txt`).

**Scope.** These changed during the pilot, at the owner's instruction:
- CPU only. The GPU part is **parked**, unverified and never run on a GPU.
- C# as the target. The first route's C back ends and the GPU package are in [legacy-c/](legacy-c/README.md), not
  maintained.
- Each model's own timing book only.

## Run it

You need Python 3.10+ with NumPy, and the .NET 10 SDK. The official install script installs it into a folder of
your choice, with no administrator rights:

```bash
curl -sSL https://dot.net/v1/dotnet-install.sh -o dotnet-install.sh
bash dotnet-install.sh --version 10.0.405 --install-dir "$HOME/.dotnet10" --no-path
export PILOT_DOTNET="$HOME/.dotnet10/dotnet"

python3 pilot/run.py --out results --build build       # all three models: about 10 minutes on 4 cores
python3 pilot/run.py --models myga --skip-bench         # one model, correctness and build costs only
```

On Windows the same works with `dotnet-install.ps1`; it has not been tried there. Per model, the run does this:
1. generates both forms;
2. builds each form clean;
3. checks both forms, on 1 thread and on all cores, against the model's references with the model's own checker;
4. runs the formula-change cycle: edit one formula, regenerate, rebuild, re-run and verify;
5. records the JIT's treatment of the largest methods;
6. times the model's timing book: form × threads (1, all) × the JIT's dynamic PGO (on, off).

Other commands:
- `python3 -I pilot/ref_eval.py ../round2/<x>-inputs models/<model>/adjustments.json`: the independent
  plain-Python proof that a model's formula adjustments are exact.
- `python3 -m looptool.tests.run_diagnostics`: the scheduler's diagnostics on a toy model with one Cell of each kind
  it cannot schedule.
- `python3 pilot/adjustments_md.py`: rewrites ADJUSTMENTS.md.

## Files

| path | what |
|---|---|
| `looptool/model.py` | parse each Cell, fold References, unroll loops whose range is constant, specialise Cells on constant arguments, infer types |
| `looptool/absint.py` | the month (and position) each reference reads, as `t` plus a bounded offset where it can be proved |
| `looptool/schedule.py` | classify Cells and references; delays for reads of later months (retiming); history rings; order; diagnostics |
| `looptool/emit_cs.py` | the C# generator: loop form and recursive form |
| `looptool/tests/` | the toy model of the diagnostics |
| `dotnet/` | hand-written, model independent: `Runtime/Py.cs` (Python semantics), `Runtime/Data.cs` (inputs), `Driver/Program.cs` (runs a form, times it), build settings |
| `pilot/` | `cs.py` (generate, build, run), `run.py` (the whole pilot), `ref_eval.py` (independent evaluator), `models.py`, `adjustments_md.py` |
| `models/<name>/model_config.json` | the per-model declaration the tool reads |
| `models/<name>/adjustments.json` | rewritten or added Cells (ULSG, VA); `models/va/make_adjustments.py` builds VA's from its formulas |
| `results/` | the results measured here (4-core cloud Xeon), per model and combined |
| `legacy-c/` | the C route and the parked GPU material |
