# MYGA in-force model: the released low-level text and the same model in higher-level syntax

This page compares two texts of one model, the in-force U.S. multi-year guaranteed annuity model of lifelib's
`fixed_deferred_annuity` product:

- the **released model**, `MYGA_US_SEC` (lifelib-products commit `d9788b0`), written in low-level syntax so that it
  compiles to fast code: per-policy attributes copied into `Data` vectors read by row position, and every lookup table
  rebuilt in `Data` as a padded NumPy array with its extents and bounds;
- the **higher-level version**, `MYGA_US_SECH` (the folder beside this page), the same model with that syntax raised: the projection
  keyed by `point_id`, attributes read from the policy's row with `model_point()["x"]`, and tables read with `.loc`,
  `in index` and `index.asof` where they are used.

Nothing else differs. The two give bit-identical values. Both were compiled with the same compiler build and measured
on the same book; the higher-level version retires 1.8% more instructions per projection.

## 1. Three cells side by side

### A policy attribute: `premium_pp`

In the released model every attribute has its own `Data` vector cell, built from `Data.model_point_numbers` (27 code lines shared by 18 numeric attributes). In the higher-level version the attribute is read from the policy's row; `model_point_numbers` stays, as a check run when the inputs are loaded.

Released model, 5 code lines:

```python
# Projection.premium_pp
def premium_pp():
    return float(data.premium()[idx])
# Data.premium
def premium():
    values = model_point_numbers()["premium"]
    return values.to_numpy(dtype="float64")
```

Higher-level version, 2 code lines:

```python
# Projection.premium_pp
def premium_pp():
    return float(model_point()["premium"])
```

### A table read keyed by the programme's number: `wd_scheduled_pp` and its `Data` cells

The numbering cell `Data.wd_schedule_number` is the same in both versions. The higher-level version puts each policy's number in a column of the model point table (`Data.model_points`, below) and keys the withdrawal table by the same numbers.

Released model, 27 code lines:

```python
# Projection.wd_scheduled_pp
def wd_scheduled_pp(t):
    if not is_active(t):
        return 0.0
    m = duration_mth(t)
    if m > data.wd_last_mth():
        return 0.0
    return float(data.wd_amount_array()[wd_schedule_number(), m])
# Projection.wd_schedule_number
def wd_schedule_number():
    return int(data.wd_schedule_number()[idx])
# Data.wd_schedule_count
def wd_schedule_count():
    return int(wd_schedules().index.get_level_values("wd_schedule_id").nunique())
# Data.wd_last_mth
def wd_last_mth():
    months = wd_schedules().index.get_level_values("t")
    return min(max(int(months.max()), 0), read_last_mth)
# Data.wd_amount_array
def wd_amount_array():
    last = wd_last_mth()
    out = np.zeros((wd_schedule_count() + 1, last + 1))
    out[0, :] = np.nan
    s = 0
    for _, rows in wd_schedules().groupby(level="wd_schedule_id"):
        s += 1
        months = rows.index.get_level_values("t").tolist()
        amounts = rows["wd_amount"].tolist()
        for j in range(len(months)):
            if 0 <= months[j] <= last:
                out[s, months[j]] = amounts[j]
    return out
```

Higher-level version, 13 code lines:

```python
# Projection.wd_scheduled_pp
def wd_scheduled_pp(t):
    if not is_active(t):
        return 0.0
    table = data.wd_schedules_by_number()
    key = (wd_schedule_number(), duration_mth(t))
    return float(table.loc[key, "wd_amount"]) if key in table.index else 0.0
# Projection.wd_schedule_number
def wd_schedule_number():
    return int(model_point()["wd_schedule_number"])
# Data.wd_schedules_by_number
def wd_schedules_by_number():
    number = {}
    for key, _ in wd_schedules().groupby(level="wd_schedule_id"):
        number[key] = len(number) + 1
    return wd_schedules().rename(index=number, level="wd_schedule_id")
```

