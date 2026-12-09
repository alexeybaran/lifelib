# ebs-inputs: inputs and references of task E (EBS BEL with portfolio interaction)

Task text: `PILOT-EBS-TASK.md`. Published to the agents as `pilot-package/ebs-inputs/` (call it `EINPUTS`).
The liability model is the stored `pilot-package/models/fixed_deferred_annuity/MYGA_US_SEC/` with the
CSVs beside it (rules of tasks P and P2: no modelx, no file written by modelx; CSV and JSON files are read
in the platform's own language, with no Python at prepare or run time; Python may only translate `formulas/*.py`
at build time). Everything else the task needs is here.
Nothing here was produced by modelx: the generated inputs come from `make_ebs_inputs.py` (stated formulas,
no randomness), the expected results from the plain-Python reference `ebs_reference.py`, checked against an
independent month loop `ebs_loop.py` (both in the coordinator's `round2/ebs/`).

Conventions: `.bin` files are raw little-endian float64, no header, **row-major** (last index fastest).
CSV floats are written with Python `repr` (17 significant digits at most; they round-trip exactly).
Hex strings are Python `float.hex()` values. Time is in months from the valuation date: month `t` runs
from time `t` to time `t + 1`; `t = 0 .. T - 1`, `T = 495`.

| File | Content |
|---|---|
| `formulas/Projection_changed.py` | The two Cells of `Projection` that change (`scenario_rate`, `credit_rate`; changed lines end in `# EBS`) and the new Reference `portfolio`. Every other Cell and Reference of the stored `Projection`, and the whole `Data` Space, are unchanged |
| `formulas/Scenario.py` | The `Scenario` Space: one item per scenario, 7 Cells (`zero_rate`, `knot`, `disc`, `disc_row`, `one_month_growth`, `par_coupon`, `rate_shift`), References at the end |
| `formulas/Portfolio.py` | The `Portfolio` Space: one item per trial, 18 Cells (the month step, the earned rate, the feedback `renewal_rate`, the output sums), References at the end |
| `formulas/portfolio_kernels.py` | The per-bond arithmetic as plain functions (direct style), called from `Portfolio` Cells: `flow`, `unit_value`, `opening`, `receipts`, `market_value`, `trade`, `book_yield` |
| `params.json` | (Optional to read: its scalars equal the References at the end of `Scenario.py` and `Portfolio.py`, and the solve rule is in the task text.) Book size (1,120), `T`, scenario names in order, curve convention, portfolio parameters (`buffer_ratio` 0.01, reinvestment terms 5/10/20 years with weights 0.25/0.5/0.25, semiannual coupons), `crediting_spread` 0.0055, and the solve rule (start points, secant update, stopping rule, `tol` 1e-7, at most 12 trials) |
| `opening_portfolio.csv` | 40 opening bonds: `bond_id, coupon_rate` (annual, paid half every 6 months), `maturity_month` (time of the last payment, 9 .. 360), `face_weight` (relative face; the opening amount fixes the scale) |
| `zero_curves.csv` | One row per scenario and time `tau = 0 .. 495` (9 x 496 rows): `scenario, tau, liab_rate_shift, z1 .. z30`: annually compounded zero rates at the knots 1 .. 30 years, and the shift added to the liability's market rate and MVA reference yield (the scenario's 7-year rate less the base's; 0.0 throughout `base`) |
| `scenarios.csv` | `scen_id, scenario, description`: how each of the 9 curves was built from the base curve (for reading only, not needed for the calculation; `zero_curves.csv` holds the values; the description is quoted and contains commas) |
| `results.json` | The outputs a platform writes (names, layouts, quantity definitions), the expected files and the tolerances |
| `expected_bel.json` | BEL, trial count and trial history per scenario, the maximum; also `start_amount` (A0), `margins` (how far each solve's last two trials are from the stopping threshold), `base_tail_months`, and the reference's run times. For checking and debugging only: a run must compute `A0` itself and never read this file |
| `expected_base_trial0.bin` | float64 [7, 495]: the 7 series quantities of the base scenario's **first** trial (opening amount A0) |
| `expected_base_series.bin` | float64 [7, 495]: the same at the base scenario's **last** trial (opening amount = BEL) |
| `debug_base_trial0.bin` | float64 [13, 495]: the base scenario's first trial, 13 quantities (`results.json` `debug_quantities`: the 7 above and `receipts, cash_pre, mv_pre, sell_frac, reinvest, value`), for debugging a port |
| `check_ebs.py` | The comparison the evaluator runs: `python3 check_ebs.py OUT_DIR EINPUTS` (NumPy only) |

The 7 series quantities, in this order: `liab_cf, mv, cash, earned_rate, renewal_rate, total_av, total_pols`
(each the `Portfolio` Cell of that name at `t = 0 .. 494`).

How the References of the new Spaces are bound from these files:
- `Scenario[s]`: `scen_id = s` (position in `params.json` `scenarios`; the same order as `scenarios.csv` `scen_id` and as the row blocks of `zero_curves.csv`); `zero_curve[tau, j - 1]` = column `z{j}`
  of the scenario's row `tau`; `liab_shift[tau]` = column `liab_rate_shift`; `reinv_term_years`,
  `max_term_months` from `params.json`.
- `Portfolio[s, A]`: `scen` = `Scenario[s]`; `opening_amount = A`; `liab[n]` = the trial's Projection item of
  policy `n` (data index `n mod 14`); `kn` = the kernels; `open_coupon`, `open_maturity`, `open_face_weight` =
  the columns of `opening_portfolio.csv` by row, `n_open = 40`; the scalars from `params.json`
  (`book_size`, `T`, `buffer_ratio`, `crediting_spread`, `reinv_term_years`, `reinv_weight`); `EOM = 7`.
- `Projection[n]` of a trial: as stored (`data` = the Data Space, `idx = n mod 14`), plus `portfolio` = the
  trial's `Portfolio` item.
