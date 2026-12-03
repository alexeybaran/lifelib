# MYGA in force: the released low-level model and the same model in higher-level syntax

`MYGA_US_SEC` is fast because it was rewritten for the compiler: every policy attribute is copied into a `Data`
vector read by row position, and every lookup table is rebuilt in `Data` as a padded NumPy array with its extents
and bounds. Its notes record why (`model-sec.md`, *What compiling changed, and why*): compiled before that rewrite,
the model ran no faster than its export, 314 ms a point against 341, because the typed cells still called pandas.
Those figures are the model runner's, `run_sec.py`, per point, building each point's frame of results; on that measure
the released model compiled takes 1.47 ms a point. The loop times on this page time one cell, without the frame.

Today the released model compiles fast only with an open pull request to modelx-cython, here **the fast-SEC change**
(`eb7fcc4`). **The proposal:** a compiler that also makes the pandas reads fast, so the rewrite is not needed. The
**proposed compiler** (`77d9b4d`) is the fast-SEC change, the open Collect pull request built on it, and the syntax
extension. This page shows the result on this one model. The **higher-level version** is the released model with
only that syntax raised:

- the projection is keyed by the policy's label: `Projection[i]` was the row position (0-based `idx`), it is now
  `Projection[point_id]`, and the `point_id()` cell is removed;
- an attribute is read from the policy's row, `model_point()["x"]`; the 14 text decodes, the `is_*` cells, compare
  the row's text in `Projection` (e.g. `model_point()["mva_cap_rule"] == "none"`), once per policy and never per
  step, where the released model read 0/1 vectors that `Data` decoded;
- a table is read where it is used, with `.loc`, `in index` and `index.asof`.

Everything else is the released model, unchanged: its integer codes for timings, kinds, scenario columns and
surrender schedules, its numbering of identifiers, its formulas and its checks of the inputs.

| | Released model | Higher-level version |
|---|---:|---:|
| `Data` | 706 code lines, 75 cells | **506 code lines, 27 cells** |
| `Projection` | 798 code lines, 160 cells | 793 code lines, 161 cells |
| Values | — | identical, bit for bit |
| Instructions per projection, compiled | 2,338,451 | 2,360,083 (**+0.9%**) |

The two instruction columns are on different compilers: the released model on the compiler with the fast-SEC change,
the higher-level version on the proposed compiler (the released model there: 2,339,610). Loop times were
also taken; they make no timing claim (section 3). Measured on a cloud machine, on the model's 14 committed policies
and on a book of 20,000 policies made by repeating them. Threaded wall time is not part of this comparison
(section 6).

## 1. Three cells side by side

### A policy attribute: `premium_pp`

In the released model every attribute has its own `Data` vector cell, built from `Data.model_point_numbers` (27 code lines shared by 18 numeric attributes). In the higher-level version the attribute is read from the policy's row; `model_point_numbers` stays, as a check run when the inputs are loaded.

Released model, 5 code lines:

```python
# Projection.premium_pp
def premium_pp():
    return float(data.premium()[idx])                                # noqa: F821
# Data.premium
def premium():
    values = model_point_numbers()["premium"]
    return values.to_numpy(dtype="float64")
```

Higher-level version, 2 code lines. It reads the row through `Projection.model_point` (2 code lines,
`data.model_points().loc[point_id]`), which comes from `Data.model_points` (8 code lines, below); both are shared by
every cell that reads the row.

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
    if m > data.wd_last_mth():                                       # noqa: F821
        return 0.0
    return float(data.wd_amount_array()[wd_schedule_number(), m])    # noqa: F821
# Projection.wd_schedule_number
def wd_schedule_number():
    return int(data.wd_schedule_number()[idx])                       # noqa: F821
# Data.wd_schedule_count
def wd_schedule_count():
    return int(wd_schedules().index.get_level_values("wd_schedule_id").nunique())
# Data.wd_last_mth
def wd_last_mth():
    months = wd_schedules().index.get_level_values("t")
    return min(max(int(months.max()), 0), read_last_mth)             # noqa: F821
# Data.wd_amount_array
def wd_amount_array():
    last = wd_last_mth()
    out = np.zeros((wd_schedule_count() + 1, last + 1))              # noqa: F821
    out[0, :] = np.nan                                               # noqa: F821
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