### A table read keyed by age: `mort_rate_at` and its `Data` cells

The numbering of the sexes, `Data.mort_schedule`, is the same in both versions.

Released model, 32 code lines:

```python
# Projection.mort_rate_at
def mort_rate_at(a):
    s = mort_schedule()
    if a < data.mort_age_firsts()[s] or a > data.mort_age_lasts()[s]:
        raise ValueError(f"point_id {point_id()}: the mortality table gives no rate at "
                         f"attained age {a}")
    return float(data.mort_table_array()[s, a])
# Data.mort_schedule_count
def mort_schedule_count():
    return int(mort_rates().index.get_level_values("sex").nunique())
# Data.mort_age_firsts
def mort_age_firsts():
    out = np.zeros(mort_schedule_count() + 1, dtype="int64")
    s = 0
    for _, rows in mort_rates().groupby(level="sex"):
        s += 1
        out[s] = int(rows.index.get_level_values("age").min())
    return out
# Data.mort_age_lasts
def mort_age_lasts():
    out = np.zeros(mort_schedule_count() + 1, dtype="int64")
    s = 0
    for _, rows in mort_rates().groupby(level="sex"):
        s += 1
        out[s] = int(rows.index.get_level_values("age").max())
    return out
# Data.mort_table_array
def mort_table_array():
    rates = mort_rates()
    last = int(rates.index.get_level_values("age").max())
    out = np.full((mort_schedule_count() + 1, last + 1), np.nan)
    s = 0
    for _, rows in rates.groupby(level="sex"):
        s += 1
        ages = rows.index.get_level_values("age").to_numpy(dtype="int64")
        out[s, ages] = rows["mort_rate"].to_numpy(dtype="float64")
    return out
```

Higher-level version, 7 code lines:

```python
# Projection.mort_rate_at
def mort_rate_at(a):
    return float(data.mort_rates_by_number().loc[(a, mort_schedule()), "mort_rate"])
# Data.mort_rates_by_number
def mort_rates_by_number():
    number = {}
    for key, _ in mort_rates().groupby(level="sex"):
        number[key] = len(number) + 1
    return mort_rates().rename(index=number, level="sex")
```

