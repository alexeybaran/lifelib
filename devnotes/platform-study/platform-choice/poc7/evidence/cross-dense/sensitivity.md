# Sensitivity to pass selection

Journal variants — dense-handover.

These are development observations. Each group uses one revision, worker count, pair of artifacts and settings. Recovery divides H seconds by F seconds within each pair, then takes the median across pairs. First uses the first measured pass after warmup. Middle uses the median of three passes on each side. Best uses the minimum on each side.

“Changes side” marks results that reach 100% under only some pass choices. Quartiles use linear interpolation between observed paired best ratios. Single pairs have no between-pair spread estimate. Order columns show median best ratios. These sparse samples cannot establish parity, order independence or confidence intervals.

| Group | Revision | Route | Mode | W | JIT | F digest | Pairs ≥100% | Best | First | Middle | Changes side | Q1–Q3 | HF | FH |
|---|---|---|---|---:|---|---|---:|---:|---:|---:|---|---|---:|---:|
| 1 | base-2 | J | cpu | 1 | default | 8d97cc208904 | 1/1 | 122.57% | 107.84% | 107.84% | no | — | 122.57% | — |
| 2 | base-2 | J | cpu | 4 | default | 8d97cc208904 | 1/1 | 130.28% | 158.53% | 126.51% | no | — | 130.28% | — |
| 3 | amount2-2 | J | cpu | 1 | default | eb041bac1707 | 1/1 | 142.74% | 139.19% | 153.90% | no | — | 142.74% | — |
| 4 | amount2-2 | J | cpu | 4 | default | eb041bac1707 | 1/1 | 195.76% | 342.81% | 226.44% | no | — | 195.76% | — |

## Individual pairs

Line numbers refer to the input JSONL. Rates give policies per second in measured pass order. Spread is the range divided by the median within those three passes. Strict counts are recorded aggregate deviations. Recoveries are reported Julia worker events. A dash means unavailable.

| Group | Line | Block | Best | First | Middle | H policies/s | F policies/s | H spread | F spread | Strict H / F | Recoveries |
|---|---:|---|---:|---:|---:|---|---|---:|---:|---|---:|
| 1 | 1 | 0 HF | 122.57% | 107.84% | 107.84% | 3067.9 / 3134.6 / 2794.2 | 3308.5 / 2755.8 / 3842.1 | 11.92% | 33.95% | 0 / 0 | 0 |
| 2 | 2 | 0 HF | 130.28% | 158.53% | 126.51% | 4174.3 / 5079.6 / 5042.6 | 6617.6 / 6379.6 / 5970.5 | 21.53% | 10.45% | 0 / 0 | 0 |
| 3 | 3 | 0 HF | 142.74% | 139.19% | 153.90% | 3543.9 / 3205.3 / 2901.0 | 4932.9 / 5058.6 / 4781.2 | 20.05% | 5.66% | 0 / 0 | 0 |
| 4 | 4 | 0 HF | 195.76% | 342.81% | 226.44% | 2888.1 / 4088.7 / 5057.7 | 9900.7 / 9258.7 / 8843.9 | 60.73% | 11.18% | 0 / 0 | 0 |

## Process observations

Times are seconds. Outside is invocation wall time less the three measured passes. It includes warmup and any setup, startup, validation or I/O inside that invocation. Load, compile, initial run and warmup are worker-reported and may overlap. The journal does not isolate all startup, JIT, build or I/O costs. CPU times and peak KiB come from the process usage stamp. Peak memory need not represent the entire worker pool.

| Group | Line | Side | Wall | Three passes | Outside | Load | Compile | Initial run | Warmup | User | System | Peak KiB |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 1 | H | 113.2255 | 6.6660 | 106.5595 | — | — | — | 95.7584 | 106.2865 | 6.4960 | 1669424 |
| 1 | 1 | F | 139.8275 | 6.1511 | 133.6764 | — | 82.0486 | — | 83.6564 | 135.0929 | 4.3014 | 1076128 |
| 2 | 2 | H | 144.6090 | 4.2191 | 140.3899 | — | — | — | 125.0467 | 151.8664 | 8.4660 | 1666696 |
| 2 | 2 | F | 101.6765 | 3.1597 | 98.5168 | — | 137.1765 | — | 35.6086 | 184.8830 | 6.4374 | 1260392 |
| 3 | 3 | H | 121.7939 | 6.2406 | 115.5533 | — | — | — | 105.1067 | 115.0475 | 6.2495 | 1702412 |
| 3 | 3 | F | 106.5350 | 4.0517 | 102.4832 | — | 57.1911 | — | 58.4853 | 102.0767 | 3.9711 | 1047092 |
| 4 | 4 | H | 91.5912 | 5.2414 | 86.3497 | — | — | — | 75.3945 | 100.6604 | 4.7138 | 1503832 |
| 4 | 4 | F | 90.2375 | 2.1409 | 88.0967 | — | 100.8170 | — | 26.4816 | 161.4865 | 6.1853 | 1299064 |

Failed lines excluded from calculations — none.
