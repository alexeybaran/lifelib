# Follow-up item 1: dotnet-speed's generic caching on C/C++, CPU loop only

**Question.** Does the gain .NET got in dotnet-speed come from .NET, or would the fastest platform get it too?

**Answer.** cpp gets it too, and by more than .NET: −50% on MYGA, −41% on ULSG, −32% on VA and −30% on DV01 (f64, 1 worker).
The gain also holds at 8 and 16 workers. .NET does not catch up: its rate as a share of cpp's falls on every model, for
example from 50% to 40% on MYGA and from 41% to 29% on VA (1 worker). Both changes are generic code-generation steps;
neither depends on the platform.

## What was done

In a copy `backends/cpp-item1/` (not committed) of `backends/cpp`, the generator `gen.py` received the two changes
that dotnet-speed kept. Each is behind a switch, `PILOT_SPEED=cache,hist`. The diff is in `gen.diff`; the patch script is
`scripts/cpp_patch.py`. With no switch the copy's `model.h` is byte-identical to main's for all four models.

- **(i) cache.** The `pow`, `expm1` and `log1p` sites are classified at generation time, as in dotnet-speed (a port of
  its `Klass`):
  - **class (b):** arguments of policy data and constants only. Computed once per policy in PolInit; its error flags
    are kept and merged at each use.
  - **class (c):** arguments that change only with one `floordiv(month-affine, 12)` step, or a constant key (a
    same-month cell of class (b)). Recomputed when the key changes; flags kept and merged.
  - **the rest:** a per-site run-time memo on unchanged arguments, compared bit for bit, so ±0 stay distinct. On a hit
    it returns the stored value and merges the flags that the computation set.
- **(ii) hist.** Rings of depth 1 or 2 are also kept as scalar fields, rotated where the ring is written (Month and
  MonthG). A read of month `t − k` from a cell of the same delay takes the scalar when `m ≥ T0`; otherwise it takes the
  ring read with its HIST check, unchanged. The HIST check cannot fire on the scalar path.

The site classes and ring counts come out the same as dotnet-speed's (`gen-counts/`):

| model | (b) | (c) | memo | in constants | rings depth ≤ 2 | hist reads served by scalars |
|---|---|---|---|---|---|---|
| MYGA | 1 | 1 | 9 | 2 | 11/12 | 29/33 |
| ULSG | 0 | 2 | 4 | 0 | 22/24 | 25/30 |
| VA | 0 | 1 | 4 | 0 | 37/57 | 77/139 |
| DV01 (outer + inner) | 0 | 0 + 1 | 13 + 13 | 0 | 7/7 per level | 26/26 per level |

ULSG shows 2 class-(c) sites here; dotnet-speed listed 3, two of them with a constant key. The same three calls are
cached in both. `expm1(log1p(crediting_rate_ann) / 12)` is one nested expression. This port caches the outer `expm1`
site with the inner `log1p` inside it, so it counts as one site; dotnet-speed counted two. Constant bodies (`kb_`) are
untouched: they already run once per policy.

## Checks (f64)

- **Every state passes the f64 checkers** on the shipped and timing books (DV01: shipped and twins1050), with 0 error
  policies (`json/checks/`).
- **cache alone and cache+hist:** byte-identical to main on all four models and both books.
- **hist alone:** byte-identical on ULSG, VA and DV01. On MYGA it differs within tolerance (largest error 0.003 of the
  tolerance). The cause is GCC placing its FMA contractions differently: built with `-ffp-contract=off`, main and hist
  are byte-identical on all MYGA outputs (`scripts/i1fma.sh`). The contraction is main's own setting (R1), so this is
  not a change to the arithmetic as written.
- **8 and 16 workers:** cache+hist passes the checkers on 100,000 and twins1050. Byte identity is not a usable test
  there: main itself differs from run to run at 8 workers, on both MYGA and DV01 (`scripts/i1mw.sh`), because the
  workers' partial sums are added in completion order.
- **GPU form untouched:** only the CPU loop was built and run from the copy. f32 was not built (not asked).

## Timings: f64, interleaved with the previous state, best of 5, repeated until the sides separate

The machine was idle, on mains, in Best performance, with other programs closed.

**Separation rule.** Best and median both beyond 1% in the same direction means separated; both within 1% means equal.

**Earlier pass.** A first 1-worker pass was made before you had been asked to close programs. It is kept, not used,
in `json/first-pass-not-closed/`. It agrees with the pass below within about 1 point.

1 worker, timing book (DV01 twins1050), seconds: best (median). Full table in `tables.md`.

| model | main | cache alone | hist alone | both | both vs main | hist on top of cache |
|---|---|---|---|---|---|---|
| MYGA | 0.5500 | 0.2713 (−50.7%) | 0.5632 (+3.7%) | 0.2751 | **−50.0%** | equal (+0.8%, 15 rounds) |
| ULSG | 0.3804 | 0.2214 (−39.8%) | 0.3679 (equal) | 0.2253 | **−40.8%** | equal |
| VA | 0.6496 | 0.4518 (−28.3%) | 0.5749 (−8.9%) | 0.4393 | **−32.4%** | −7.7% |
| DV01 | 2.7892 | 1.9286 (−30.3%) | 2.8745 (+2.7%) | 1.9513 | **−30.0%** | equal |