The model point table the higher-level version reads (one `Data` cell; the three numbering cells are the released
model's, unchanged):

```python
def model_points():
    model_point_numbers()
    point_id()
    table = model_point_table().copy()
    table["scenario_number"] = scenario_number()
    table["wd_schedule_number"] = wd_schedule_number()
    table["mort_schedule"] = mort_schedule()
    return table
```

## 2. How much simpler

Code lines are lines that are not blank, not comments and not inside a docstring; a cell is a top-level function of a
space.

| | `Data` | `Projection` |
|---|---|---|
| released model | 706 code lines, 75 cells | 798 code lines, 160 cells |
| higher-level version | **506 code lines (−200), 27 cells** (22 identical to the released model, 5 new) | **791 code lines (−7), 161 cells** (110 identical, 49 changed, 2 new, 1 removed) |

By construct:

| construct raised | `Data` | `Projection` |
|---|---|---|
| projection keyed by `point_id`; attributes read from the row; per-policy numbers as model-point columns | −106 lines: 37 vector cells (114 lines) removed, `model_points` (8 lines) added | 44 cells changed (37 attributes, 3 number cells, the row, 3 refusal messages), `point_id()` removed; −2 lines |
| padded arrays, extents and bounds replaced by table reads | −94 lines: 16 array, count and extent cells and one size constant (111 lines) removed, 4 re-keyed tables (17 lines) added | 7 cells changed, 2 added (`scenario_table`, `mva_factor_at`); −3 lines |
| tuples split by hand restored (`lo, hi = ...`, `cr, mr = ...`) | – | 2 cells; −2 lines |
| hand loops in place of `sum`/`all`/`any` | none in this model | – |
| sample run for the compiler | 54 lines → 28 (one part removed, see section 6) | |
| cache-size specification | unchanged | |

The released model replaces each text identifier (scenario, withdrawal programme, sex, surrender charge schedule) by a
number. The higher-level version keeps that numbering and applies it in the same two places, the lookup table and the
model point, with tables in place of arrays:

| identifier | higher-level version | released model cells it replaces |
|---|---|---|
| scenario | `rate_scenario_by_number`, 5 lines | `scenario_count`, `scenario_first_mths`, `scenario_last_mth`, `mva_ref_yield_array`, `market_rate_array`, 38 lines |
| withdrawal programme | `wd_schedules_by_number`, 5 lines | `wd_schedule_count`, `wd_last_mth`, `wd_amount_array`, 18 lines |
| sex | `mort_rates_by_number`, 5 lines | `mort_schedule_count`, `mort_age_firsts`, `mort_age_lasts`, `mort_table_array`, 26 lines |
| surrender charge schedule | `surr_charge_scales_by_number`, 2 lines | `surr_charge_last_years`, `surr_charge_array`, 15 lines |
| none (read by age or year) | – | `surr_charge_age_cap_array`, 6 lines; `mva_factor_array`, 7 lines |
| per-policy numbers | 3 lines in `model_points` | (part of the 37 vector cells) |

Each re-keyed table is the released model's numbering lines followed by one line,
`return table.rename(index=number, level="...")`; the surrender charge schedules use the released model's own codes,
`rename(index={"initial": 1, "renewal": 2}, level="schedule")`.

## 3. Performance

| text | compiler | instructions per projection | ratio | loop time per projection | peak memory | trace / build |
|---|---|---:|---:|---:|---:|---:|
| released model | SEC pull request compiler, `eb7fcc4` | 2,338,466 | 1 | 142 µs | 123.8 MiB | 37 s / 91 s |
| released model | extended compiler, `59e8036` | 2,338,308 | 1.000 | 152 µs | 122.4 MiB | 57 s / 116 s |
| higher-level version | extended compiler, `59e8036` | **2,380,976** | **1.018** | 138 µs | 102.7 MiB | 65 s / 101 s |

These are cloud diagnostics, not acceptance timings. Pins: modelx-cython fork `alexeybaran/modelx-cython` commit
`59e8036531bc870cb4cc61c45a66ac11df06ccd8` with modelx fork commit `f83a55a0ca3b7f15896184234f2b8fd06a1da215`; the SEC
pull request compiler `eb7fcc41fcf07e94938d06e9433dc0bc42b3e4df` with modelx `fec516d`. Machine: a 4-core Intel Xeon
at 2.30 GHz cloud container, 16 GB, free-threaded CPython 3.14.6 with the GIL off, Cython 3.3.1, pandas 3.1.1, numpy
2.5.4, every C file compiled at `-O3`.

Method: the 14 committed policies of `model_point_table_sec.csv`, in table order, projected 15 times (210 projections);
each projection creates the policy's item, reads one cell that sums `net_cf(t)` over the policy's frame, and deletes
the item. Instructions are counted with callgrind only inside that loop, on a second pass after a warm one; repeated
counts of one build agree within 0.001%. Loop time is the best of five timed passes in one session; it varied by up to about 10%
between sessions, so only the instruction counts should be compared closely. Peak memory is the process's maximum
resident size over one pass. Trace and build are the compiler's two steps.

Checks: the higher-level version gives the released model's values bit for bit in modelx (626,259 values: every cell
the three reports reach, on all 14 policies), and compiled it gives modelx's values on all 210 projections; its three
reports compiled equal the released model's. The compiler leaves no per-step read on pandas and no dictionary cache on
the projection path, and no pandas function runs during the measured loop.

