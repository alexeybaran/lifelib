# review-experiments: code and outputs behind `../REVIEW.md`

Everything here was written for the review of `../PLATFORM-CHOICE.md` (2026-12-09). Nothing here
changes the study's files; the study's model layer and toys are imported from `../experiments/`.
Build outputs, downloads and virtual environments are outside the repository, in
`/root/alm_build/platform-review/` (called `$R` below). `$B` is the study's build directory,
`/root/alm_build/platform-study/`. Run Python with `PYTHONDONTWRITEBYTECODE=1` to leave no caches.

Machine: Linux container, 4 cores (Intel Xeon 2.3 GHz, AVX-512), 15 GB. Other work ran on the
machine throughout (load average 1 to 5), so timings are best of 2 to 5 and good to about 10 %;
four-thread figures are the least reliable.

Versions: Julia 1.13.4 (official binary from julialang-s3.julialang.org, SHA-256 checked against
versions.json, in `$R/julia/`, depot `$R/julia/depot`); Julia packages in `$R/julia/env` (JuMP
1.32.1, HiGHS 1.29.0, ForwardDiff 1.5.0, Memoize 0.4.4, JET 0.13.7, PackageCompiler 2.4.5,
PrecompileTools 1.4.0, Revise 3.18.0, ActuaryUtilities 6.1.0, FinanceModels 7.6.0, LifeContingencies
3.0.0, MortalityTables 3.0.0; JuliaC installed as an app); the study's venv `$B/venv` (Python
3.13.18, NumPy 2.5.5, Numba 0.68.1, JAX 0.12.1, Polars 2.2.0); the review's venv `$R/venv` (mypy
2.4.1 with mypyc, Pythran 0.19.0, juliacall 0.9.37); rustc 1.97.0; g++ 13.3; OpenJDK 21.0.13;
Go 1.24.7; the project's `/root/.venv-alm` (modelx 0.33.0, modelx-cython 0.1.1.dev0, Cython 3.3.2).

| Directory | What it holds | How to run (from this directory) |
|---|---|---|
| `results/` | Saved outputs of every experiment quoted in the review | (outputs only) |
| `handwritten/` | `liab_blocked.rs`: the study's liability toy as a hand-written loop with time outside and policies inside (the layout that lets the compiler use SIMD) | `rustc -C opt-level=3 -o $R/liab_blocked handwritten/liab_blocked.rs; $R/liab_blocked 1000 64 600 1 256 out.bin` |
| `scaling/` | `bigmodel.py`: the toy declared K times in one model (247 variables at K = 13), for the study's engine | `$B/venv/bin/python scaling/bigmodel.py 13 interleaved plan.txt; $B/relproj-target/release/relproj_engine plan.txt 1000 16 600 1` |
| `backends/` | Other ways to run the study's traced graph, with the study's `relproj.py` unchanged: `numba_backend.py` (one fused loop, compiled by Numba; `generated_liab_numba.py` is what it generates), `jax_backend.py` (XLA), `live_numpy.py` (memoised recursion over NumPy arrays of scenario x policy: the incumbent's style at its fair best) | `$B/venv/bin/python backends/numba_backend.py 1000 64 600 1 $R/out/liab_eng.bin` (the last argument is an engine output to compare with; same arguments for the other two; `COPIES=13` gives the 247-variable model) |
| `julia/` | The study's two toys in Julia: `liab_forms.jl` (one loop per policy; blocked loop; memoised cells per policy; memoised vectors per month), `relmodel.jl` (a macro that reads relationships, checks them, derives the order and emits one loop) with `liab_rel.jl`, `bond.jl` (direct code, and relationships calling kernels), `latency.jl` (compile and edit cycle, the study's planted mistakes), `bigmodel.jl` (247 variables), `eco_*.jl` (Memoize.jl, ForwardDiff, JuMP with HiGHS, JuliaActuary), `LiabApp/` and `deploy_test.sh` (precompiled package, system image, JuliaC executable) | `export JULIA_DEPOT_PATH=$R/julia/depot; cd julia; $R/julia/julia-1.13.4/bin/julia -t 1 run_liab.jl fused 1000 64 600 out.bin` (forms: `seq blocked cells vcells vcells_all fused`); `EXP=libm julia -t 4 bond.jl rel 2000 64 600 out.bin`; `julia --project=$R/julia/env eco_jump.jl`; `./deploy_test.sh $R/julia $R/deploy` |
| `other-languages/` | The liability toy's loop in Java (also memoised cells), Go, typed Python for mypyc, and Pythran | `java other-languages/LiabSeq.java seq 1000 64 600 1`; `go run other-languages/liab_seq.go 1000 64 600 1`; `mypyc liab_seq_py.py`; `pythran -O3 liab_seq_pythran.py` then `run_pythran.py` |
| `probes/` | `probes.py`: 14 constructs of real projection models tried on the study's model layer; `probes_output.txt` | `$B/venv/bin/python probes/probes.py` |
| `sec/` | The representative models. `analyse_sec.py` (what the formulas of each SEC model use; outputs `sec_structure.md`, `uksec_structure.md`, `uk_structure.md`), `fits_tracer.py` (formulas the study's layer could take as written; `fits_tracer.md`), `static_schedule.py` (whether a fixed order within a month exists; `static_schedule_us.md`, `static_schedule_uk.md`), `dump_va.py` (runs live VA_US_SEC, writes its data and every cached value), `py2jl.py` (translates the model's formulas to Julia; `generated_va_sec.jl` is its output), `run_va.jl` (checks and times the translation), `va_edit.jl` (edit cycle, a planted error, JET), `time_va_compiled.py` (the modelx-cython build of the same model), `relproj_x.py` (13 formulas of VA_US_SEC on an extended copy of the study's layer) | `/root/.venv-alm/bin/python sec/dump_va.py $R/sec; python3 sec/py2jl.py <repo>/lifelib/libraries/uslib/products/variable_annuity/VA_US_SEC $R/sec $R/sec/va_sec.jl; julia -t 4 sec/run_va.jl $R/sec/va_sec.jl $R/sec 400` |
| `dashboard/` | `py_calls_julia.py`: Python calling the Julia model in-process through juliacall | `PYTHON_JULIAPKG_EXE=$R/julia/julia-1.13.4/bin/julia $R/venv/bin/python dashboard/py_calls_julia.py julia` |

The compiled VA model used for comparison was built outside the repository from upstream
lifelib 0.17.6 (`/root/alm_build/upstream-lifelib/`, whose VA_US_SEC Projection module is
identical to this repository's): `/root/.venv-alm/bin/python <upstream>/libraries/uslib/build_sec_cy.py
<upstream>/libraries/uslib/products/variable_annuity --out $R/sec/va_cy` (99 s).
