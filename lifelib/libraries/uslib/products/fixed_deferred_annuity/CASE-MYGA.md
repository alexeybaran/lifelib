# MYGA in force: the released low-level model and the same model in higher-level syntax

`MYGA_US_SEC` is fast because it was rewritten for the compiler: every policy attribute is copied into a `Data`
vector read by row position, and every lookup table is rebuilt in `Data` as a padded NumPy array with its extents
and bounds. Its notes record why (`model-sec.md`, *What compiling changed, and why*): compiled as it stood before that step, the model ran at about the speed of its
export (314 ms a point against 341), because the typed cells still called pandas.

**The proposal:** a compiler that makes those pandas reads fast, so the rewrite is not needed. This page shows the
result on this one model. The **higher-level version** is the released model with only that syntax raised:

- the projection is keyed by `point_id`, and an attribute is read from the policy's row, `model_point()["x"]`;
- a table is read where it is used, with `.loc`, `in index` and `index.asof`.

Everything else is the released model, unchanged: its integer codes for labels, its numbering of identifiers, its
formulas and its checks of the inputs.

| | Released model | Higher-level version |
|---|---:|---:|
| `Data` | 706 code lines, 75 cells | **506 code lines, 27 cells** |
| `Projection` | 798 code lines, 160 cells | 791 code lines, 161 cells |
| Values | — | identical, bit for bit |
| Instructions per projection, compiled | 2,338,466 | 2,380,976 (**+1.8%**) |
| Loop time per projection, compiled | 149.8 µs | 137.5 µs: no measurable difference (section 3) |
| Peak memory, 14 committed policies | 96.4 MiB | 97.9 MiB |
| Peak memory, a book of 20,000 policies | 112.9–114.5 MiB | 136.6–136.8 MiB |

Measured on a cloud machine, on the model's 14 committed policies and on a book of 20,000 policies made by repeating
them (section 3). Wall time at one and four workers on a reference machine is still to be measured (section 6).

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

Higher-level version, 2 code lines. Both versions read the row through `Projection.model_point` (2 code lines:
`.iloc[idx]` in the released model, `.loc[point_id]` in the higher-level version); in the higher-level version the row
comes from `Data.model_points` (8 code lines, below), shared by every cell that reads the row.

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
| higher-level version | **506 code lines (−200), 27 cells** (22 identical to the released model, 5 new) | **791 code lines (−7), 161 cells** (110 identical, 49 changed, 2 new, 1 removed) |

`Projection` is almost the same size because the formulas are the released model's: the saving is in `Data`, which
no longer holds a second copy of the inputs. What changes in `Projection` is what a line says: 37 attribute cells read
the policy's row by column name instead of a `Data` vector by position, and each table read names the table and the
key instead of an array and an offset. In all, 50 `Projection` cells read the policy's row (10 in the released model),
8 read a table by key (the row itself and seven lookups) and `proj_len` checks that a key is in a table; no cell reads
a `Data` vector or array by position (48 in the released model).

By construct:

| construct raised | `Data` | `Projection` |
|---|---|---|
| projection keyed by `point_id`; attributes read from the row; per-policy numbers as model-point columns | −106 lines: 37 vector cells (114 lines) removed, `model_points` (8 lines) added | 44 cells changed (37 attributes, 3 number cells, the row, 3 refusal messages), `point_id()` removed; −2 lines |
| padded arrays, extents and bounds replaced by table reads | −94 lines: 16 array, count and extent cells and one size constant (111 lines) removed, 4 re-keyed tables (17 lines) added | 7 cells changed, 2 added (`scenario_table`, `mva_factor_at`); −3 lines |
| tuples split by hand restored (`lo, hi = ...`, `cr, mr = ...`) | – | 2 cells; −2 lines |
| hand loops in place of `sum`/`all`/`any` | none in this model | – |
| sample run for the compiler (28 lines) | the model run on its 14 committed policies | |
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
| released model | compiler with the open fast-SEC change | 2,338,466 | 1 | 149.8 µs (142.3–156.0) | 96.4 MiB | 37 s / 91 s |
| released model | proposed compiler | 2,338,308 | 1.000 | 152.1 µs (147.1–207.7) | 97.4 MiB | 57 s / 116 s |
| higher-level version | proposed compiler | **2,380,976** | **1.018** | 137.5 µs (132.9–246.4) | 97.9 MiB | 65 s / 101 s |

