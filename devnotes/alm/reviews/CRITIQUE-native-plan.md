# Independent review of NATIVE-EXECUTION-ANALYSIS.md: findings and dispositions

Reviewer: independent agent, 2026-12-09, read-only; nothing rebuilt or re-timed. Dispositions by
the orchestrator. Findings 1, 2 and 3 were checked by the orchestrator against the generated
code, the callgrind tree and `native_kernels.py` before acceptance; the rest are accepted on the
reviewer's citations.

| # | Severity | Finding | Disposition |
|---|---|---|---|
| 1 | Blocker | DV01's remaining Python misattributed: a Python RLock on every locked-Space miss (317 sites, about 7 % of the region) was missed; the 83.8 M Ir "division" was an inclusive figure | Accepted, verified. A3 table rewritten; stage 0b is now the lock (compiler change c7); callgrind on Actual added to stage 0 and to the stage 0a worker |
| 2 | Blocker | Compiled models have no invalidation; "a Reference change clears the model" is false | Accepted, verified. A4, A5 corrected; rule "new item per run" for every stateful Space; clear-and-recompute test dropped; reuse-with-reset fallback removed from stage 6 |
| 3 | Major | `native_kernels` lowers only top-level cpdef functions, not methods | Accepted, verified. Kernels are top-level functions taking the book; c6 listed as not planned |
| 4 | Major | Cells per instrument-month dismissed unfairly; stage 1 described one form only | Accepted. Section B3a compares both forms; stage 1 runs both |
| 5 | Major | Hazards of kernel-owned state not named | Accepted. Listed in B3a, each to be tested in stage 1 |
| 6 | Major | Toy unrepresentative; stage 1 size understated | Accepted. Stated in B3a; form K re-sized to L |
| 7 | Major | Elements missing (haircut clocks, encumbrance, FX, priority sale, decision tables, variable book size, derivatives margin, reacting liabilities) | Accepted. Elements 11 to 18 added; reacting liabilities stated as out of scope until the one-way link works |
| 8 | Major | Liability link does not work as written | Accepted. Element 7 and stage 3 rewritten; single market source decided in stage 1; new reference needed |
| 9 | Major | Baseline measured on GIL build; free-threading unplanned | Accepted. Stage 0 rebuild on 3.14t; free-threaded gate on every stage |
| 10 | Major | Owner's targets not reached or not planned | Accepted. Stage 2 and 6 arithmetic corrected; stage 6a added; decision-input assembly native; 100-instrument reference to be created |
| 11 | Major | Build time and prebuilt binaries not addressed | Accepted. Build practice rule in Part C; stage 0a (already added on owner direction) measures the build split and levers |
| 12 | Major | "Below 5 % Python" is the wrong test | Accepted. Replaced by zero named calls per month, constant in N, at 100 instruments |
| 13 | Major | Scope drift: kernel-owned state is a mechanism DV01 does not have | Accepted. DV01 pattern is the default; form K only on measured need and owner decision; c1, c3 dropped. Not accepted in one part: the liability link stays after stages 1 and 2, because the asset side needs something to link to; the market-source decision moves to stage 1 |
| 14 | Minor | Compiler change list optimistic and incomplete | Accepted. c7, c8 added; c4 opt-in; notes on c2 |
| 15 | Minor | Eight misstatements | Corrected in place, except the 7-twin Market/ESG counts, which are taken from the reviewer's reading of `dv01_count_py7.json` |
| 16 | Minor | Claims with no raw file | Listed under "What could not be established"; stage 1 re-measures the toy figures it relies on |

Worker N1 (stage 1) was sent findings 2 to 6 and 12 as corrections to its brief.
