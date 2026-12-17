# Sensitivity to pass selection

Journal variants — prefix-handover.

These are development observations. Each group uses one revision, worker count, pair of artifacts and settings. Recovery divides H seconds by F seconds within each pair, then takes the median across pairs. First uses the first measured pass after warmup. Middle uses the median of three passes on each side. Best uses the minimum on each side.

“Changes side” marks results that reach 100% under only some pass choices. Quartiles use linear interpolation between observed paired best ratios. Single pairs have no between-pair spread estimate. Order columns show median best ratios. These sparse samples cannot establish parity, order independence or confidence intervals.

| Group | Revision | Route | Mode | W | JIT | F digest | Pairs ≥100% | Best | First | Middle | Changes side | Q1–Q3 | HF | FH |
|---|---|---|---|---:|---|---|---:|---:|---:|---:|---|---|---:|---:|
| 1 | base-2 | C | cpu | 1 | default | 78ece9b76a43 | 0/2 | 57.85% | 60.66% | 57.77% | no | 54.45%–61.26% | 51.04% | 64.66% |
| 2 | base-2 | C | cpu | 4 | default | 78ece9b76a43 | 0/1 | 48.40% | 70.98% | 66.41% | no | — | 48.40% | — |

## Individual pairs

Line numbers refer to the input JSONL. Rates give policies per second in measured pass order. Spread is the range divided by the median within those three passes. Strict counts are recorded aggregate deviations. Recoveries are reported Julia worker events. A dash means unavailable.

| Group | Line | Block | Best | First | Middle | H policies/s | F policies/s | H spread | F spread | Strict H / F | Recoveries |
|---|---:|---|---:|---:|---:|---|---|---:|---:|---|---:|
| 1 | 1 | 0 HF | 51.04% | 47.46% | 63.15% | 2273.3 / 1760.2 / 1571.3 | 1078.8 / 1111.6 / 1160.3 | 34.59% | 7.23% | 0 / 0 | — |
| 1 | 2 | 1 FH | 64.66% | 73.87% | 52.39% | 1965.2 / 2245.0 / 2223.9 | 1451.7 / 1165.1 / 986.4 | 14.11% | 37.86% | 0 / 0 | — |
| 2 | 3 | 0 HF | 48.40% | 70.98% | 66.41% | 4006.2 / 5875.2 / 3736.8 | 2843.7 / 2660.7 / 2442.0 | 39.02% | 15.39% | 0 / 0 | — |

## Process observations

Times are seconds. Outside is invocation wall time less the three measured passes. It includes warmup and any setup, startup, validation or I/O inside that invocation. Load, compile, initial run and warmup are worker-reported and may overlap. The journal does not isolate all startup, JIT, build or I/O costs. CPU times and peak KiB come from the process usage stamp. Peak memory need not represent the entire worker pool.

| Group | Line | Side | Wall | Three passes | Outside | Load | Compile | Initial run | Warmup | User | System | Peak KiB |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 1 | H | 16.3121 | 10.9306 | 5.3814 | — | — | — | 4.6944 | 17.2624 | 0.1119 | 56920 |
| 1 | 1 | F | 25.6161 | 17.8697 | 7.7464 | — | — | — | 7.1727 | 25.4198 | 0.1497 | 55900 |
| 1 | 2 | F | 26.2506 | 17.0223 | 9.2283 | — | — | — | 8.7068 | 25.9227 | 0.2101 | 55532 |
| 1 | 2 | H | 14.1940 | 9.3320 | 4.8620 | — | — | — | 4.4867 | 14.7651 | 0.1402 | 56772 |
| 2 | 3 | H | 7.3657 | 4.5693 | 2.7964 | — | — | — | 2.1810 | 20.9331 | 0.1294 | 58384 |
| 2 | 3 | F | 10.6192 | 7.5576 | 3.0617 | — | — | — | 2.4633 | 35.3964 | 0.1736 | 57300 |

Failed lines excluded from calculations — none.

