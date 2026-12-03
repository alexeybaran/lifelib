# Adapting a released SEC model: the released text with table improvements only

Each released `X_SEC` model reads its inputs through `Data` vectors read by row position and lookup tables rebuilt
as padded NumPy arrays with their extents and bounds. `X_SECH` is **the released `X_SEC` text with table
improvements only**: the released text is the baseline, and only the way a value is read from a table or from the
policy's row changes. The worked example is MYGA (`lifelib/libraries/uslib/products/fixed_deferred_annuity/`;
`CASE-MYGA.md` shows cells side by side); the figures for all nineteen models are in `sech/CASE-ALL.md`.

The texts were first made from each model's SE text, the tree before the compile step; that procedure and its texts
are in the history of this file and of the `X_SECH` folders before `3053fb56`.

## The rule

**Change** (buckets 1 to 6 of `sech/BLOCKS.md`):
1. an attribute read: `model_point()["x"]`, with `model_point()` as `data.model_points().loc[point_id]`, in place of
   a `Data` vector read at `[idx]`; the projection keyed by `point_id` in place of the row position; per-policy
   numbers (the released numbering of a scenario, a schedule, a sex) as columns of `Data.model_points`;
2. a text decode from the row, in place of a decoded `Data` vector: the released cell that read the code or flag
   reads the row's text once per policy and returns the released code;
3. a keyed read `.loc[key, column]` in place of a padded array, its count and its extent;
4. a membership test `key in index` in place of a bound, an extent or a range guard over an array;
5. a step lookup `index.asof(t)` in place of a step array expanded per month;
6. a per-policy sub-table `.loc[group]` and a loop over its index, in place of a padded row of an array.

**Keep, verbatim** (everything else): the released cell names and signatures, the integer constants that stand for
labels and every caller's comparison of them, the released helper cells (a per-key reader such as `mort_rate_at(a)`,
a per-policy accessor such as `recovery_code()`), the hand loops and adds, the year-step `*_py` chains, the split
cells, the line breaks and operands as spelled, the refusals and their messages, and the docstrings except where one
names something the text no longer has. Where a released cell mixes a table read with anything else, only the read
changes. Where keeping a released line costs nothing, keep it.

**Order.** A table read by position (`index[0]`, `asof`, `searchsorted`, a running search over `sub.index`) is
built sorted in `Data` (`.sort_index()`, after the released numbering), as the released text sorts what it reads, so
that the text does not depend on the order of the rows in the file.

## Procedure

1. `sech/harness/tables_only.py MODEL --write` makes the draft from `blocks.py`'s classification: every non-table
   item takes the released text. Without `--write` it lists what it cannot settle: names left undefined after the
   splice, and items that mix a table change with something else.
2. Finish by hand: a released count, extent or helper a reverted cell still calls is given back in the released
   shape, read from the table (one count, read once); the released helpers are kept with only their read changed
   (`runs/restore.py` takes named items from the released text; `runs/celldiff.py` shows one cell side by side).
3. `blocks.py MODEL [--items]` classes every remaining difference; done means every item is in buckets 1 to 6,
   nothing in 7, 8, 9, B, C or E, nothing unclassed, no stale override. An item the rules misclass gets an override
   in `blocks_overrides/MODEL.json` with a one-line note.

## The domain rule

- Every deliberate released refusal stays. Where both texts refuse, a different exception type or message is
  accepted, and listed per model (`domaingrid.py` prints every both-raise pair of exception types).