Each "alone" percentage is against main as timed in that comparison's own interleaved run; main's times vary
across runs by about 3%.

**Keep rule (3%).**
- cache is kept: −28% to −51% on all four models.
- hist is kept on top of cache: −7.7% on VA and equal (within 1%) on the other three.
- On its own, hist is slower on MYGA (+3.7%) and DV01 (+2.7%). Without the memo, the extra scalar stores at each ring
  write cost more than the scalar reads save on these short-ring models. With the cache in place that cost no longer
  shows.
- **Best state: cache + hist.**

Best state, 100,000 (DV01 twins1050), f64:

| model | 8 workers: main → both | change | 16 workers: main → both | change |
|---|---|---|---|---|
| MYGA | 0.8708 → 0.4238 s | −51.3% | 0.5577 → 0.2961 s | −46.9% |
| ULSG | 0.7194 → 0.4560 s | −36.6% | 0.4792 → 0.3043 s | −36.5% |
| VA | 1.7275 → 1.2358 s | −28.5% | 1.2106 → 0.9418 s | −22.2% |
| DV01 | 0.4610 → 0.3304 s | −28.3% | 0.3415 → 0.2441 s | −28.5% |

## cpp and dotnet side by side (f64)

Rates are policies per second, from the best run. The share column is dotnet's rate divided by cpp's.

- **1-worker rows:** cpp and dotnet were timed in this same session, interleaved against their own main. dotnet main
  against its best state was −37% on MYGA, −35% on ULSG, −4% on VA and −24% on DV01, close to dotnet-speed's figures.
- **8- and 16-worker dotnet figures:** from dotnet-speed `json/final.json`, an earlier session with the same machine
  settings.

| model | book | workers | cpp without | cpp with | dotnet without | dotnet with | dotnet/cpp without | dotnet/cpp with |
|---|---|---|---|---|---|---|---|---|
| MYGA | timing | 1 | 20,364 | 40,716 | 10,158 | 16,152 | 50% | 40% |
| ULSG | timing | 1 | 23,658 | 39,946 | 9,740 | 15,076 | 41% | 38% |
| VA | timing | 1 | 10,232 | 15,130 | 4,203 | 4,365 | 41% | 29% |
| DV01 | twins1050 | 1 | 376 | 538 | 227 | 298 | 60% | 55% |
| MYGA | 100,000 | 8 | 114,833 | 235,949 | 61,659 | 96,351 | 54% | 41% |
| ULSG | 100,000 | 8 | 139,012 | 219,298 | 59,178 | 86,388 | 43% | 39% |
| VA | 100,000 | 8 | 57,888 | 80,921 | 23,046 | 24,845 | 40% | 31% |
| DV01 | twins1050 | 8 | 2,277 | 3,178 | 1,413 | 1,839 | 62% | 58% |
| MYGA | 100,000 | 16 | 179,295 | 337,696 | 90,157 | 131,041 | 50% | 39% |
| ULSG | 100,000 | 16 | 208,683 | 328,633 | 85,898 | 117,423 | 41% | 36% |
| VA | 100,000 | 16 | 82,603 | 106,181 | 31,053 | 32,491 | 38% | 31% |
| DV01 | twins1050 | 16 | 3,075 | 4,301 | 2,137 | 2,618 | 70% | 61% |

## Reading

- **The gain comes from the caching, not from .NET.** The skipped work is the same on both platforms: repeated `pow`,
  `expm1` and `log1p` calls on unchanged arguments, and ring indexing. cpp's run is shorter, so the same calls are a
  larger share of it, and removing them saves a larger share of the time. This is a reading of the totals; the calls
  were not profiled separately here.
- **VA is where the two differ most:** cpp −32% against dotnet −4%. Both remove the same calls, so in dotnet's VA run
  something other than these calls must take most of the time. What that is was not measured in this item.
- **The ranking is unchanged and the gap widens:** dotnet's share of cpp falls from 38–70% to 29–61%, depending on the
  model and the number of workers.

## Files

- `gen.diff`: the generator change.
- `gen-counts/`: site classes and ring counts per state.
- `tables.md`: all timing tables.
- `json/timed/`: the timed pass, with dotnet's same-session run in `dotnet-same-session/`.
- `json/first-pass-not-closed/`: the earlier pass, kept, not used.
- `json/checks/`: the check results.
- `scripts/`:
  - `cpp_patch.py`: the generator patch.
  - `cppcmp.py`: the interleaved timer and checker.
  - `i1setup.sh`: the copy and the builds.
  - `i1chk.sh`, `i1v.py`: the checks.
  - `i1t3.sh`: the timed set.
  - `i1fma.sh`: the contraction test.
  - `i1mw.sh`: the 8-worker run-to-run test.
