# myga-inputs: the task M model, MYGA_US_SEC (standalone)

The model is `lifelib/libraries/uslib/products/fixed_deferred_annuity/MYGA_US_SEC/` (one Space,
`Projection`, one item per policy), the **full** standalone model: not the reduced formulas of task A
(`INPUTS/dv01/reduce.py` does not apply here). Every file here was written from **live modelx** on
2026-12-09 and checked again by an independent plain-Python evaluator that reads only these files: every
reference value agrees bit for bit. The conventions are those of `INPUTS/README.md`: raw little-endian
float64 `.bin` files unless a dtype is stated; "column-major" = first index fastest; floats as hex strings
are `float.hex()` values.

Book: the 14 shipped policies, `idx` = 0..13 (`model_point_table_sec.csv` in row order, the same 14 as
task A), on the rate scenarios of `rate_scenario.csv` (no ESG, no `Market` Space). Each policy is projected
for `t` = 0 .. `proj_len() - 1` (`proj_len()` per policy: 480, 480, 480, 480, 480, 480, 480, 468, 450, 450,
420, 419, 1, 495). Policy 13 is issued 15 months after the valuation date (`duration_mth` = −15): its
16 result quantities are 0.0 in months 0..14, before its issue.

| File | Content |
|---|---|
| `formulas.json` | `{"Projection": {cell name: source}, "_params": {"Projection": ["idx"]}}`: the 127 Cells the results evaluate, with every Cell their sources name, as written in the model (documentation included). Text Cells, DataFrame result Cells (`result_*`) and the whole-frame `check_*` Cells are left out |
| `refs.json` | `{"refs": {name: {"kind", "value"}}, "strings": {}}`: the scalar References the formulas read by bare name; `kind` is `int`, `bool` or `float` (value as hex). The timing stages `BEF_NB` .. `EOM`, the claim kinds `DEATH` .. `ALL`, the scenario columns `MVA_REF_YIELD`, `MARKET_RATE` and `NONE`, `INITIAL`, `RENEWAL` are int References |
| `data.json`, `data/NAME.bin` | Every `data.NAME()` the formulas call: scalars in `data.json` (`"kind": "scalar"`); arrays in `data/NAME.bin`, dtype (`float64` or `int64`) and shape in `data.json`, **column-major**. The 40 arrays of shape [14] are per policy, indexed by `idx` (flags such as `is_geometric` are int64 0/1); the others are tables, read as their Cells show: `market_rate_array` and `mva_ref_yield_array` [4 scenarios, 1 month] (read at `min(t, scenario_last_mth())`), `mort_table_array` [3, 121] by schedule and age, `mva_factor_array` [11, 2] by year and rate column, `surr_charge_array` [3, 6] by schedule and year, `wd_amount_array` [4, 30] by withdrawal schedule and month, `surr_charge_age_cap_array` [101] by age, and small index vectors |
| `types.json` | From the live run: the Python types each Cell returned and the kinds of its arguments (`types`, `argkinds`) |
| `results.json` | `quantities` (the 16 result quantities, in output order), `calls` (for each quantity, the Cell and the References passed after `t`: `claims_death` is `claims(t, DEATH)`, ...; the others are `Cell(t)`), `proj_len` per policy, `T` = 495, `points` = 14, `timing_policies` = 11200, the layouts below, and totals of the shipped results |
| `results_shipped.bin` | float64 [14 policies, 16 quantities, 495 months] row-major: the quantity of each policy for `t < proj_len()`, 0.0 for later months |
| `expected_timing.bin` | float64 [16 quantities, 495 months] row-major: the timing book's totals, policies `n` = 0..11199 (= shipped policy `n mod 14`), each total added in policy index order from 0.0 |
| `cells_Projection.bin`, `cells.json` | For debugging a port: every cached scalar value of policy 4, rows of 6 float64 `[cell id, policy index, arg1, arg2, arg3, value]`; `cells.json` gives the Cell name of each id and its number of arguments; unused argument slots are 0.0; booleans are 0.0 or 1.0 |
| `check_myga.py` | The comparison the evaluator runs: `python3 check_myga.py shipped|timing OUT_DIR MYGA_INPUTS` |

In the formulas, `**` on floats is the C library's `pow` (what CPython calls), as in task A.
