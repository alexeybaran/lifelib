# Bounded MYGA transfer

The evaluator committed [transfer.py](transfer.py) at 12:55:22 UTC on 16 December 2026 with SHA256 f7073c6e1e97da0f3ac9e628858d2d4604b54a7a64dfff7a3c953741b579333d. Reveal and implementation ran 13:00:13–13:01:22 after both VA changes, with one standalone source intervention per route, no retries and no changes to frozen tools. The shared filesystem makes this nonblind.

From this directory run with both SDKs available.

```bash
source ../../next/env.sh
python run.py
python adapters.py
```

[The native slice](receipt.json) covers the first three MYGA rows, months 0–11 and all 16 report quantities. Each language owns expenses and its helper, adding 0.1875 per in-force policy. The evaluator's Python process runs the rest of the unadjusted recursive graph, requesting the native expense by live pipe on each call. There are no saved monthly feeds. The independent expectation starts from shipped modelx values and adjusts expenses and net cash flow with opposite signs. Each standalone calculation passed 576 comparisons, including the resulting cash flows. These harnesses require a six-argument callback, per-policy cache and process protocol. This tests the arithmetic in isolation and provides no evidence of automatic binding or integrated loop reuse.

[The frozen routes](adapters.json) all exited before emitting a base report with POC_BOOK set to MYGA. Python required is_gmdb_rollup, C# required BEF_ANNIV and Julia required adj_pp_init.bin. The exceptions escaped the adapters. Safe refusal here means the evaluator observed nonzero exit and no report. Separately, submitting the equivalent MYGA expense and helper pair directly at the shared lowerer rejected the ownership set on all three attempts. No product transfer succeeded. The next implementation would need product-selected source, schemas and data constructors per route, and a configurable ownership set, diagnostics and optional transformations in the common compiler. These changes remain untested.
