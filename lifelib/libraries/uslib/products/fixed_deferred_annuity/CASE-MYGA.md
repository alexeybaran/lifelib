# MYGA in force: the released low-level model and the same model in higher-level syntax

`MYGA_US_SEC` is fast because it was rewritten for the compiler: every policy attribute is copied into a `Data`
vector read by row position, and every lookup table is rebuilt in `Data` as a padded NumPy array with its extents
and bounds. Its notes record why (`model-sec.md`, *What compiling changed, and why*): compiled before that rewrite,
the model ran no faster than its export, 314 ms a point against 341, because the typed cells still called pandas.
Those figures are the model runner's, `run_sec.py`, per point, building each point's frame of results; on that measure
the released model compiled takes 1.47 ms a point. The figures on this page count one cell, without the frame.

Today the released model compiles fast only with an open pull request to modelx-cython, here **the fast-SEC change**
(`eb7fcc4`). **The proposal:** a compiler that also makes the pandas reads fast, so the rewrite is not needed. The
**proposed compiler** (`e23959e`) is the fast-SEC change, the open Collect pull request built on it, and the syntax
extension. This page shows the result on this one model; `sech/CASE-ALL.md` shows it on all nineteen.

The **higher-level version**, `MYGA_US_SECH`, starts from the model's **SE text**, the tree before the compile step
(lifelib-products `4641cce`, the parent of the compile-step commit `d9788b0`), and changes it only as far as the
proposed compiler needs or as equality with the released model requires (the recipe is `sech/ADAPT-RECIPE.md`).
It keeps SE's syntax:

- the projection is keyed by the policy's label, `Projection[point_id]`, where the released model keys it by row
  position (0-based `idx`) and adds a `point_id()` cell;
- an attribute is read from the policy's row, `model_point()["x"]`; the 14 text decodes, the `is_*` cells, compare
  the row's text (e.g. `model_point()["mva_cap_rule"] == "none"`), once per policy and never per step, where the
  released model read 0/1 vectors that `Data` decoded;
- a table is read where it is used, with `.loc`, `in index` and `index.asof`;
- where the released model differs from SE only in spelling (operands bound to names before `min` and `max`, a
  helper cell for the whole years of the adjustment term), SE's spelling.

It takes from the released model its integer codes for timings, kinds, scenario columns and surrender schedules, its
numbering of identifiers, its inlined formulas for the cells SE keys by a float, and its refusals about the inputs,
with its messages (sections 4 and 5). One cell, `scenario_rate`, is written as the adjusted model `MYGA_US_S`
writes it, with the released column codes (section 3).

| | SE text | Released model | Higher-level version |
|---|---:|---:|---:|
| `Data` | 378 code lines, 17 cells | 706 code lines, 75 cells | **507 code lines, 27 cells** |
| `Projection` | 711 code lines, 157 cells | 798 code lines, 160 cells | 783 code lines, 159 cells |
| Values | | | identical to the released model's, bit for bit |
| Instructions per projection, compiled | | 2,340,005 | 2,470,637 (**+5.6%**) |

The two instruction columns are on different compilers: the released model on the compiler with the fast-SEC change,
the higher-level version on the proposed compiler. Measured on a cloud machine, on the model's 14 committed policies;
four workers on a book of 20,000 policies are in section 6.

## 1. Three cells side by side

### A policy attribute: `premium_pp`

In the released model every attribute has its own `Data` vector cell, built from `Data.model_point_numbers` (27 code lines shared by 18 numeric attributes). In the higher-level version the attribute is read from the policy's row; `model_point_numbers` is taken from the released model, as a check run when the inputs are loaded.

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

### A table read keyed by age: `mort_rate` and its `Data` cells

The numbering of the sexes, `Data.mort_schedule`, is the same in both versions. In the released model
`Projection.mort_rate(t)` (4 code lines) returns 0.0 in a month the policy is not in force and otherwise
`mort_rate_at(age(t))`, which refuses an age outside the table's ages for the policy's sex and reads a padded array.
The higher-level version has no `mort_rate_at`: `mort_rate` reads the re-keyed table directly, after the same
refusal, with the released message, written as a membership test.

Released model, 32 code lines (36 with `mort_rate`):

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

