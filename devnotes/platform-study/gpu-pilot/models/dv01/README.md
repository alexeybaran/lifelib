# DV01 in the loop form (stage 2)

The pilot's reduced nested DV01 model (`round2/pilot-inputs/dv01`, unchanged) is converted by the loop tool into
two scheduled item levels:
- **`Actual`**, the policy: months 0 .. 24;
- **`Valuation`**, one item per (close, curve) of each policy: 3 closes × 13 curves = 39 items, each projected from
  the month after its close.

The **Market** Space becomes keyed functions with `as_of` and shock as explicit arguments, read from the ESG prices.
All the formula adjustments are exact (`ADJUSTMENTS.md`).

| file | what |
|---|---|
| `actual_config.json`, `valuation_config.json` | the two levels for the loop tool (Space, horizon, the Valuation loop's start, adjustments) |
| `make_adjustments.py` → `adjustments_*.json`, `ADJUSTMENTS.md` (`adjustments_md.py`) | the adjusted and added Cells, with construct, change, equivalence and readability |
| `make_inputs.py` → `inputs/` (not kept in the repository) | the pilot inputs arranged for the tool: ESG prices as a data table, the item parameters and imports as input fields |
| `../../dotnet/DriverDV01/Program.cs` | the hand-written DV01 driver: the two generated levels, the report, threads |
| `../../pilot/dv01.py` | generate both levels in a form, build, run, check (`check_outputs.py`) |
| `../../backends/export_dv01.py` → `backends/schedule/dv01.json` | the neutral schedule with the nested level (BACKEND-SPEC section 10) |

## Results (cloud machine: 4 logical CPUs, Intel Xeon 2.30 GHz; `results/dv01/dv01_results.json`)

Correctness, `check_outputs.py`; the same for the loop form, the recursive form and the neutral schedule's reference
interpreter:

| book | liability_pv (rel 1e-12) | dv01 (rel 1e-9) | cs01 (rel 1e-9) |
|---|---|---|---|
| shipped (14 policies) | 546 of 546 bit-equal | 36 of 36 bit-equal | 36 within tolerance (4 bit-equal; max rel 3.3e-10) |
| twins1050 (1,050) | 40,950 of 40,950 bit-equal | 36 of 36 bit-equal | 36 within tolerance (max rel 6.2e-10 on 1 thread, 3.9e-9 on 4) |

`cs01` cannot be bit-equal by design: the model sums it with NumPy's dot (BLAS), the loop form sequentially. With
4 threads the cash flows are also summed in a different order.

Time of the whole report: the policy level, 39 valuation items per policy and the report. Best of 3 runs after a
warm-up, C# .NET 10, the two forms generated from the same adjusted formulas:

| book | threads | loop s | recursive s | recursive / loop |
|---|---|---|---|---|
| shipped | 1 | 0.084 | 0.103 | 1.2 |
| shipped | 4 | 0.032 | 0.128 | 4.0 |
| twins1050 | 1 | 3.219 | 8.034 | 2.5 |
| twins1050 | 4 | 0.810 | 2.167 | 2.7 |

Build (`dotnet build`, both levels in one project): loop 2.2 s, recursive 2.3 s. Schedule and emit: 0.04 to 0.09 s
per level.

The recursive form caches keyed functions of at most two keys; the Market functions of three and four keys are
computed at each call. A modelx-style cache of them per worker would make it faster. The loop form needs no cache.

## What was not done here (by the coordinator's scope)

- No GPU routes for DV01.
- No search for its double set: the reference interpreter's f32 result is in `backends/PRECISION.md`.
- No laptop book sizing.

These are the platform agents' stage 2 (`backends/BACKEND-TASK.md`).
