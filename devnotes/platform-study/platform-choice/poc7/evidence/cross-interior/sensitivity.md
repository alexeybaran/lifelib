# Sensitivity to pass selection

Journal variants — interior-handover.

These are development observations. Each group uses one revision, worker count, pair of artifacts and settings. Recovery divides H seconds by F seconds within each pair, then takes the median across pairs. First uses the first measured pass after warmup. Middle uses the median of three passes on each side. Best uses the minimum on each side.

“Changes side” marks results that reach 100% under only some pass choices. Quartiles use linear interpolation between observed paired best ratios. Single pairs have no between-pair spread estimate. Order columns show median best ratios. These sparse samples cannot establish parity, order independence or confidence intervals.

| Group | Revision | Route | Mode | W | JIT | F digest | Pairs ≥100% | Best | First | Middle | Changes side | Q1–Q3 | HF | FH |
|---|---|---|---|---:|---|---|---:|---:|---:|---:|---|---|---:|---:|
| 1 | base-2 | J | cpu | 1 | default | a79e002cfc5f | 0/1 | 82.83% | 91.02% | 94.79% | no | — | 82.83% | — |
| 2 | base-2 | J | cpu | 4 | default | a79e002cfc5f | 0/1 | 97.87% | 86.86% | 88.86% | no | — | 97.87% | — |

## Individual pairs

Line numbers refer to the input JSONL. Rates give policies per second in measured pass order. Spread is the range divided by the median within those three passes. Strict counts are recorded aggregate deviations. Recoveries are reported Julia worker events. A dash means unavailable.

| Group | Line | Block | Best | First | Middle | H policies/s | F policies/s | H spread | F spread | Strict H / F | Recoveries |
|---|---:|---|---:|---:|---:|---|---|---:|---:|---|---:|
| 1 | 1 | 0 HF | 82.83% | 91.02% | 94.79% | 2070.9 / 2094.3 / 2682.2 | 1884.9 / 1985.1 / 2221.6 | 23.05% | 15.96% | 0 / 0 | 0 |
| 2 | 2 | 0 HF | 97.87% | 86.86% | 88.86% | 4311.2 / 2950.9 / 4251.0 | 3744.7 / 3777.4 / 4219.3 | 45.45% | 11.35% | 0 / 0 | 0 |

## Process observations

Times are seconds. Outside is invocation wall time less the three measured passes. It includes warmup and any setup, startup, validation or I/O inside that invocation. Load, compile, initial run and warmup are worker-reported and may overlap. The journal does not isolate all startup, JIT, build or I/O costs. CPU times and peak KiB come from the process usage stamp. Peak memory need not represent the entire worker pool.

| Group | Line | Side | Wall | Three passes | Outside | Load | Compile | Initial run | Warmup | User | System | Peak KiB |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 1 | H | 139.1093 | 8.8618 | 130.2474 | — | — | — | 113.1886 | 129.5729 | 8.9685 | 1691424 |
| 1 | 1 | F | 155.4199 | 9.8669 | 145.5530 | — | 91.1505 | — | 95.3259 | 149.9919 | 4.8164 | 1172500 |
| 2 | 2 | H | 131.2305 | 5.3579 | 125.8726 | — | — | — | 111.3564 | 142.7407 | 8.5307 | 1673856 |
| 2 | 2 | F | 121.7337 | 5.1101 | 116.6236 | — | 188.6118 | — | 49.1791 | 239.8836 | 8.7336 | 1399328 |

Failed lines excluded from calculations — none.
