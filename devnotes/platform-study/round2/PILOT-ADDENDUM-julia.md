# Pilot addendum: Julia

Read with `PILOT-BRIEF.md`. Your platform name is `julia`: directory `pilot/julia/`, branch `pilot/julia`.

## Platform
Julia 1.13.4, one language for both styles: relationships as memoised functions (one function per Cell,
order of calculation by demand), direct code as ordinary functions.

## Installation (part of your budget)
1. Read `https://julialang-s3.julialang.org/bin/versions.json`; take the `x86_64-linux-gnu` archive of
   version 1.13.4; download it from the URL given there; check its `sha256` from the same file; unpack it
   into a directory of your own. Do not use `juliaup` or an install script.
2. Set `JULIA_DEPOT_PATH` to a directory of your own. Packages come from `pkg.julialang.org` and its
   mirrors (allowed). None is required. Optional: `PrecompileTools`, `JET` (static checks), `PackageCompiler`.
3. Commit `Project.toml` and `Manifest.toml`.

Allowed hosts besides the package indexes: `julialang.org`, `install.julialang.org`,
`julialang-s3.julialang.org`, `pkg.julialang.org` (and `us-east.`, `us-west.`, `eu-central.pkg.julialang.org`),
`storage.julialang.net`, `docs.julialang.org`.

## Starting material
The rule of the brief (section 3) applies. For Julia the relevant published material is
`devnotes/platform-study/review-experiments/sec/py2jl.py` (a translator from the formulas of one modelx
Space to Julia functions with typed caches) and `review-experiments/julia/` (memoisation and scheduling
macros on toys). Extending them, writing your own or porting by hand is your choice; declare what you used.

## Things known about the platform (so that you do not lose time on them)
- Python's float `**` calls the C library's `pow`. `ccall((:pow, "libm.so.6"), Float64, (Float64, Float64), a, b)`
  gives the same bits; Julia's own `^` and `exp` do not always, and Julia's `exp` changes with the CPU
  target. The library shipped inside Julia is `Base.libm_name` (openlibm).
- Julia does not fuse `a*b + c` unless asked (`muladd`); `@fastmath` is not allowed (brief, section 7).
- A struct field of abstract or `Any` type, or a `Dict{Any,Any}` on the hot path, costs a factor of 10 or
  more silently. `JET.report_opt` finds run-time dispatch; `JET.report_call` finds misspelt names, wrong
  argument counts and wrong field names without running the model.
- Threads: `julia -t 4`; give each thread its own items and caches; sum results in policy order.
- A `const` function and a variable of the same name collide at run time, not at load. Errors in a formula
  (a misspelt Cell name) appear only when that formula runs, unless JET is run.
- Compilation happens at first call: `process_s` includes it; `PrecompileTools` or a system image moves it
  to `setup` (fair).