Where the 1.8% comes from: a `.loc` read by key costs more than the released model's direct array index (about +66,000
instructions per projection, net of the extent and clamp cells it no longer calls), and restoring
`cr, mr = credit_rate(t), market_rate(t)` stops the compiler reusing a computed power in `lapse_dyn_market` (+21,000).
Reading attributes from the row instead of `Data` vectors saves 45,000.

## 4. Kept exactly as in the released model

- The integer constants that stand for labels (`BEF_NB`, `DEATH`, `ALL`, `MVA_REF_YIELD`, `INITIAL`, `NONE`, ...) and
  every cell that passes or compares them.
- The numbering of identifiers: `Data.scenario_number`, `Data.wd_schedule_number`, `Data.mort_schedule`, unchanged,
  and the per-policy number cells (now reading the policy's number from its row).
- The inlined formulas that replaced cells keyed by floating-point values (the geometric market value adjustment
  factor, the capped adjustment on a base), and the helper cell for whole years of the adjustment term.
- The order of evaluation where operands are bound to names before `min` and `max`.
- The actuarial logic, and every refusal about the inputs or the contract: the issue-age bounds, the checks of every
  input table, the check that every numeric model point column holds numbers and that every point label is a whole
  number (both now run when the model point table is loaded), the guards against division by zero.

## 5. Guards that existed only for the arrays, and what happens instead

| released model | higher-level version | input refused earlier? |
|---|---|---|
| `scenario_rate` raises when `t` is before the scenario's first month | removed; `index.asof` below the first key gives `KeyError` | yes: loading refuses a policy whose scenario sets no level by its first month on the books, and no cell reads an earlier month |
| `scenario_rate` clamps `t` to the last month the array holds | removed; `index.asof` reads the last level after the last key | not a refusal |
| `wd_scheduled_pp` returns 0 past the array's last month | `key in table.index`, else 0 | not a refusal |
| `surr_charge_rate` returns 0 outside the schedule's years | `key not in table.index` returns 0 | not a refusal |
| `mort_rate_at` raises outside the table's ages for the sex | removed; `.loc` raises `KeyError` | partly: loading checks the age in the first month, and `proj_len` checks age 99 (below) |
| `Data.read_last_mth`, the arrays' width | removed | – |
| `proj_len` refuses a policy whose mortality table stops before age 99, reading the table's last age from an extent array | kept, written as `(maturity_age - 1, mort_schedule()) not in data.mort_rates_by_number().index` | this is the check |

## 6. Limits and open points

- **The sample run.** The compiler types each cell from a sample run. The released model's sample also runs a second
  copy of the model on a one-policy table whose labels are blank or numeric, so that the label accessors (`sex()`,
  `mva_family()`, ...) compile as Python objects. On the higher-level text that second table makes the compiler leave
  every `model_point()["x"]` read on pandas, because a column then has different types in the two traced tables
  (+0.7 million instructions per projection). The higher-level version's sample omits it. So its label accessors are
  typed from the committed policies' text, and a book whose `sex`, `scenario_id` or `wd_schedule_id` is a number, or
  whose free labels are blank, is not read by the compiled model as modelx reads it. The released model handles that
  book.
- **Row selection by position.** The compiler reads `model_point()["x"]` natively when the row is selected with
  `.loc[point_id]`, not with `.iloc[idx]`: with the released model's `.iloc` row the same reads stay on pandas
  (+0.7 million instructions per projection). This is why the higher-level version is keyed by `point_id`.
- **Re-keying spelling.** Keying a lookup table by the numbers uses one `.rename(index=number, level=...)` line per
  table; the spelling is open to review.
- **Trace time.** The higher-level version takes longer to trace (65 s against 57 s for the released model on the same
  compiler, 37 s on the SEC pull request compiler); build times are similar.
- **Scope.** One model, the 14 committed policies; books beyond them were not tested. The released model declares no
  collect route, so only the per-policy route was measured. Wall times are single-machine cloud diagnostics.