Higher-level version, 15 code lines with `mort_rate` (14 below, and the line of `Data.model_points` that puts the policy's number in its row):

```python
# Projection.mort_rate
def mort_rate(t):
    if not is_active(t):
        return 0.0
    a = age(t)
    key = (a, mort_schedule())
    if key not in data.mort_rates_by_number().index:                 # noqa: F821
        raise ValueError(f"point_id {point_id}: the mortality table gives no rate at "  # noqa: F821
                         f"attained age {a}")
    return float(data.mort_rates_by_number().loc[key, "mort_rate"])  # noqa: F821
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
# Data.model_points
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
space, and its lines include its `def`.

| | `Data` | `Projection` |
|---|---|---|
| SE text | 378 code lines, 17 cells | 711 code lines, 157 cells |
| released model | 706 code lines, 75 cells | 798 code lines, 160 cells |
| higher-level version | **507 code lines (−199), 27 cells** (21 identical to the released model, 1 changed, 5 new) | **783 code lines (−15), 159 cells** (102 identical, 55 changed, 2 new, 3 removed) |

Measured from the SE text, the compile step changed `Data` by +332/−4 lines and `Projection` by +234/−147; the
higher-level version changes them by +129/−0 and +158/−86, about half as many lines in all (373 against 717).

`Projection` is almost the same size because the formulas are the same: the saving is in `Data`, which no longer
holds a second copy of the inputs. What changes in `Projection` is what a line says: 37 attribute cells read the
policy's row by column name instead of a `Data` vector by position (14 of them the text decodes, comparing the row's
text once per policy), and each table read names the table and the key instead of an array and an offset. In all, 50
`Projection` cells read the policy's row (10 in the released model), 8 read a table by key (the row itself and seven
lookups) and `proj_len` checks that a key is in a table; no cell reads a `Data` vector or array by position (48 in
the released model).

By construct, against the released model:

| construct | `Data` | `Projection` |
|---|---|---|
| projection keyed by `point_id`; attributes read from the row; per-policy numbers as model-point columns | −106 lines: 37 vector cells (114 lines) removed, `model_points` (8 lines) added | 44 cells changed (37 attributes, 3 number cells, the row, 3 refusal messages), `point_id()` removed; −2 lines |
| padded arrays, extents and bounds replaced by table reads | −93 lines: 16 array, count and extent cells (110 lines) removed, 4 re-keyed tables (17 lines) added; the size constant `read_last_mth` kept, for the month clamp | 7 cells changed, 2 added (`scenario_table`, `mva_factor_at`), `mort_rate_at` removed; +3 lines |
| SE's spelling where the released model differs only in spelling | `model_point_table`: two local names as SE writes them; 0 lines | 7 cells changed (`credit_rate`, `wd_free_pp`, `surr_benefit_pp`, `claim_pp`, `lapse_dyn_market`, `claim_from_av_pp`, `mva_term`), `mva_term_years` removed; −16 lines |
| hand loops in place of `sum`/`all`/`any` | none in this model | – |
| sample run that types each cell for the compiler | `sample_sech.py`, 27 code lines against the released model's 54: the same calls on the 14 committed policies, keyed by `point_id` | |
| cache-size specification | unchanged | |

A cell may appear in two rows: the three refusal messages are in `proj_len`, `scenario_rate` and `mort_rate`, which
also read tables.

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

| text | compiler | instructions per projection | ratio |
|---|---|---:|---:|
| released model | compiler with the fast-SEC change, `eb7fcc4` | 2,340,005 | 1 |
| higher-level version | proposed compiler, `e23959e` | **2,470,637** | **1.056** |

These are single-machine cloud diagnostics; pins and machine are in the appendix.

Method: the 14 committed policies of `model_point_table_sec.csv`, in table order, projected 15 times (210
projections), on the *per-policy route*: each projection creates the policy's item, reads one cell that sums
`net_cf(t)` over the policy's frame, and deletes the item. (modelx's other route, *collect*, evaluates many items
in one call; the released model declares none.) Instructions are counted with callgrind only inside that loop, on a
second pass after a warm one; each figure is the mean of two concurrent counts (`sech/harness/sech.py ir`). The
higher-level version's two counts were equal; the released model's differed by less than 0.01%.

Checks: the higher-level version gives the released model's values bit for bit in modelx (620,476 of 620,476 values:
every value the released model caches when its sample runs, on all 14 policies, against the higher-level version's
value for the same cell and arguments; the two cells the text no longer has, `mort_rate_at` and `mva_term_years`,
are covered through their callers). Compiled, it gives modelx's values on all 14 policies. The build has no
translate warning, the strict table-read switch passes, and no pandas function runs during the measured loop.

Where the 5.6% comes from, each figure on the proposed compiler:

| `scenario_rate`, and the refusals | instructions per projection | ratio |
|---|---:|---:|
| as SE writes it: the column passed by its text name | 4,293,275 | 1.835 |
| as the adjusted model `MYGA_US_S` writes it (`alexeybaran/lifelib` `04d69dbb`): integer column codes, `sub.loc[sub.index.asof(t), col]` over a `scenario_table()` cell | 2,391,342 | 1.022 |
| with the released range refusals the domain rule takes (an age the mortality table lacks, a month before the scenario's first, the negative-age refusals in `Data`), `d293b10` | 2,457,830 | 1.050 |
| the first-month refusal with the released condition, a month before the later of the scenario's first and 0, `2acf32e` | 2,459,356 | 1.051 |
| and the released clamp: past `Data.read_last_mth`, `scenario_rate(data.read_last_mth, name)`: the text as committed, `1416ce3` | **2,470,637** | **1.056** |

The first higher-level text, `74afc43`, made from the released model rather than from SE, measured 2,360,083
instructions per projection (1.009) on the proposed compiler as it then stood (`77d9b4d`). It took neither the
membership test that now refuses an age in `mort_rate`, nor the first-month refusal and the month clamp in
`scenario_rate`: the domain rule (`sech/CASE-ALL.md`, section 2) takes all three.

### A larger book

Measured on the first text, `74afc43`, with the compilers then current (proposed `77d9b4d`, fast-SEC `eb7fcc4`),
and not re-measured on the current text. The 14 committed policies repeated to 20,000; one pass per build under
callgrind after the 14 once, every value equal to modelx's for the policy it copies.

| text | compiler | instructions per projection | ratio |
|---|---|---:|---:|
| released model | compiler with the fast-SEC change | 2,339,425 | 1 |
| released model | proposed compiler | 2,339,323 | 1.000 |
| higher-level version, `74afc43` | proposed compiler | 2,359,470 | 1.009 |

They were within 0.05% of that text's 14-policy figures.

## 4. Kept exactly as in the released model

- The integer constants that stand for labels (`BEF_NB`, `DEATH`, `ALL`, `MVA_REF_YIELD`, `INITIAL`, `NONE`, ...) and
  every cell that passes or compares them, where SE passes text.
- The numbering of identifiers: `Data.scenario_number`, `Data.wd_schedule_number`, `Data.mort_schedule`, unchanged,
  and the per-policy number cells (now reading the policy's number from its row).
- The inlined formulas that replaced cells keyed by floating-point values: the geometric market value adjustment
  factor in `mva_rate`, and the capped adjustment written out in `mva_pp` and `wd_mva_pp`, where SE called
  `mva_factor_geometric` and `mva_pp_on`.
- The order of evaluation. Where the released model binds operands to names before `min` and `max`, the text passes
  them straight, as SE writes them, which evaluates them in the same order.
- The actuarial logic, and every refusal about the inputs or the contract, with the released model's messages: the
  issue-age bounds and the check that the mortality table reaches age 99 (`proj_len`); an attained age the
  mortality table lacks (`mort_rate`); a month before the later of the scenario's first and 0 (`scenario_rate`); the checks of every
  input table, including the bounds of 2**53 and the refusal of a negative age; the check that every numeric model
  point column holds numbers and that every point label is a whole number (both run when the model point table is
  loaded, in `Data.model_points`); the guards against division by zero (`mgsv_rate_statutory`, `mva_rate`,
  `lapse_dyn_rate`).

Not kept: the released spelling where it differs from SE's only in form, in the seven cells of section 2, and the
helper cell `mva_term_years`. `mva_duration_factor` takes the whole years as `int(mva_term(t))`, as SE writes it.
The values are bit-identical.

## 5. Guards that existed only for the arrays, and what happens instead

| released model | higher-level version | input refused earlier? |
|---|---|---|
| `Projection[i]` is the row position (0-based `idx`); an `idx` past the table raises `IndexError` at its first read | `Projection[point_id]`, the policy's label, as SE keys it, the `point_id()` cell removed; a label the table lacks raises `KeyError` at the first read of the row | not a refusal |
| `scenario_rate` raises a `ValueError` naming the policy and the month when `t` is before the later of the scenario's first month and 0 | kept, with the released message, written as `t < max(sub.index[0], 0)` | also: loading refuses a policy whose scenario sets no level by its first month on the books |
| `scenario_rate` clamps `t` to the last month the array holds, `read_last_mth`, 1,321 | kept: past `Data.read_last_mth` it returns `scenario_rate(data.read_last_mth, name)`, so a level the scenario sets after month 1,321 is not read, as in the released model | not a refusal |
| `wd_scheduled_pp` returns 0 past the array's last month | `key in table.index`, else 0.0 | not a refusal |
| `surr_charge_rate` returns 0 outside the schedule's years | `key not in table.index` returns 0.0 | not a refusal |
| `mort_rate_at` raises a `ValueError` naming the policy and the age outside the table's ages for the sex | kept in `mort_rate`, with the released message, written as `key not in data.mort_rates_by_number().index`; `mort_rate_at` removed | also: loading checks the age in the policy's first month on the books and that each sex's ages run one row an age without a gap, and `proj_len` checks age 99 (below) |
| `Data.read_last_mth`, the arrays' width, and the other array extents | `read_last_mth` kept, as a Reference, for the clamp; the others removed | – (no released refusal on inputs) |
| `proj_len` refuses a policy whose mortality table stops before age 99, reading the table's last age from an extent array | kept, written as `(maturity_age - 1, mort_schedule()) not in data.mort_rates_by_number().index` | this is the check |

The committed policies reach none of these error paths. Two runs were made to reach them, both comparing the
released model and the higher-level version by direct calls: a probe of `scenario_rate` on doctored rate
scenarios, one with a row at month 1,400 and one whose first month is moved before 0, at months 0, 1,320, 1,321, 1,322,
1,400 and 2,000, where the two return the same level, and at −1, where both refuse; and the domain grid over
every `Projection` cell that reads a table, on the committed and doctored tables, 115 cells and 666,149 calls with
no difference (`sech/CASE-ALL.md`, section 2).

## 6. Limits and open points

- **Row selection by position.** The compiler reads `model_point()["x"]` natively when the row is selected with
  `.loc[point_id]`, not with `.iloc[idx]`: with the released model's `.iloc` row the same reads stay on pandas
  (+0.7 million instructions per projection, measured on an earlier text and compiler). The higher-level version
  keeps SE's keying by `point_id`.
- **A text column name per step.** SE's `scenario_rate(t, "market_rate")` measures 1.835 on the proposed compiler
  (section 3); the text takes the adjusted model's form instead. Reading SE's form natively is not done.
- **Re-keying spelling.** Keying a lookup table by the numbers uses one `.rename(index=number, level=...)` line per
  table; the spelling is open to review.
- **Size of the compiler change.** The proposed compiler adds 12,655 non-test lines to modelx-cython on top of the
  Collect pull request (`0cb1cb7`), 12,487 of them Python and Cython (`git diff --numstat 0cb1cb7 e23959e`, lines
  added in paths without `tests`).
- **Scope.** One model: instructions on the 14 committed policies, on the per-policy route only; four workers on a
  book of 20,000 that repeats them; the larger-book instruction counts are for the first text only (section 3).
- **Four workers** (`sech/CASE-ALL.md`, section 6). On a book of 20,000 policies, seven rounds, median (range) wall
  time: the released model 3.422 s (3.238–3.764) on 1 worker and 1.274 s (1.196–1.348) on 4; the higher-level
  version 3.173 s (3.082–3.254) and 1.323 s (1.102–1.520). In every round the 4-worker values equal the 1-worker
  values. Each worker takes a contiguous block of keys and creates, projects and releases each item; releasing an
  item while other threads call the same Space is outside the documented threading contract of modelx's export,
  and no two threads touch the same key. Wall times come from one shared 4-core cloud container and are given only as
  measured.

## Appendix: reproduction

Released model: lifelib-products main `4de4d352`, whose `MYGA_US_SEC` is the text of the compile-step commit
`d9788b0c5b92bf7859bcd610518b3a34cd143120`. SE text: lifelib-products `4641cce865a731632214af2942dd3f5a3c7392b8`.
Higher-level version: `alexeybaran/lifelib`, branch `r5/myga-sec-readable`, folder
`lifelib/libraries/uslib/products/fixed_deferred_annuity/MYGA_US_SECH`, commit
`1416ce3522d9eac22c9cc51b40a66c51673e5b03`, redone from the SE text under `sech/ADAPT-RECIPE.md` (`d293b107`), with the
released first-month condition (`2acf32e1`) and month clamp (`1416ce35`). The first
higher-level text, `74afc43`, derived from the released model, remains in the branch history. The code blocks in
section 1 are the committed text with docstrings left out; the `# Space.cell` line above each cell is added.
Harness: `sech/harness/` (`sech.py count`, `values`, `build`, `check`, `ir`; `threads.py` and `book.py` for four
workers).
Larger book (section 3, first text): `model_point_table_sec.csv` with its 14 rows repeated in order to 20,000,
`point_id` renumbered 1 to 20,000 (the copies' `policy_id` becomes `COPY-` and the number), every other column and
every other input file unchanged.
Compilers: the proposed compiler, modelx-cython fork `alexeybaran/modelx-cython` branch `r5/reads-no-recorder`, commit
`e23959e02a05b49165cea735bcf65e7c1237ddca`, with modelx fork commit `f83a55a0ca3b7f15896184234f2b8fd06a1da215`; the
compiler with the fast-SEC change `eb7fcc41fcf07e94938d06e9433dc0bc42b3e4df` with modelx
`fec516d7e9b5813e7d40819a72731bd35fc2972f`. Machine: a 4-core Intel Xeon at 2.30 GHz cloud container, free-threaded
CPython 3.14.6 with the GIL off, Cython 3.3.1, pandas 3.1.1, numpy 2.5.4, every C file compiled at `-O3`.
The proposed compiler at `dc5608c` (`e23959e` without the strict audit's fix for the prefix-view fallback) generates
byte-identical sources for this text (`sech/CASE-ALL.md`, section 1); `e23959e` builds it without warnings and
passes the strict table-read switch.
