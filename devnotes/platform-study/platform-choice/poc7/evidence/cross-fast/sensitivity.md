# Sensitivity to pass selection

Journal variants — fast-handover.

These are development observations. Each group uses one revision, worker count, pair of artifacts and settings. Recovery divides H seconds by F seconds within each pair, then takes the median across pairs. First uses the first measured pass after warmup. Middle uses the median of three passes on each side. Best uses the minimum on each side.

“Changes side” marks results that reach 100% under only some pass choices. Quartiles use linear interpolation between observed paired best ratios. Single pairs have no between-pair spread estimate. Order columns show median best ratios. These sparse samples cannot establish parity, order independence or confidence intervals.

| Group | Revision | Route | Mode | W | JIT | F digest | Pairs ≥100% | Best | First | Middle | Changes side | Q1–Q3 | HF | FH |
|---|---|---|---|---:|---|---|---:|---:|---:|---:|---|---|---:|---:|
| 1 | base-2 | C | cpu | 1 | default | c7dc63a18e88 | 1/1 | 111.04% | 104.60% | 116.73% | no | — | 111.04% | — |
| 2 | base-2 | J | cpu | 1 | default | 6671f20853a6 | 0/1 | 59.95% | 75.16% | 58.25% | no | — | 59.95% | — |
| 3 | base-2 | C | cpu | 4 | default | c7dc63a18e88 | 1/1 | 116.72% | 116.72% | 98.11% | yes | — | 116.72% | — |
| 4 | base-2 | J | cpu | 4 | default | 6671f20853a6 | 0/1 | 62.00% | 62.00% | 58.85% | no | — | 62.00% | — |
| 5 | base-2 | J | cpu | 4 | default | 6671f20853a6 | 0/1 | 65.65% | 55.65% | 73.28% | no | — | 65.65% | — |
| 6 | amount2-2 | C | cpu | 4 | default | 27dc71218156 | 1/1 | 111.10% | 91.00% | 102.66% | yes | — | 111.10% | — |
| 7 | amount2-2 | C | cpu | 1 | default | 27dc71218156 | 1/1 | 111.70% | 111.70% | 103.58% | no | — | 111.70% | — |

## Individual pairs

Line numbers refer to the input JSONL. Rates give policies per second in measured pass order. Spread is the range divided by the median within those three passes. Strict counts are recorded aggregate deviations. Recoveries are reported Julia worker events. A dash means unavailable.

| Group | Line | Block | Best | First | Middle | H policies/s | F policies/s | H spread | F spread | Strict H / F | Recoveries |
|---|---:|---|---:|---:|---:|---|---|---:|---:|---|---:|
| 1 | 1 | 0 HF | 111.04% | 104.60% | 116.73% | 1669.8 / 1673.0 / 1807.5 | 1746.6 / 1952.9 / 2007.1 | 7.64% | 14.51% | 0 / 0 | — |
| 2 | 2 | 0 HF | 59.95% | 75.16% | 58.25% | 3318.5 / 4160.6 / 3904.8 | 2494.2 / 2274.7 / 2253.7 | 23.82% | 9.73% | 0 / 0 | 0 |
| 3 | 3 | 0 HF | 116.72% | 116.72% | 98.11% | 4489.5 / 4153.8 / 4201.6 | 5240.3 / 4122.2 / 3122.0 | 7.56% | 53.37% | 0 / 0 | — |
| 4 | 4 | 0 HF | 62.00% | 62.00% | 58.85% | 7172.8 / 5995.1 / 5206.7 | 4447.2 / 3528.0 / 3298.0 | 31.56% | 27.64% | 0 / 0 | 0 |
| 5 | 5 | 0 HF | 65.65% | 55.65% | 73.28% | 6602.7 / 4834.0 / 5596.1 | 3674.6 / 4101.0 / 4334.5 | 31.01% | 16.99% | 0 / 0 | 0 |
| 6 | 6 | 0 HF | 111.10% | 91.00% | 102.66% | 5367.6 / 5585.7 / 5584.5 | 4884.4 / 6205.5 / 5732.8 | 4.06% | 24.99% | 0 / 0 | — |
| 7 | 7 | 0 HF | 111.70% | 111.70% | 103.58% | 2387.3 / 2238.4 / 2220.8 | 2666.6 / 2318.6 / 2109.5 | 7.03% | 22.96% | 0 / 0 | — |

## Process observations

Times are seconds. Outside is invocation wall time less the three measured passes. It includes warmup and any setup, startup, validation or I/O inside that invocation. Load, compile, initial run and warmup are worker-reported and may overlap. The journal does not isolate all startup, JIT, build or I/O costs. CPU times and peak KiB come from the process usage stamp. Peak memory need not represent the entire worker pool.

| Group | Line | Side | Wall | Three passes | Outside | Load | Compile | Initial run | Warmup | User | System | Peak KiB |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 1 | H | 16.8552 | 11.6314 | 5.2238 | — | — | — | 4.8493 | 17.6745 | 0.2032 | 56532 |
| 1 | 1 | F | 15.4100 | 10.5211 | 4.8890 | — | — | — | 4.2805 | 15.1895 | 0.2065 | 56520 |
| 2 | 2 | H | 98.6242 | 5.3029 | 93.3213 | — | — | — | 83.8377 | 91.2544 | 6.7964 | 1693388 |
| 2 | 2 | F | 136.9226 | 8.5366 | 128.3861 | — | 68.3143 | — | 71.1454 | 132.6925 | 3.5994 | 938284 |
| 3 | 3 | H | 7.4549 | 4.6628 | 2.7921 | — | — | — | 2.3599 | 25.6923 | 0.2604 | 58640 |
| 3 | 3 | F | 7.2106 | 5.0100 | 2.2005 | — | — | — | 1.5163 | 20.3891 | 0.3119 | 58720 |
| 4 | 4 | H | 103.7220 | 3.3120 | 100.4100 | — | — | — | 86.2126 | 107.9675 | 7.2039 | 1676964 |
| 4 | 4 | F | 88.7088 | 5.3942 | 83.3146 | — | 142.3070 | — | 37.5843 | 192.8736 | 6.5729 | 1251624 |
| 5 | 5 | H | 114.4180 | 3.5695 | 110.8485 | — | — | — | 95.3304 | 121.0237 | 6.1676 | 1693740 |
| 5 | 5 | F | 83.8845 | 4.9633 | 78.9212 | — | 115.4216 | — | 30.8231 | 167.4533 | 5.5904 | 1236192 |
| 6 | 6 | H | 6.2133 | 3.6186 | 2.5946 | — | — | — | 2.1378 | 19.5924 | 0.2192 | 58400 |
| 6 | 6 | F | 5.5276 | 3.5915 | 1.9362 | — | — | — | 1.4891 | 16.7804 | 0.1281 | 59672 |
| 7 | 7 | H | 12.5571 | 8.7469 | 3.8102 | — | — | — | 3.4492 | 13.0971 | 0.1165 | 56752 |
| 7 | 7 | F | 13.2909 | 8.5105 | 4.7804 | — | — | — | 4.0550 | 13.1460 | 0.1599 | 56808 |

Failed lines excluded from calculations — none.
