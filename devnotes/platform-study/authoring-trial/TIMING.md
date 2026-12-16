# Cost of a correct revision

[Environment and dependencies](evidence/environment.txt) · [Raw builds](evidence/clean.jsonl) · [Batch](evidence/batch.jsonl) · [Native queries](evidence/resident.jsonl) · [Measurement client](resident/README.md)

After the public tests and transfer, performance jobs ran sequentially on a shared Linux host with five visible CPUs and four CPUs of quota. No other trial builds ran during sampling. Host exclusivity was unavailable. The 2% amount revision changes 24 values across 11 policies and agrees with the month version. Use `python measurements.py evidence` from this folder to check completeness, match batch binary identities and reproduce the medians.

## Full report and batch

Seconds, five rotations per route. Native checked starts inside the launcher and includes the route process, authoring, binding, recursive full report, serialization and verification. Cold wall starts outside the launcher, including the native work, lowering, fresh compilation, link, FP64 execution, validation and comparison to the initial run. RSS is the median largest child peak in MiB. Clean means a new process and build directory. OS and SDK caches were left warm.

| Route | Native checked | Cold wall | MiB | Batch 1 | Batch 4 | Batch wall 1 / 4 |
|---|---:|---:|---:|---:|---:|---:|
| Python | 1.25 | 10.15 | 231 | 1.348 | 0.402 | 2.70 / 0.88 |
| Roslyn | 11.09 | 20.21 | 357 | 1.218 | 0.446 | 2.53 / 0.87 |
| Julia | 25.05 | 34.52 | 713 | 1.285 | 0.456 | 2.59 / 0.86 |

The 30 batch jobs use the public build for each route, linked by SHA-256 to its build record. They use the full 6,647-policy cyclic book, an untimed warmup and one measured execution per process. Wall includes warmup, input checks, run and validation. Every total matched sequential independent accumulation within the contract. No claim of bitwise reduction order at four workers. No separate optimizer, best-of build selection or performance gate. Throughput would not resolve the common transfer and safety gaps. No paired O3 floor test was attempted.

## Native resident clients

One session per language after all fresh builds. First iteration reported separately. Subsequent medians cover five source switches and five assumption changes, each checked against 720 monthly net cash flows for ID 6. Warm reads average 1,000 checked memo hits per repetition. The order here is fixed and only the native path is included. This is diagnostic evidence. The frozen integrated path has no incremental compiler. It rebuilds from scratch for a changed definition. Reusing an unchanged executable in a public regression is not evidence of incremental edit performance.

| Route | First load s | Warm query ns | Source edit ms | Assumption ms |
|---|---:|---:|---:|---:|
| Python | 0.034 | 130 | 22.50 | 21.04 |
| Roslyn | 3.210 | 40.5 | 1,967.59 | 11.45 |
| Julia | 18.229 | 40.6 | 90.08 | 9.85 |

Julia paid the largest first-use cost, then applied the scalar change most quickly in these sessions. C# recompiled a full class for the helper edit. These differences merit a true incremental report test before a production decision. Live modelx, incremental report generation, deployment, garbage collection under concurrent load and long-lived JIT memory remain unmeasured.