Loop time is the median of seven rounds, with the range in brackets. The three ranges overlap: there is no measurable
difference in loop time between the three. The instruction counts are the comparison to read.

These are single-machine cloud diagnostics; pins and machine are in the appendix.

Method: the compiler types each cell from a sample run, which projects the 14 committed policies and calls their
reports, their two checks and the cells only a reader asks for. Measured: the 14 committed policies of `model_point_table_sec.csv`, in table order, projected 15 times (210 projections);
each projection creates the policy's item, reads one cell that sums `net_cf(t)` over the policy's frame, and deletes
the item. Instructions are counted with callgrind only inside that loop, on a second pass after a warm one; repeated
counts of one build agree within 0.001%. Loop time was measured in one session, the three builds alternating for
seven rounds; each round starts a fresh process per build, runs a warm pass and then times one pass of the 210
projections, and every timed pass gave modelx's values. Peak memory is the process's maximum
resident size over one pass of the 210 projections, measured by the same driver for all three builds. Trace and build are the compiler's two steps.

Checks: the higher-level version gives the released model's values bit for bit in modelx (626,259 values: every cell
the three reports reach, on all 14 policies), and compiled it gives modelx's values on all 210 projections; its three
reports compiled equal the released model's. The compiler leaves no per-step read on pandas and no dictionary cache on
the projection path, and no pandas function runs during the measured loop.

Where the 1.8% comes from: a `.loc` read by key costs more than the released model's direct array index (about +66,000
instructions per projection, net of the extent and clamp cells it no longer calls), and restoring
`cr, mr = credit_rate(t), market_rate(t)` stops the compiler reusing a computed power in `lapse_dyn_market` (+21,000).
Reading attributes from the row instead of `Data` vectors saves 45,000.

### A larger book

The 14 committed policies repeated to 20,000 (`point_id` 1 to 20,000, each row a copy of a committed policy, in
turn), with the same tables. Each build first projects the 14 committed policies once (tables read and prepared),
then makes one pass over the 20,000. Every value of that pass equals modelx's value for the committed policy it
copies, in every run. Instructions: one pass under callgrind. Loop time: seven rounds in one session, the three
builds alternating, a fresh process per build per round; median and range. Peak memory: the process's maximum
resident size, range over the seven rounds.

| text | compiler | instructions per projection | ratio | loop time per projection | peak memory |
|---|---|---:|---:|---:|---:|
| released model | compiler with the open fast-SEC change | 2,339,425 | 1 | 150.3 µs (146.5–156.6) | 112.9–114.5 MiB |
| released model | proposed compiler | 2,339,323 | 1.000 | 150.4 µs (147.4–159.5) | 122.7–123.3 MiB |
| higher-level version | proposed compiler | **2,380,119** | **1.017** | 134.6 µs (129.7–147.8) | 136.6–136.8 MiB |

Instructions per projection are within 0.05% of the 14-policy figures for each build. The loop-time ranges overlap:
no measurable difference. Peak memory grows with the book, and faster in the higher-level version: on 20,000
policies it peaks about 23 MiB above the released model on the fast-SEC compiler and about 14 MiB above it on the
proposed compiler.

### Memory and book size

Peak resident size of one process that loads the build, calls each `Data` cell, projects the 14 committed policies
and then makes one pass over the book (every value checked), and the growth per policy from 5,000 to 50,000:

