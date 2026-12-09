# Milestone II execution log

Plan: `../../PLAN-M2.md` (version 11, 2026-12-09; work packages W0 to W13). Owner approved proceeding on 2026-12-08. Layout of this record: `README.md`.

| Item | Worker | State | Result |
|---|---|---|---|
| P0 A1 prior-evidence table | A | done, reviewed | `p0/PRIOR-EVIDENCE.md`; seven scope corrections |
| P0 A2 specification of X1 | A | done, reviewed | `p0/X1-SPEC.md`; speed rule restated; thresholds fixed |
| P0 A3 capture of comparator runs | A | done: pass, reviewed | `p0/RECORD.md`; replay reproduces both runs |
| P0 B1 platform spike (PC1, PC2+PC3, PC5) | B | done, reviewed | `p0/platform/REPORT.md`; PC1, PC2, PC3 pass; PC5 measured |
| P1-A step harness: identity, X2, X1 (+A2w, native calls), X17 (i)-(vi), X3, fixed proportions, checkpoint/restart | A2 | done, reviewed | `p1/x01`..`x17`; harness in `devnotes/alm/m2/`; see REVIEWS |
| P1-C optimiser and solver: X16, X4, numerical solves | C (cloud session) | done, reviewed | `p1/x16`, `x04`, `x10`, `x12`; `m2opt/` |
| P1b follow-ups F1 to F9 (kernel floor, native entry, trials, simple policy, paths, funding, decision-time work, path and load, kernel breakdown) | A3 | stopped: F1 to F5, F8, F9 done; F6 part 1 done; F10 partly; budget, book sizes and F7 not done; merged | `p1/f1` to `f10` |
| P1c assembly styles and policies as functions against Cells, on stubs | S1 | done, reviewed | `p1/s1`; builders recommended |
| P1c assembly with modelx's own interfaces (N1, N2, N3), on stubs | S1 | done, reviewed | `p1/s2`; template built from base Spaces recommended |
| P1c assembly by `import_module`, `new_space`, `copy` only, on stubs | S1 | done, reviewed | `p1/s3`; block modules plus `bases` recommended |
| Native-execution analysis and plan from the DV01 SEC model (owner direction) | analyst | done, reviewed | `devnotes/alm/NATIVE-EXECUTION-ANALYSIS.md`; samples in `experiments/m2/native/` |
| Stage 0a stripped-down DV01 (`dv01_sec_lite`) | S0a | done, reviewed | `s0a/RECORD.md`; build 52.8 s, run 0.022 to 0.055 s |
| Native stage 1: kernel-held book and per-instrument Cells on the real kernel | N1 | done, reviewed | `n1/RECORD.md` |
| Bermuda solve as item trials, guards, no Python per month | N2 | done, reviewed | `n2/RECORD.md`; 0.861 s one core, path given |
| One-way liability link to the compiled lite DV01 | N3 | done, reviewed | `n3/RECORD.md` |
| Plan version 10, independent critique, version 11 | drafter, critic, editor | done | `PLAN-M2.md`, `reviews/CRITIQUE-M2-plan-v10.md` |
| W1a/W1b kernel book on the real state | W1 | running | `w1/` |
| W6 fair comparison of forms K, C and K+ | W6 | running | `w6/` |
