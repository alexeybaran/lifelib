# Platform spike (worker B, P0 item B1): summary

Written by the orchestrator from worker B's hand-back; the evidence is in `../../pc1/RECORD.md`,
`../../pc2/RECORD.md` (PC2 and PC3) and `../../pc5/RECORD.md`. Review: `../../REVIEWS.md`.

Code: modelx `alm/m2-platform` 4c1e6ff..1b82902 on cf0da32 (9 files, +536/-43); modelx-cython
`alm/m2-platform` 2bcf366, 52ed2a8 on 13f065a (6 files, +261/-6).

| Item | Result | Deciding figures | Limits |
|---|---|---|---|
| PC1 retention window for a recursive Cell (`Cells.set_retention(window, every, offset, axis)`) | pass for exported and compiled; live is a prototype | peak memory at 600 against 120 months: +0.8 % exported, +0.3 % compiled with no checkpoint; +84 % / +81 % with a 1 MiB checkpoint every 12th month (all of it the checkpoints); +312 % without a window. Re-reads of dropped months bit-equal; the decision Cell never re-solved; 4 threads, 0 mismatches | the carry must be an object value (a window on a scalar Cell compiled to a dense cache is silently ignored); a solve inside the windowed formula breaks re-read equality (2.7e-6), so decisions need their own Cell; without checkpoints a re-read recurses about 1,200 frames; live: `precedents()` fails on a dropped node, no re-read bound |
| PC2 compiled block as a component (`Component`, `bind_mapping`) | pass | plain loop, live host and exported host bit-equal to the whole compiled model over 601 months; `step()` 0.85 us per call against 0.035 us bare and about 900 us of work per month | toy model only |
| PC3 exported model clears values when a Reference is set | pass | defect reproduced on cf0da32 (stale 529,557,613 against -81,675,242 fresh); equal to a fresh model after the fix; +3 to +5 % per ItemSpace | changes a documented export contract; a compiled model still does not clear; copied or unpickled exports are not watched; four `type(space)` leaks found and fixed, more are possible |
| PC5 incremental compile (measured only) | measured | W1, one Cell changed: full 323 s, incremental 197 s; trace + translate about 180 s either way, C compile 145 s against 15 s (not under the timing lock) | the known reuse defect is not fixed (about 20 to 30 lines plus a test, not built) |

Fork suites at the final commits: modelx export/core/serialize 2145 passed, 7 skipped, 1 teardown
error present before the changes; modelx-cython compiled 120 passed, unit 432 passed, 8 skipped.
