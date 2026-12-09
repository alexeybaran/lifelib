# va-inputs: the task V model, VA_US_SEC

The model is `lifelib/libraries/uslib/products/variable_annuity/VA_US_SEC/`, an individual deferred variable
annuity with a guaranteed lifetime withdrawal benefit (GLWB) and a guaranteed minimum death benefit (GMDB),
projected from a valuation date. Every file here was written from **live modelx** on 2026-12-09 and checked
again by an independent plain-Python evaluator that reads only these files: every reference value agrees bit
for bit. The conventions are those of `INPUTS/README.md`: raw little-endian float64 `.bin` files unless a
dtype is stated; "column-major" = first index fastest; floats as hex strings are `float.hex()` values.

## Structure

- **Spaces.** The model has two: `Data` (no parameters; reads the CSV tables once per model) and
  `Projection`, one item per policy, `Projection[idx]`, `idx` = the policy's index. Here `Data` is replaced
  by the files in `data/`: the formulas read it through their `data` Reference, as `data.NAME()` or, for
  three Data References, `data.NAME` without a call (`data.json` `access`). There is no `Market` or `Actual`
  Space, no nesting, no reference to another item, and no item key but `idx`.
- **Scenarios.** Deterministic and per policy, not stochastic and not a loop: each policy reads one row of
  the scenario tables, its return scenario `data.return_scenario_number()[idx]` (a row of `return_array`
  [18 scenario rows, 10 subaccount ids, 1142 months]) and its rate scenario `data.rate_scenario_number()[idx]`
  (a row of `vix_sq_array` and `cmt10_array` [18, 1142], read by `scenario_rate(t, name)`, `name` = `VIX_SQ`
  or `CMT10`). Rows are numbered from 1 (row 0 is an unused filler); a row is the deterministic path of one
  `scenario_id` of the model point table (the shipped book uses rows 1..17).
- **Funds.** Each policy holds the subaccounts of its fund set (`data.fund_sub_ids()[set, j]`, `j` =
  0 .. `subaccount_count() - 1`; the shipped policies all hold fund set 1 = subaccounts 1 and 2). Cells keyed
  by a subaccount id `i` (1..9): `sa_pp(t, i)`, `sa_pp_at(t, i, timing)`, `unit_growth(t, i)`,
  `inv_return_mth(t, i)`, `alloc(i)`, `fund_expense_rate(i)`, `sa_pp_init(i)`; `subaccount_id(j)` maps a
  position to an id. `av_pp(t)`, `av_pp_at(t, timing)`, `fund_expense_pp(t)`, `asset_charge_pp(t)` and others
  sum over the held subaccounts in a `for j in range(subaccount_count())` loop inside the Cell.
- **Other Cell keys** (all int): `timing` (`BEF_NB` .. `BEF_ANNIV`), `kind` (`DEATH`, `LAPSE`, `MATURITY`,
  `ALL`), contract quarter `k` (`vix_sq`, `phi_glwb_vix`, and completed years `k` in `surr_charge_rate_at`),
  policy month `m` (`t_of_month`, `prem_scheduled_pm`, `wd_scheduled_pm`), attained age `a` / `x`.

Book: the 23 shipped policies, `idx` = 0..22 (`model_point_table_sec.csv` in row order: 8 policies issued at
the valuation date, 14 in force at it with 6 to 719 months elapsed, 1 issued 15 months after it). Each policy
is projected for `t` = 0 .. `proj_len() - 1` (`proj_len()` per policy: 720, 694, 720, 720, 720, 720, 720,
720, 720, 714, 600, 589, 576, 660, 655, 680, 679, 160, 1, 680, 595, 620, 735). Policy 22 is issued at
`t` = 15: its quantities are 0.0 in months 0..14.

