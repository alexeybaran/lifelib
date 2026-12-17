# Sensitivity to pass selection

Journal variants — reuse-handover.

These are development observations. Each group uses one revision, worker count, pair of artifacts and settings. Recovery divides H seconds by F seconds within each pair, then takes the median across pairs. First uses the first measured pass after warmup. Middle uses the median of three passes on each side. Best uses the minimum on each side.

“Changes side” marks results that reach 100% under only some pass choices. Quartiles use linear interpolation between observed paired best ratios. Single pairs have no between-pair spread estimate. Order columns show median best ratios. These sparse samples cannot establish parity, order independence or confidence intervals.

| Group | Revision | Route | Mode | W | JIT | F digest | Pairs ≥100% | Best | First | Middle | Changes side | Q1–Q3 | HF | FH |
|---|---|---|---|---:|---|---|---:|---:|---:|---:|---|---|---:|---:|
| 1 | base-2 | C | cpu | 1 | default | 5868fc8fcf99 | 0/1 | 36.62% | 44.92% | 37.34% | no | — | 36.62% | — |
| 2 | base-2 | J | cpu | 1 | default | 8196c3d8c43a | 0/1 | 41.73% | 42.44% | 36.58% | no | — | 41.73% | — |

## Individual pairs

Line numbers refer to the input JSONL. Rates give policies per second in measured pass order. Spread is the range divided by the median within those three passes. Strict counts are recorded aggregate deviations. Recoveries are reported Julia worker events. A dash means unavailable.

| Group | Line | Block | Best | First | Middle | H policies/s | F policies/s | H spread | F spread | Strict H / F | Recoveries |
|---|---:|---|---:|---:|---:|---|---|---:|---:|---|---:|
| 1 | 1 | 0 HF | 36.62% | 44.92% | 37.34% | 1729.5 / 2093.3 / 2161.1 | 776.9 / 791.4 / 781.6 | 24.17% | 1.83% | 0 / 0 | — |
| 2 | 2 | 0 HF | 41.73% | 42.44% | 36.58% | 2891.9 / 2057.7 / 2941.5 | 1227.4 / 1057.8 / 850.4 | 42.23% | 38.20% | 0 / 0 | 0 |

## Process observations

Times are seconds. Outside is invocation wall time less the three measured passes. It includes warmup and any setup, startup, validation or I/O inside that invocation. Load, compile, initial run and warmup are worker-reported and may overlap. The journal does not isolate all startup, JIT, build or I/O costs. CPU times and peak KiB come from the process usage stamp. Peak memory need not represent the entire worker pool.

| Group | Line | Side | Wall | Three passes | Outside | Load | Compile | Initial run | Warmup | User | System | Peak KiB |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 1 | H | 13.9069 | 10.0944 | 3.8124 | — | — | — | 3.3019 | 14.0047 | 0.2001 | 56812 |
| 1 | 1 | F | 37.9629 | 25.4594 | 12.5035 | — | — | — | 11.8330 | 37.3538 | 0.4222 | 68108 |
| 2 | 2 | H | 107.2844 | 7.7886 | 99.4959 | — | — | — | 88.8276 | 99.7198 | 7.1610 | 1682756 |
| 2 | 2 | F | 123.3813 | 19.5157 | 103.8657 | — | 61.0365 | — | 65.2799 | 119.9608 | 2.9523 | 965652 |

Failed lines excluded from calculations — none.

