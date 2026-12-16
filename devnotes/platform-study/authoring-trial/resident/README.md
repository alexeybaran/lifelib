# Resident native measurements

Run `python resident/queries.py WORK` from the trial folder after sourcing ../next/env.sh. WORK is the absolute directory produced by replay.sh. These external clients consume the frozen public sources, per-policy APIs and already prepared oracle. They add no rules to the held-out edit path.

One session per route alternates month1 and month2, then changes phi_glwb_curr from 0.0125 to 0.0135 without changing the formula again. Each checked query path sweeps ID 6 net_cf for all 720 months in order, compares to the matching independent reference, checks finite values and preserves exact zeros. Each session records the first iteration separately (i=0), then five repetitions. Times in seconds use the native monotonic clock.

- load includes installation of the 1% month helper and one checked policy series. Language startup, initial fixture loading and loading expected answers precede it.
- query measures 1,000 checked memoized reads of ID 6, month 2 and reports time per call. This is a microbenchmark including loop and test overhead.
- edit installs 2% source, discards old caches and checks the same policy series.
- assumption sets the scalar in a new policy context on the resident graph and checks it against override. No source change or compilation is requested here.

For Python the entry point is the exported formula revision builder and activate. For C# it is ModelCompiler.Compile and a new collectible assembly. For Julia it is capture and invokelatest, including method invalidation. In all three cases this is native evaluation only. It excludes generation and validation of the C++ report and the standalone native-to-IR export. C# and Julia read already materialized modeller source. Python creates the revision from the already loaded export. These are exploratory session measurements, with one run order and no platform score.
