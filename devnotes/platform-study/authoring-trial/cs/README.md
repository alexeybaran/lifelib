# C# VA authoring route

Run from this directory after sourcing `../../next/env.sh`, with a writable SDK home.

```bash
python route.py /tmp/cs-contracts --contracts
python route.py /tmp/cs-results base month1 amount1 quarter quarterdoc current override restore
```

The pinned [class](../../native-study/cs/models/va.cs) and the C# source changes in [route.py](route.py) define one effective Projection per revision. The script removes the old annual replacement entirely and puts the raw scan and both reads back in the C# model. The scalar and month helpers are ordinary typed methods. The inherited compiler uses integer memo keys for Cells, so a scalar method bypasses that cache. The override simulates inheritance by editing the effective source and setting a per-book assumption. For an evaluator revision supply the complete class as OUTDIR/h1.cs or h2.cs. POC_BOOK selects another input directory.

[Program.cs](Program.cs) binds the seven roots and follows calls into helpers, recursively translates Roslyn operations and a bounded statement subset, and emits Python syntax for the shared compiler. The JSON contains source locations, typed targets, key expressions, guards and conversions. Monthly bounds and layout belong to the shared plan. This subset assumes the pinned model conventions for names, initialized locals, positive period divisors and unit-step loops. Explicit Double conversions on small bounded counters are elided. It is not a general C# translator.

The independent native execution path uses [ModelCompiler](../../native-study/cs/Compiler.cs), a collectible assembly per revision within one process, per-policy reset and the existing recursive cache. Unload requests do not prove memory reclamation. Native reports use FP64 for the 20 quantities, Int64 for decisions and direct Int64 table reads for IDs. Native memo slots are doubles, so the ID check deliberately bypasses those slots. The extra prefix is a diagnostics-only projection of withdrawals. The .diag file records both actual consumer results. Output here is provisional until the common verifier runs.

The SDK builds a disposable copy of the referenced 1,962 lines of native-study/cs sources and the Route host. The 2,943-line VA class is reused. The shared planner and C++ worker remain separate dependencies. The contracts test exercises the scalar boundary, two binding failures, a weakened history guard, reload of saved source and 100 barrier-synchronized queries per session. The source span in the guard diagnostic is looked up in the negative test syntax tree after catching the exception. There is no general runtime source mapper.

## Engineering journal

On 16 December 2026 UTC, inspection began at 12:46:38. The initial eight-case smoke build at 12:48:36 took 7.22 seconds and matched the shipped baseline. Added the discrete and identity files, diagnostic projections and evaluator ingress for the full public pass from 12:49:34. The contract test began around 12:50:25 and built in 30.39 seconds under contention. See [negative and session results](contracts.json). Added explicit reference transport during that run. By 12:52 the route had used about 5.4 minutes elapsed, including 10 seconds of explicit waiting and overlapping builds. No failed positive build observed in this development pass. Billing and active-time instrumentation unavailable. No latency ranking.