Higher-level version, 14 code lines (13 below, and the line of `Data.model_points` that puts the policy's number in its row):

```python
# Projection.wd_scheduled_pp
def wd_scheduled_pp(t):
    if not is_active(t):
        return 0.0
    table = data.wd_schedules_by_number()                            # noqa: F821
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
    if a < data.mort_age_firsts()[s] or a > data.mort_age_lasts()[s]:  # noqa: F821
        raise ValueError(f"point_id {point_id()}: the mortality table gives no rate at "
                         f"attained age {a}")
    return float(data.mort_table_array()[s, a])                      # noqa: F821
# Data.mort_schedule_count
def mort_schedule_count():
    return int(mort_rates().index.get_level_values("sex").nunique())
# Data.mort_age_firsts
def mort_age_firsts():
    out = np.zeros(mort_schedule_count() + 1, dtype="int64")         # noqa: F821
    s = 0
    for _, rows in mort_rates().groupby(level="sex"):
        s += 1
        out[s] = int(rows.index.get_level_values("age").min())
    return out
# Data.mort_age_lasts
def mort_age_lasts():
    out = np.zeros(mort_schedule_count() + 1, dtype="int64")         # noqa: F821
    s = 0
    for _, rows in mort_rates().groupby(level="sex"):
        s += 1
        out[s] = int(rows.index.get_level_values("age").max())
    return out
# Data.mort_table_array
def mort_table_array():
    rates = mort_rates()
    last = int(rates.index.get_level_values("age").max())
    out = np.full((mort_schedule_count() + 1, last + 1), np.nan)     # noqa: F821
    s = 0
    for _, rows in rates.groupby(level="sex"):
        s += 1
        ages = rows.index.get_level_values("age").to_numpy(dtype="int64")
        out[s, ages] = rows["mort_rate"].to_numpy(dtype="float64")
    return out
```

Higher-level version, 8 code lines (7 below, and the line of `Data.model_points` that puts the policy's number in its row):

```python
# Projection.mort_rate_at
def mort_rate_at(a):
    return float(data.mort_rates_by_number().loc[(a, mort_schedule()), "mort_rate"])  # noqa: F821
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

The first two lines run the released model's own input checks when the table is loaded (every numeric column holds
numbers; every point label is a whole number); their results are not used here.

## 2. How much simpler

Code lines are lines that are not blank, not comments and not inside a docstring; a cell is a top-level function of a
space.

| | `Data` | `Projection` |
|---|---|---|
| released model | 706 code lines, 75 cells | 798 code lines, 160 cells |
| higher-level version | **506 code lines (−200), 27 cells** (22 identical to the released model, 5 new) | **793 code lines (−5), 161 cells** (111 identical, 48 changed, 2 new, 1 removed) |

`Projection` is almost the same size because the formulas are the released model's: the saving is in `Data`, which
no longer holds a second copy of the inputs. What changes in `Projection` is what a line says: 37 attribute cells read
the policy's row by column name instead of a `Data` vector by position (14 of them the text decodes, now comparing the
row's text once per policy), and each table read names the table and the key instead of an array and an offset. In all, 50 `Projection` cells read the policy's row (10 in the released model),
8 read a table by key (the row itself and seven lookups) and `proj_len` checks that a key is in a table; no cell reads
a `Data` vector or array by position (48 in the released model).

By construct:

| construct raised | `Data` | `Projection` |
|---|---|---|
| projection keyed by `point_id`; attributes read from the row; per-policy numbers as model-point columns | −106 lines: 37 vector cells (114 lines) removed, `model_points` (8 lines) added | 44 cells changed (37 attributes, 3 number cells, the row, 3 refusal messages), `point_id()` removed; −2 lines |
| padded arrays, extents and bounds replaced by table reads | −94 lines: 16 array, count and extent cells and one size constant (111 lines) removed, 4 re-keyed tables (17 lines) added | 7 cells changed, 2 added (`scenario_table`, `mva_factor_at`); −3 lines |
| hand loops in place of `sum`/`all`/`any` | none in this model | – |
| sample run that types each cell for the compiler | `sample_sech.py`, 28 code lines against the released model's 54: the same calls on the 14 committed policies, keyed by `point_id`, without the released sample's second run of the export on a copy of the table with blank and numeric labels | |
| cache-size specification | unchanged | |

A cell may appear in two rows.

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

| text | compiler | instructions per projection | ratio | trace / build |
|---|---|---:|---:|---:|
| released model | compiler with the fast-SEC change, `eb7fcc4` | 2,338,451 | 1 | 34 s / 88 s |
| released model | proposed compiler, `77d9b4d` | 2,339,610 | 1.000 | 48 s / 112 s |
| higher-level version | proposed compiler, `77d9b4d` | **2,360,083** | **1.009** | 54 s / 101 s |

These are single-machine cloud diagnostics; pins and machine are in the appendix. *Trace* is the compiler's first
step, running the sample to type each cell; *build* is compiling the generated C.

Method: the 14 committed policies of `model_point_table_sec.csv`, in table order, projected 15 times (210
projections), on the *per-policy route*: each projection creates the policy's item, reads one cell that sums
`net_cf(t)` over the policy's frame, and deletes the item. (modelx's other route, *collect*, evaluates many items
in one call; the released model declares none.) Instructions are counted with callgrind only inside that loop, on a
second pass after a warm one. Counts of one build vary between processes by up to 0.07%; each figure is the count
two runs gave exactly.

Loop time was measured earlier, before the two tuple cells were reverted (higher-level text `cd61dd6`; the proposed
compiler at `59e8036`, whose generated code for both texts is byte-identical to `77d9b4d`'s): seven alternating
rounds in one session, median (range) per projection, released model 149.8 µs (142.3–156.0) on the fast-SEC
compiler and 152.1 µs (147.1–207.7) on the proposed one, higher-level version 137.5 µs (132.9–246.4). The
higher-level medians are lower, opposite to the instruction count; that is cloud noise, and no timing claim is made.

Checks: the higher-level version gives the released model's values bit for bit in modelx (626,259 values: every cell
the three reports reach, on all 14 policies), and compiled it gives modelx's values on all 210 projections. The
compiler leaves no per-step read on pandas and no dictionary cache on the projection path, and no pandas function
runs during the measured loop.

Where the 0.9% comes from: a `.loc` read by key costs more than the released model's direct array index (about
+65,500 instructions per projection, net of the extent and clamp cells it no longer calls), and reading attributes
from the row instead of `Data` vectors saves about 45,000.

### A larger book

The 14 committed policies repeated to 20,000; one pass per build under callgrind after the 14 once, every value equal
to modelx's for the policy it copies.

| text | compiler | instructions per projection | ratio |
|---|---|---:|---:|
| released model | compiler with the fast-SEC change | 2,339,425 | 1 |
| released model | proposed compiler | 2,339,323 | 1.000 |
| higher-level version | proposed compiler | **2,359,470** | **1.009** |

Within 0.05% of the 14-policy figures. Loop times on this book, measured on the earlier text like those above, again
put the higher-level version's median lower (134.6 µs against 150.3 and 150.4); no timing claim is made.

## 4. Kept exactly as in the released model

- The integer constants that stand for labels (`BEF_NB`, `DEATH`, `ALL`, `MVA_REF_YIELD`, `INITIAL`, `NONE`, ...) and
  every cell that passes or compares them.
- The numbering of identifiers: `Data.scenario_number`, `Data.wd_schedule_number`, `Data.mort_schedule`, unchanged,
  and the per-policy number cells (now reading the policy's number from its row).
- The inlined formulas that replaced cells keyed by floating-point values (the geometric market value adjustment
  factor, the capped adjustment on a base), and the helper cell for whole years of the adjustment term.
- The order of evaluation where operands are bound to names before `min` and `max`.
- The actuarial logic, and every refusal about the inputs or the contract except the two in section 5: the issue-age
  bounds, the checks of every input table, the check that every numeric model point column holds numbers and that
  every point label is a whole number (both now run when the model point table is loaded, in `Data.model_points`),
  the guards against division by zero.

## 5. Guards that existed only for the arrays, and what happens instead

| released model | higher-level version | input refused earlier? |
|---|---|---|
| `Projection[i]` is the row position (0-based `idx`); an `idx` past the table raises `IndexError` at its first read | `Projection[point_id]`, the policy's label, the `point_id()` cell removed; a label the table lacks raises `KeyError` at the first read of the row | not a refusal |
| `scenario_rate` raises a `ValueError` naming the policy and the month when `t` is before the scenario's first month | removed; `index.asof` below the first key gives a bare `KeyError` | yes: loading refuses a policy whose scenario sets no level by its first month on the books, and no cell reads an earlier month |
| `scenario_rate` clamps `t` to the last month the array holds | removed; `index.asof` reads the last level after the last key | not a refusal |
| `wd_scheduled_pp` returns 0 past the array's last month | `key in table.index`, else 0 | not a refusal |
| `surr_charge_rate` returns 0 outside the schedule's years | `key not in table.index` returns 0 | not a refusal |
| `mort_rate_at` raises a `ValueError` naming the policy and the age outside the table's ages for the sex | removed; `.loc` raises a bare `KeyError` | yes: loading checks the age in the policy's first month on the books and that each sex's ages run one row an age without a gap, and `proj_len` checks age 99 (below), so every age in cover has a row |
| `Data.read_last_mth`, the arrays' width | removed | – |
| `proj_len` refuses a policy whose mortality table stops before age 99, reading the table's last age from an extent array | kept, written as `(maturity_age - 1, mort_schedule()) not in data.mort_rates_by_number().index` | this is the check |

None of these error paths was run, compiled or in modelx: the committed policies do not reach them, and no input was
made to reach them.

## 6. Limits and open points

- **Row selection by position.** The compiler reads `model_point()["x"]` natively when the row is selected with
  `.loc[point_id]`, not with `.iloc[idx]`: with the released model's `.iloc` row the same reads stay on pandas
  (+0.7 million instructions per projection). This is why the higher-level version is keyed by `point_id`.
- **Re-keying spelling.** Keying a lookup table by the numbers uses one `.rename(index=number, level=...)` line per
  table; the spelling is open to review.
- **Trace time.** The higher-level version takes longer to trace (54 s against 48 s for the released model on the same
  compiler, 34 s on the compiler with the fast-SEC change); build times are similar.
- **Size of the compiler change.** The proposed compiler adds 12,609 non-test lines to modelx-cython on top of the
  Collect pull request (`0cb1cb7`), 12,472 of them Python and Cython; before the read recorder was removed
  (`59e8036`), 13,070.
- **Scope.** One model: the 14 committed policies, and a book of 20,000 that repeats them; only the per-policy route.
- **Threads.** Not measured: the per-policy route releases each item while others project, which modelx's export does not allow across threads.

## Appendix: reproduction

Released model: lifelib-products commit `d9788b0c5b92bf7859bcd610518b3a34cd143120`. Higher-level version:
`alexeybaran/lifelib`, branch `r5/myga-sec-readable`, folder
`lifelib/libraries/uslib/products/fixed_deferred_annuity/MYGA_US_SECH`, commit `74afc43` (`cd61dd6` with its
docstrings brought up to date and the two tuple cells reverted). The code blocks in section 1 are the committed text
with docstrings left out; the `# Space.cell` line above each cell is added.
Larger book: `model_point_table_sec.csv` with its 14 rows repeated in order to 20,000, `point_id` renumbered 1 to
20,000 (the copies' `policy_id` becomes `COPY-` and the number), every other column and every other input file
unchanged.
Compilers: the proposed compiler, modelx-cython fork `alexeybaran/modelx-cython` branch `r5/reads-no-recorder`, commit
`77d9b4d7bffbbb8a716094ba02bd4346331b737e`, with modelx fork commit `f83a55a0ca3b7f15896184234f2b8fd06a1da215`; the
compiler with the fast-SEC change `eb7fcc41fcf07e94938d06e9433dc0bc42b3e4df` with modelx `fec516d`. Machine: a 4-core Intel Xeon
at 2.30 GHz cloud container, 16 GB, free-threaded CPython 3.14.6 with the GIL off, Cython 3.3.1, pandas 3.1.1, numpy
2.5.4, every C file compiled at `-O3`.
The proposed compiler before its sample read recorder was removed, `59e8036531bc870cb4cc61c45a66ac11df06ccd8`,
generates byte-identical sources for both texts; `77d9b4d` builds both without warnings and passes the strict
table-read switch.


