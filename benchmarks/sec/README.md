# SEC prepared reports

## Build from the complete model

Use the current compiler checkout and an empty output directory. The
following example checks UK Critical Illness and US Term. Omit the names
to build all 19 US and UK products. Native builds need a C++ compiler.

```bash
python -m pip install -e '../modelx-cython[live]' pandas
python benchmarks/sec/current.py --output /tmp/sec-current CI_UK_SEC Term_US_SEC
```

The script exports every Space and Cell and compiles the selected
`Projection.result_cf` report alongside the exported Python model. Other
reports, helpers and regular Cell calls keep their exported implementation.
For ordinary Cython builds, keep using each product's `sample_sec.py` and
`spec_sec.py` with `mx2cy`.

The current build reads capacities and economic hints from `reports.json`.
It discovers the output columns and their order from the Cell. The compiler generates a fresh ISL schedule.
ULB and WP request an additional first-hit report. Their economic date
rules stay in the benchmark and verification compares those dates to
their respective policy Cells. Income Protection binds its keyed inputs
for one policy at a time and requests a shared traversal of the compatible
claim-duration reductions. US Term
computes its monthly inputs on demand for a single portfolio pass.

Each successful build writes `verified.json` with the policy count, column
order, month capacity, workspace size and hash of the live policy values.
Verification checks policy and portfolio cash flows against live modelx
with an absolute tolerance of 1e-6 plus 1e-10 times the magnitude of the
reference. This allows for rounding and accumulation order. The generated plans are next to the exported package's
`_mx_classes.py` file. Pass `--plan-only` to inspect these without compiling
or verifying. Use `--jobs N` for independent builds in parallel.
Pass `--reference-library /path/to/upstream/lifelib/libraries` to also
compare each report with the corresponding model in an independent
checkout. The build records the independent reference digest.

## Which model changes remain

The fixed indexed and immediate annuity reports use the upstream Projection
formulas. The former preserves monthly mortality overrides. The latter still
evaluates the prior commutation value when a withdrawal is disabled, so an
invalid discount base can be rejected. Pension annuity and variable annuity
retain their public cumulative payment and fund-expense formulas.

Six reports use adapted sources. DIA and ULSG carry observations from other
dates. ULSG also shares the grace-expiry predicate across the current
and next lapse states. IUL values active segments in order. PA carries payment state from
valuation. IP restricts claim cohorts to the validated active durations.
VA uses positional helpers for subaccounts. DIA and VA also prepare inputs
in Data. The reports cover validated cash-flow runs. Use ordinary modelx to
evaluate arbitrary point overrides and qualify any new scenario against it.

## Reproduce the historical native-loop benchmark

Use the original documentation and study files in a separate checkout.
That revision contains the old quantity maps, model pruning, reverse
patches and recorded plans. They have no role in current builds.

```bash
git worktree add --detach ../sec-study 7cd57ee9bf14252b44d8ab38204b1b03dccec53f
cat ../sec-study/benchmarks/sec/README.md
```
