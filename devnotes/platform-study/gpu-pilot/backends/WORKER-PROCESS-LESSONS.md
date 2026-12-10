# Worker process lessons (from the .NET final-specification rebuild, 10 December 2026)

Source: the .NET session's own log. Six other back ends delivered the same task hours earlier.

## What took the time

| Cause | Evidence | Cost |
|---|---|---|
| The whole verification matrix was rerun for every change | Run 1 abandoned when the log1p rule correction arrived; run 2 11:15-11:57; run 3 11:59-about 12:52 | about 40-55 min per run, three runs |
| Run 3 was started to remove a 1.7x CPU slow-down caused by the new schedules (expm1/log1p computed every month where pow had been cached); a justified fix, but run 2's passing code was not pushed first | MYGA f64 1 worker 1.01 s against 0.58 s before; 0.68 s after the fix | about 65 min delay to delivery |
| The matrix covers more than the task needs | Five schedules including the optional dv01_25bp; "before" instruction counts built separately (requested by the coordinator); timings on every model | roughly a third of each run |
| Warm-up plus 3 timed repetitions on the CPU stand-in, where timings mean nothing | about 5 min per DV01 run, four runs | about 15 min per run |
| DV01 GPU form runs on ILGPU's CPU stand-in with the 1,050-policy book | about 9 min per DV01 variant, four variants | about 35 min per run |
| Own harness script instead of the shared runner | `matrix8.sh` had a wrong checker path, found only after the f64 stage | one partial rerun |
| Instructions changed while work was in progress (coordinator's fault) | log1p rule corrected after the first instruction | one abandoned run |

## Rules for the next worker task (all platforms)

1. Freeze the specification before assigning. No corrections in flight; a correction is a new, separate task.
2. Push as soon as the required checks pass. Any further improvement is a later commit with its own short check.
3. No unrequested optimisation inside a specification-change task. Note the idea in the report instead.
4. Two check levels, both from the shared runner, not a private script:
   - quick gate after every change, at most 5 minutes: small books, f64 checker and f32 precision test, loop form and GPU form on CPU;
   - full matrix once, at the end, on scored schedules only.
5. GPU form on a CPU stand-in uses a small book (64 policies for DV01). The large book is for the laptop.
6. Optional schedules (dv01_25bp), "before" measurements and cloud timings are left out unless the task names them.
7. Each task carries a time budget. At the budget the worker pushes what passes and reports what is left.
8. On a CPU stand-in for the GPU: one pass, no warm-up, no repetitions.
9. The coordinator does not ask for "before" measurements that need a separate build.

## Finding to carry into scoring

The stable forms slow the CPU loop where a platform had cached `pow` per call site and does not cache `expm1`/`log1p` (.NET 1.7x on MYGA; Codon 0.394 to 0.568 s f32). Whether each platform caches these must be the same rule for all before CPU timings are scored.