- Every call a projection of a valid point can make, and every in-range direct call, returns the released value.
- An out-of-range direct call whose released result exists only because of an array (a negative-index wraparound, a
  padding value, the array's width, a clamp to the last month an array holds) is not emulated: the text refuses, or
  reads the table as it is. Each such case is listed in `grid_accidents/MODEL.json` (cell, a condition over its
  parameters, the released result, the text's, why). A text result that is the released Series with exactly the
  listed labels added by design (the row with the per-policy numbers) is listed there as `"class": "declared"`.
- A released result that is deliberate, such as a sum carried back to issue before the valuation date, stays.
- A borderline case is listed for the owner, not decided silently.

## Worked example (MYGA)

```python
# released: Projection.premium_pp, Data.premium
def premium_pp():
    return float(data.premium()[idx])
def premium():
    values = model_point_numbers()["premium"]
    return values.to_numpy(dtype="float64")
# tables-only (bucket 1)
def premium_pp():
    return float(model_point()["premium"])
```

```python
# released: mort_rate(t) calls the per-age helper, which reads a padded array within its extents
def mort_rate(t):
    if not is_active(t):
        return 0.0
    return mort_rate_at(age(t))
def mort_rate_at(a):
    s = mort_schedule()
    if a < data.mort_age_firsts()[s] or a > data.mort_age_lasts()[s]:
        raise ValueError(f"point_id {point_id()}: the mortality table gives no rate at "
                         f"attained age {a}")
    return float(data.mort_table_array()[s, a])
# tables-only (bucket 3): mort_rate verbatim; the helper kept, only its read changed
def mort_rate_at(a):
    key = (a, mort_schedule())
    if key not in data.mort_rates_by_number().index:
        raise ValueError(f"point_id {point_id}: the mortality table gives no rate at "
                         f"attained age {a}")
    return float(data.mort_rates_by_number().loc[key, "mort_rate"])
def mort_rates_by_number():                        # Data: the released numbering, then one rename
    number = {}
    for key, _ in mort_rates().groupby(level="sex"):
        number[key] = len(number) + 1
    return mort_rates().rename(index=number, level="sex")
```

```python
# a step function (bucket 5): the level at or before t, from a table sorted by scenario and month
def scenario_rate(t, name):
    sub = scenario_table()          # data.rate_scenario_by_number().loc[scenario_number()]
    if t < max(sub.index[0], 0):
        raise ValueError(...)       # the released message
    if name == MVA_REF_YIELD:
        return float(sub.loc[sub.index.asof(t), "mva_ref_yield"])
    elif name == MARKET_RATE:
        return float(sub.loc[sub.index.asof(t), "market_rate"])
    raise ValueError("invalid name")
```

## Acceptance (`sech/harness/`; `runs/README.md` has the environment and the run scripts)

| check | command | accepts when |
|---|---|---|
| classification | `blocks.py MODEL`, `tables_only.py MODEL` | every item in buckets 1-6; no undefined names |
| live values | `sech.py values MODEL out.json TREE` | every value the released item caches bit-identical; no released cell missing from the text unless listed as removed, with the reason, in `values_map.json` |
| build and check | `sech.py build` / `check MODEL higher TREE WORK` | translate warnings 0 (the released build's own spec cache-size warnings excepted), strict table-read switch exits 0, no pandas call in the measured loop |
| compiled = live | `cellwise.py MODEL WORK out.json` | every value the live text caches on the committed points equals the compiled value of the same cell and arguments, bit for bit |
| sites | `blocks_sites.py --compare TEXT_BUILD RELEASED_BUILD` | no cell with more vector sites or lowered reductions than the released text on the same compiler |
| instructions | `sech.py ir MODEL higher\|released TREE WORK` | ratio (b), tables-only over released on the same compiler, reported; (a), over released on the reference compiler `eb7fcc4`, at most 1.15 |
| domain | `domaingrid.py MODEL [--far]` | DIFF 0 over the committed tables and their doctored copies (a key below, beyond, a gap, the rows permuted, and with `--far` a month far past the last); only listed array accidents and declared results |
| wall time | `walltime.py OUT MODEL TEXT_WORK RELEASED_WORK` | reported: per projection, alternating fresh processes, median and range |

A compiler refusal, a pandas fallback, a crash or a ratio (a) above 1.15: stop the model and keep a minimal
reproduction; the text is not tuned to pass.
