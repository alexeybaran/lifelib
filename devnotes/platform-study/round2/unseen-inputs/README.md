# unseen-inputs: the task U model, ULSG_US_SEC

The model is `lifelib/libraries/uslib/products/guaranteed_ul/ULSG_US_SEC/` (one Space, `Projection`, one
item per policy). Every file here was written from **live modelx** on 2026-12-09 and checked again by an
independent plain-Python evaluator that reads only these files: every reference value agrees bit for bit.
The conventions are those of `INPUTS/README.md`: raw little-endian float64 `.bin` files unless a dtype is
stated; "column-major" = first index fastest; floats as hex strings are `float.hex()` values.

Book: the 9 shipped policies, `idx` = 0..8 (`model_point_table_sec.csv` in row order). Each policy is
projected for `t` = 0 .. `proj_len() - 1` (`proj_len()` per policy: 432, 732, 732, 732, 351, 492, 427, 1, 757).

| File | Content |
|---|---|
| `formulas.json` | `{"Projection": {cell name: source}, "_params": {"Projection": ["idx"]}}`: the 134 Cells the results evaluate, with every Cell their sources name, as written in the model (documentation included). Text Cells, DataFrame or list-building result Cells and the whole-frame `check_*` Cells are left out |
| `refs.json` | `{"refs": {name: {"kind", "value"}}, "strings": {}}`: the scalar References the formulas read by bare name; `kind` is `int`, `bool`, `float` (value as hex) or `inttuple`. The timing stages `BEF_NB` .. `BEF_INT`, the claim kinds `DEATH` .. `MATURITY` and the status codes `PRE_ISSUE` .. `CEASED` are int References |
| `data.json`, `data/NAME.bin` | Every `data.NAME()` the formulas call: scalars in `data.json` (`"kind": "scalar"`); arrays in `data/NAME.bin`, dtype (`float64` or `int64`) and shape in `data.json`, **column-major**. The 28 arrays of shape [9] are per policy, indexed by `idx`; the others are tables (`coi_rate_array` [2, 122] by schedule and age, `mort_table_array` and `corridor_factor_array` by age, `lapse_rate_array` by policy year, `rop_*` by anniversary), read as their Cells show |
| `types.json` | From the live run: the Python types each Cell returned and the kinds of its arguments (`types`, `argkinds`) |
| `results.json` | `quantities` (the 15 result Cells, in output order), `proj_len` per policy, `T` = 757, `points` = 9, `timing_policies` = 9000, the layouts below, and totals of the shipped results |
| `results_shipped.bin` | float64 [9 policies, 15 quantities, 757 months] row-major: `Cell(t)` of each policy for `t < proj_len()`, 0.0 for later months. Integer and boolean Cells (`status`, `grace_mth`, `is_guar_active`) as float64, `True` = 1.0 |
| `expected_timing.bin` | float64 [15 quantities, 757 months] row-major: the timing book's totals, policies `n` = 0..8999 (= shipped policy `n mod 9`), each total added in policy index order from 0.0 |
| `cells_Projection.bin`, `cells.json` | For debugging a port: every cached scalar value of policies 0 and 4, rows of 6 float64 `[cell id, policy index, arg1, arg2, arg3, value]`; `cells.json` gives the Cell name of each id and its number of arguments; unused argument slots are 0.0 |
| `check_unseen.py` | The comparison the evaluator runs: `python3 check_unseen.py shipped|timing OUT_DIR UNSEEN_INPUTS` |
