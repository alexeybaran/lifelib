# round2: the second review of the platform choice

`REVIEW2.md` is the report. **The pilot package to launch is `launch/pilot-package/`** (brief, six addenda,
`inputs/`, `check_outputs.py`): copy that directory, and nothing else from here, to `pilot-package/` in the
toolkit repository (the coordinator adds `toolchains/codon/`). Its sources in this directory are `PILOT-BRIEF.md`,
`PILOT-ADDENDUM-{julia,incumbent,rust,dotnet,codon,mojo}.md` and `pilot-inputs/`.
**Coordinator and evaluator only, never published to the agents:** `PILOT-EVALUATION.md` (opens with the
selection criteria, also in `SELECTION-CRITERIA.md`), `PILOT-UNSEEN-TASK.md` and `unseen-inputs/` (task U,
released only at its message), `unseen/` (`make_unseen_inputs.py`, `check_unseen.py`), `dv01-reduced/`
(`reduce.py`, the scripts that made the reduced inputs and live references, and `evaluator_change.json`),
and `BRIEF-REVIEW.md` (the independent review of the package). The experiment directories below hold complete
Julia solutions of the pilot's tasks and must not be visible to the agents.

Build outputs, downloads and dumps are outside the repository in `/root/alm_build/platform-review2/` (`$R2`).
`$R` is the first review's `/root/alm_build/platform-review/` (Julia 1.13.4 in `$R/julia/`, depot beside it, its venv with juliacall).
Set `export JULIA_DEPOT_PATH=$R/julia/depot; J=$R/julia/julia-1.13.4/bin/julia; PY=/root/.venv-alm/bin/python` and run from this directory.
Run Python with `PYTHONDONTWRITEBYTECODE=1`. Saved outputs of every experiment are in `results/`.

| Directory | What it holds | Command |
|---|---|---|
| `va/` | The first review's VA_US_SEC comparison re-examined: where the compiled incumbent's time goes (`incumbent_breakdown.py`, `incumbent_faults.py`), a build with the Data Space locked (`build_locked.py`), cell values per policy-month and item size in Julia (`count_cells.jl`) | `$PY va/incumbent_breakdown.py $R/sec/va_cy`; `$J va/count_cells.jl $R2/va/va_sec.jl`; `$PY va/build_locked.py uslib variable_annuity OUT Data` |
| `sec/` | `dump_model.py` (any `*_SEC` model: data, types and every cached value from live modelx), `py2jl2.py` (the first review's translator extended; the changes are listed in its docstring), `check_model.jl` (check every value, time `net_cf`) | `$PY sec/dump_model.py OUT MODEL_DIR; python3 sec/py2jl2.py MODEL_DIR OUT OUT/gen.jl; $J -t 1 sec/check_model.jl OUT/gen.jl OUT` (`SIZES=spec TSIZE=1141` sizes the caches by the contract) |
| `dv01/` | The nested DV01 model in Julia: `dump_dv01.py`, `dump_formulas.py` (live modelx to neutral files, 12 minutes), `gen_dv01.py` (translator for the three Spaces), `run_dv01.jl` (check and timing; the driver stands for Outer and report.py), `profile_dv01.jl`, `jet_dv01.jl`; pilot references: `make_pilot_inputs.py`, `make_change_reference.py`, `make_param_reference.py`, `confirm_change_live.py` | `PYTHONPATH=<repo> $PY dv01/dump_dv01.py $R2/dv01/dump; ... dump_formulas.py $R2/dv01/formulas.json; python3 dv01/gen_dv01.py $R2/dv01/dump $R2/dv01/formulas.json $R2/dv01/dv01.jl; $J -t 4 dv01/run_dv01.jl $R2/dv01/dv01.jl $R2/dv01/dump check|nocheck COPIES` (COPIES -150 = the incumbent's 1,050-policy book). It also runs from the pilot pack: `gen_dv01.py pilot-inputs/dv01 pilot-inputs/dv01/formulas.json OUT.jl`, `run_dv01.jl OUT.jl pilot-inputs/dv01 nocheck 1` |
| `asset/` | The Milestone II asset step (W6, simple policy) in Julia: `dump_w6.py` (inputs and reference results from the project's plain-Python reference; `compact` makes the pilot pack), `solve_ref.py`, `w6step.jl` (the port and a bisection solve), `run_w6.jl` (check and timing) | `$PY asset/dump_w6.py 5000 $R2/asset/w6_5000; $J -t 4 asset/run_w6.jl $R2/asset/w6_5000` (or `pilot-inputs/asset`) |
| `change-test/` | A rider added to VA_US_SEC, timed on the Julia route and on the incumbent: `apply_change.py`, `run_change.sh`, `build_changed.py`, `check_compiled.py` | `python3 change-test/apply_change.py <upstream>/uslib/products/variable_annuity $R2/change/variable_annuity; change-test/run_change.sh` |
| `ai-dev/` | `planted.jl`: seven planted mistakes in the generated VA model: caught at load, by JET, or only at run | `$J --project=$R/julia/env ai-dev/planted.jl $R2/va/va_sec.jl` |
| `julia-ops/` | Time to first result of the full VA model as script, package, system image and executable (`deploy_va.sh`, `VaApp/`); math functions across CPU targets and threads (`repro_math.jl`); old Julia and old package versions (`old_manifest.sh`); juliacall under load (`juliacall_load.py`) | `julia-ops/deploy_va.sh $R2/va/va_sec.jl $R2/deploy-va`; `$J --cpu-target=generic -t 4 julia-ops/repro_math.jl PREFIX`; `julia-ops/old_manifest.sh`; `PYTHON_JULIAPKG_EXE=$J $R/venv/bin/python julia-ops/juliacall_load.py single|queue|threads|process $R2/va/va_sec.jl` |
| `dashboard/` | The dashboard slice: `page.html` (one control, a chart), `server.py` (engine `julia` through juliacall or `incumbent` = the compiled form K), `client.py` (HTTP load test), `run_slice.sh` (starts the server, runs the client, drives the page in headless Chrome) | `dashboard/run_slice.sh julia`; `dashboard/run_slice.sh incumbent` (needs `$R2/asset/w6_5000` and the project's W6 build) |
| `other-languages/` | The liability toy in C# (`dotnet/`: loop, blocked loop, memoised cells) and Mojo (`mojo/liab.mojo`: loop, memoised cells) | `$R2/dotnet/dotnet build -c Release -o OUT other-languages/dotnet; dotnet OUT/Liab.dll seq|blocked|memo 1000 64 600 1`; `$R2/venv-mojo/bin/mojo build other-languages/mojo/liab.mojo -o liab; ./liab seq|memo 1000 64 600` |
| `pilot-inputs/` | Inputs (reduced scope) and live-modelx references for the pilot, and `check_outputs.py` (its `README.md` describes every file) | `python pilot-inputs/check_outputs.py asset|shipped|twins1050|change|rerun OUT_DIR` |
| `results/` | Outputs quoted in `REVIEW2.md` | (outputs only) |

Toolchains installed for this review, each from its official source into `$R2` with the published checksum verified:
.NET SDK 10.0.405 (`builds.dotnet.microsoft.com`, SHA-512), Julia 1.9.4 (`julialang-s3.julialang.org`, SHA-256),
Rust stable 1.100.1 (`static.rust-lang.org`, SHA-256; removed again to free disk), Mojo 1.2.0 (package index).
Codon could not be installed (`exaloop.io` and GitHub releases refused).