| text | compiler | 5,000 policies | 20,000 | 50,000 | per policy |
|---|---|---:|---:|---:|---:|
| released model | compiler with the open fast-SEC change | 100.5 MiB | 113.1 MiB | 139.8 MiB | 0.90 KiB |
| released model | proposed compiler | 104.6 MiB | 126.9 MiB | 171.4 MiB | 1.52 KiB |
| higher-level version | proposed compiler | 108.5 MiB | 140.7 MiB | 205.2 MiB | 2.20 KiB |

What each build keeps alive at 50,000 policies (bytes allocated and not freed, counted with `tracemalloc`, MiB):

| held by | released model, fast-SEC compiler | released model, proposed compiler | higher-level version, proposed compiler |
|---|---:|---:|---:|
| `Data.model_point_table` | 17.3 | 35.2 | 35.2 |
| `Data.model_point_numbers` | 6.9 | 17.9 | 17.9 |
| `Data.model_points` | – | – | 34.0 |
| the released model's 37 attribute vectors | about 14 | about 14 | – |
| the first projection and the pass over the book | 5.0 | 5.0 | 5.0 |

The proposed compiler keeps, beside each table cell's pandas frame, a copy of it prepared for compiled reads, made
when the cell returns; that is the difference between the first two columns, and it covers frames that only `Data`'s
own formulas read. The higher-level version's own addition is `Data.model_points`: a copy of the model point table
with three columns added (about 16 MiB at 50,000 policies) and its prepared copy (about 17 MiB), in place of the 37
attribute vectors. Items released after their projection hold little: the pass adds the same 0.9 MiB at 20,000
policies and 2.3 MiB at 50,000 in all three builds.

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

- **Row selection by position.** The compiler reads `model_point()["x"]` natively when the row is selected with
  `.loc[point_id]`, not with `.iloc[idx]`: with the released model's `.iloc` row the same reads stay on pandas
  (+0.7 million instructions per projection). This is why the higher-level version is keyed by `point_id`.
- **Re-keying spelling.** Keying a lookup table by the numbers uses one `.rename(index=number, level=...)` line per
  table; the spelling is open to review.
- **Trace time.** The higher-level version takes longer to trace (65 s against 57 s for the released model on the same
  compiler, 37 s on the compiler with the fast-SEC change); build times are similar.
- **Scope.** One model: the 14 committed policies, and a book of 20,000 that repeats them (no policy outside the
  committed 14 was tested). The released model declares no collect route, so only the per-policy route was measured.
  Wall times are single-machine cloud diagnostics.
- **Peak memory on larger books.** The higher-level version grows by 2.20 KiB per policy against 0.90 KiB for the
  released model on the fast-SEC compiler (section 3): its copy of the model point table in `Data.model_points`, and
  the proposed compiler's prepared copy of every table cell.
- **Not yet measured.** Wall time at four workers; any measurement on the owner's or a reference machine.

## Appendix: reproduction

Released model: lifelib-products commit `d9788b0c5b92bf7859bcd610518b3a34cd143120`. Higher-level version: the folder
`MYGA_US_SECH` beside this page, committed in `cd61dd6` and unchanged since. The code blocks in section 1 are the
committed text of those two commits with docstrings left out; the `# Space.cell` line above each cell is added.
Larger book: `model_point_table_sec.csv` with its 14 rows repeated in order to 20,000, `point_id` renumbered 1 to
20,000 (and `policy_id` with it), every other column and every other input file unchanged.
Compilers: modelx-cython fork `alexeybaran/modelx-cython` commit
`59e8036531bc870cb4cc61c45a66ac11df06ccd8` with modelx fork commit `f83a55a0ca3b7f15896184234f2b8fd06a1da215`; the compiler with the
fast-SEC change `eb7fcc41fcf07e94938d06e9433dc0bc42b3e4df` with modelx `fec516d`. Machine: a 4-core Intel Xeon
at 2.30 GHz cloud container, 16 GB, free-threaded CPython 3.14.6 with the GIL off, Cython 3.3.1, pandas 3.1.1, numpy
2.5.4, every C file compiled at `-O3`.