| File | Content |
|---|---|
| `formulas.json` | `{"Projection": {cell name: source}, "_params": {"Projection": ["idx"]}}`: the 196 Cells the results evaluate, with every Cell their sources name, as written in the model (documentation included). Left out (45 of the model's 241): the reports `result_*`, the `check_*` Cells, the text label accessors and `model_point`, and the Cells the shipped run never evaluates (`phase`, `sa_weight`, `inv_income`, `av_at`, the three float-keyed engine Cells `lapse_itm_mult`, `fee_rate_vix_raw`, `fee_rate_vix_clip`, ...) |
| `refs.json` | `{"refs": {name: {"kind", "value"}}, "strings": {}}`: the 72 scalar References the formulas read by bare name; `kind` is `int` or `float` (value as hex). The timing stages `BEF_NB` .. `BEF_ANNIV` (0..9), the kinds `DEATH` .. `ALL` (0..3) and the scenario columns `VIX_SQ`, `CMT10` (0, 1) are int References |
| `data.json`, `data/NAME.bin` | Every `data.NAME` the formulas read; `access` is `call` (`data.NAME()`) or `attribute` (`data.NAME`: `read_last_mth`, `read_last_sub_id`, `read_last_age`). Scalars in `data.json` (`"kind": "scalar"`); arrays in `data/NAME.bin`, dtype (`float64` or `int64`) and shape in `data.json`, **column-major**. The 44 arrays of shape [23] are per policy, indexed by `idx` (flags such as `is_gmdb_rollup`, `has_wd_init` are int64 0/1); `sa_pp_init_array` [23, 10] by policy and subaccount id; the others are tables, read as their Cells show: `return_array` [18, 10, 1142] by scenario row, subaccount id and month; `return_first_mths` [18, 10]; `vix_sq_array`, `cmt10_array` [18, 1142]; `rate_first_mths` [18]; `alloc_array`, `fund_expense_array`, `fund_held` [2, 10] and `fund_sub_ids` [2, 9], `fund_sub_count`, `fund_sub_id_last` [2] by fund set; `gawa_pct_array` [2, 121] by grid and age; `mort_table_array` [3, 81] by schedule and age − `mort_age_base`; `surr_charge_rate_array` [3, 96] by schedule and year; `prem_amount_array`, `wd_amount_array` [3, 1142] by transaction programme and policy month; small index vectors |
| `types.json` | From the live run: the Python types each Cell returned and the kinds of its arguments (`types`, `argkinds`) |
| `results.json` | `quantities` (the 20 result quantities, in output order), `calls` (for each quantity, the Cell and the arguments after `t`: a Reference name, or an int literal: `claims_death` is `claims(t, DEATH)`, `sa_pp_1` is `sa_pp(t, 1)`, the others `Cell(t)`), `proj_len` per policy, `T` = 735, `points` = 23, `timing_policies` = 6647, the layouts below, and totals of the shipped results |
| `results_shipped.bin` | float64 [23 policies, 20 quantities, 735 months] row-major: the quantity of each policy for `t < proj_len()`, 0.0 for later months |
| `expected_timing.bin` | float64 [20 quantities, 735 months] row-major: the timing book's totals, policies `n` = 0..6646 (= shipped policy `n mod 23`), each total added in policy index order from 0.0 (any order is accepted, brief 7b) |
| `cells_Projection.bin`, `cells.json` | For debugging a port: every cached scalar value of policy 16 (`VA-000006-M41`: in force at month 41, VIX-linked GLWB fee, CMT-linked GMDB roll-up), 71,605 rows of 6 float64 `[cell id, policy index, arg1, arg2, arg3, value]`; `cells.json` gives the Cell name of each id and its number of arguments; unused argument slots are 0.0; booleans are 0.0 or 1.0 |
| `check_va.py` | The comparison the evaluator runs: `python3 check_va.py shipped|timing OUT_DIR VA_INPUTS` |

The 20 quantities: `pols_if`, `pols_lapse` (decrements); `premiums`, `asset_charges`, `fees_glwb`,
`fees_gmdb`, `maint_fees`, `withdrawals`, `glwb_payments`, `claims_death`, `claims_lapse`, `expenses`,
`net_cf` (cash flows of `result_cf`, in force); `av_pp`, `sa_pp_1`, `fund_expense_pp`, `surr_benefit_pp`
(account value and fund mechanics, per policy); `gwb_pp`, `gawa_pp` (GLWB bases), `db_pp` (GMDB death
benefit), per policy.

In the formulas, `**` on floats is the C library's `pow` (what CPython calls), `//` and `%` are Python's
floor division and modulo (also on floats: `v // 1.0` in `rollup_rate`), and `x != x` is a NaN test, as
written. No Cell needs a module (`math`, `numpy`, `pandas` are not used by the 196 Cells).
