# inputs: inputs and reference results for the platform pilot

This directory is `pilot-package/inputs/` (`INPUTS` in the brief). Nothing in it needs any other file to
be used. Model paths below are in the `lifelib` repository named in the brief.

Conventions for every file:
- `.bin` files are raw little-endian IEEE float64 unless a dtype is stated, with no header.
- "Row-major [a, b]" means the last index varies fastest (NumPy's default, C order); "column-major"
  means the first index varies fastest (Fortran and Julia order).
- Floats in JSON written as strings such as `"0x1.8p+1"` are Python `float.hex()` values (exact; C's
  `strtod` and most languages' hex-float parsers read them). Plain JSON numbers are written with 17
  significant digits and are also exact.

`../check_outputs.py` is the comparison the evaluator runs on every prototype:
`python3 pilot-package/check_outputs.py KIND OUT_DIR` with KIND one of `asset`, `shipped`, `twins1050`,
`change`, `rerun`. It needs NumPy only. Agents may run it on their own outputs.

Every reference was computed by **live modelx** (the model as the project runs it) on 2026-12-09, and
checked again by an independent plain-Python evaluator that reads only the files here: the two agree
bit for bit on every value, except 9 of the 36 `cs01` values of the timing book (within 2e-8; that sum
is a BLAS dot product in the model, see below).

## `dv01/`: the nested DV01 model (tasks A, C1, C2, F)

The model is `lifelib/libraries/uslib/products/fixed_deferred_annuity/dv01_sec/` (Python sources, and
`dv01-sec.md` beside them), built on `MYGA_US_SEC` in the same folder. **The pilot uses a reduced
scope:** `dv01/reduce.py` replaces nine Cells of `Actual` and `Valuation` with simpler formulas (no
market value adjustment, no minimum guaranteed surrender value, no free-withdrawal allowance; maturity
pays the account value; the lapse rate has no MVA factor). Its docstring lists them. Every file here is
of the reduced model (`build_model()` followed by `reduce(model)`); the full model is not part of the pilot.

Book: the 14 shipped policies (indices 0..13 of `model_point_table_sec.csv`), ESG path 1, closes
(valuation months) −1, 11 and 23, the base curve (shock −1) and 12 key-rate curves (shock 0..11).

| File | Content |
|---|---|
| `formulas.json` | The source of every Cell the report evaluates, exactly as live modelx holds it: `{"Actual": {cell name: source}, "Valuation": {...}, "Market": {...}, "_params": {...}}`. Cells the report never evaluates are left out. The SEC formulas installed into `Actual` and `Valuation`, and the ones each Space replaces, are already resolved per Space. A Cell's name can differ from the name in its `def` (`contract_net_cf` holds SEC's `net_cf`). `"_params"` gives each Space's item parameters: `Actual[idx, scen_id]`, `Valuation[valuation_month, idx, scen_id, shock]`, `Market[as_of_month, scen_id, shock]`. Inside formulas, `act` (in `Valuation`) is the `Actual[idx, scen_id]` item and `mkt` is the `Market` item it is valued on |
| `refs.json` | The scalar References the formulas read by bare name (`BEF_NB`, `shock_bp`, `maturity_age`, ...): `kind` is int, bool, float (value as hex) or inttuple |
| `data.json`, `data/NAME.bin` | Every `data.NAME` / `data.NAME()` the formulas read: scalars in `data.json`; arrays in `data/NAME.bin`, dtype (`float64`, `int64` or `uint8`) and shape given in `data.json`, **column-major**. Arrays indexed by policy have the policy index first |
| `esg_P.bin` | `ESG.P_t_T_path(i, j, 1)`: the price at close `i` of 1 paid at month `j` on ESG path 1; float64 [41, 601] **column-major** (`i` = 0..40, `j` = 0..600); NaN where `j < i` |
| `types.json` | From a run of the live model: per Space, the Python types each Cell returned (`ItemSpace` = an item of another Space), the kinds of its arguments and the lowest and highest argument values seen |
| `report.json` | The report: `dv01`, `cs01` (3 closes x 12 keys, also as hex in `dv01_hex`, `cs01_hex`), `dv01_total`, `cs01_total`, `liability_pv["m,i,k"]` (hex) for every close `m`, policy index `i` and curve `k` (−1 = base), `base_cf["m,i"]` (hex list: `cashflow_at_offset(j)` for `j` = 0, 1, ...), `months`, `keys`, `ids`, `shock_key_months`, `book_projection_end`, and the seconds live modelx took |
| `report_dv01.bin`, `report_cs01.bin` | The same two tables, float64 [3, 12] row-major (close, key) |
| `expected_twins1050.json` | The report on the **timing book**: 1,050 policies, policy `n` (0..1049) = shipped policy index `n mod 7`. Fields `dv01`, `cs01`, `dv01_hex`, `cs01_hex` (3 x 12), totals. Live modelx on the 7 distinct policies, the 1,050-policy sums assembled in index order as the model's `outer.py` does |
| `expected_change_C1.json` | The report on the shipped book after change C1 of the brief (live modelx, change applied with `new_cells` and `set_formula`), same fields |
| `expected_param_C2.json` | The report on the shipped book with `Market` Reference `shock_bp = 2e-4` in place of 1e-4 (live modelx), same fields |
| `cells_Valuation.bin`, `cells_Actual.bin`, `cells_Market.bin`, `cells.json` | For debugging a port: every cached scalar Cell value of a few items (the items are listed in `cells.json`). Rows of 8 float64: `[cell id, key1, key2, key3, key4, arg1, arg2, value]`. `cells.json` gives the Cell name of each id, each Cell's number of arguments and the item keys; unused key slots are −9 and unused argument slots 0; booleans are 0.0 or 1.0 |
| `reduce.py` | The nine replacement formulas (for reading; already applied in every other file) |

What the report is (from `dv01_sec/report.py` and `outer.py`), for each close `m` in (−1, 11, 23):
- `base = sum over policies i, in index order, of Valuation[m, i, 1, −1].liability_pv()`;
- `dv01[m][k] = base − sum over i of Valuation[m, i, 1, k].liability_pv()`;
- `cf[j] = sum over i of Valuation[m, i, 1, −1].cashflow_at_offset(j)` for `j` in
  `range(max(0, book_projection_end − m − 1))`;
- `cs01[m][k] = base + sum over j of cf[j] * Market[m+1, 1, k].price(m + j + 2)`.

Each sum is one accumulator starting at 0.0, terms added in index order, except the last one, which the
model computes with NumPy's `dot` (BLAS): a sequential sum there differs by up to about 1e-8, well
inside the tolerance. In the formulas, `**` is Python's float power, which on this machine is the C
library's `pow`; `exp` and `log` are the C library's.

## `asset/`: the asset step (task B)

The step: the Milestone II asset roll-forward with the simple policy (fixed proportions at decisions,
pro-rata funding of shortfalls), numerical contract (b). Its specification **is** the plain-Python
reference `asset/w6ref.py`: `run(refs, tb, b, T=600)` with `refs` and the tables below; `tb` is only passed on
to the table functions below (a port may drop it). Book: 100 opening instruments, 49 decision months, candidate new
issues at each decision. Its docstring defines the instrument index and the order of every sum.

`w6ref.py` reads the per-unit tables through five functions of a module `nkern.kbook` that it imports:
`t_pv(tb, book, row, t)`, `t_pvc(...)`, `t_pvd(...)` and `t_lv(tb, book, row, e, t)`, `t_R(...)`. They are
not shipped: each reads the compact table below at global row `g = refs["roff"][book] + row`, position
`p = rowmap[g]`, column `t + 1` (legs: leg entry `refs["gpk_lo"][g] + e`, position `legmap[...]`). A port
does the same in its own way.

| File | Content |
|---|---|
| `w6ref.py` | The reference implementation and the definition of the arithmetic order |
| `meta.json` | `scalars` (C, NS, REP, G, nopen, fx_cost, DPM, tol, min_cash, operating_cash, sweep_on, ratio, liab0, cash0); `arrays` (name, dtype, shape of each file in `refs/`); `tables` (NROW global rows, NLEG leg entries); `compact`; `reference` (`trials`: the 5 opening amounts `b`, also as hex; `quantities`: the names of the 34 monthly quantities; `n_inst`: instruments per trial); `solve` (`rule`, `answer`, `answer_hex`, `trace_hex` = the 40 [mid, value] pairs) |
| `refs/NAME.bin` | The arrays `run` reads, int64 or float64, flat (reshape by `meta.json`). `gnet` uses −1 for "no netting set". `refs` = `meta.json` `scalars` plus these arrays, by name |
| `rowmap.bin`, `legmap.bin` | int64 [NROW], int64 [NLEG]: position of global row `g` / leg entry in the compact tables, or −1. Kept: the opening rows and every candidate bought in any run with an opening amount from 0.80 to 1.30 x `ratio*liab0`. A run that reads a row marked −1 is outside the inputs (no correct run does) |
| `tab_pv.bin`, `tab_pvc.bin`, `tab_pvd.bin` | float64 [rows kept, 601] row-major: value per unit of the row at month `t = −1..599` in column `t + 1`; NaN before a candidate's decision month |
| `tab_lv.bin`, `tab_R.bin` | float64 [legs kept, 601] row-major: leg value and receipt per unit, column `t + 1` |
| `ref_months.bin` | float64 [5 trials, 600 months, 34 quantities] row-major: the monthly results of the 5 trial amounts, in the order of `meta.json` `reference.quantities`. Each is the same-named entry of `run(...)["months"][t]`; `x[k]` is element `k` of list `x`; `kind` is the month's kind as a float; `n_held` is the number of instruments with nonzero units after month `t` (`len(held)`) |
| `ref_units.bin` | float64 [5, 225]: units of every instrument after month 599, by instrument index, zero for instruments not held and zero-padded to 225 |
| `ref_inst.bin` | int64 [225, 3]: (book, row, global row) of each instrument of trial 0, by instrument index |

The solve: bisection on the opening amount, 40 halvings from `lo = 0.80*b0`, `hi = 1.30*b0`, `b0 =
ratio*liab0`: `mid = 0.5*(lo+hi)`; if `value` at month 599 of `run(refs, tb, mid)` is negative, `lo = mid`,
else `hi = mid`; the answer is `0.5*(lo+hi)` after 40 halvings. The reference values and the trace were
checked by running `w6ref.py` from these files alone: every value is bit-equal.
