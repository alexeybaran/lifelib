# Sensitivity to pass selection

Journal variants — turbo-handover.

These are development observations. Each group uses one revision, worker count, pair of artifacts and settings. Recovery divides H seconds by F seconds within each pair, then takes the median across pairs. First uses the first measured pass after warmup. Middle uses the median of three passes on each side. Best uses the minimum on each side.

“Changes side” marks results that reach 100% under only some pass choices. Quartiles use linear interpolation between observed paired best ratios. Single pairs have no between-pair spread estimate. Order columns show median best ratios. These sparse samples cannot establish parity, order independence or confidence intervals.

| Group | Revision | Route | Mode | W | JIT | F digest | Pairs ≥100% | Best | First | Middle | Changes side | Q1–Q3 | HF | FH |
|---|---|---|---|---:|---|---|---:|---:|---:|---:|---|---|---:|---:|
| 1 | ulsg-base | C | cpu | 1 | default | e6a88f2563f2 | 1/1 | 136.18% | 84.07% | 147.08% | yes | — | 136.18% | — |
| 2 | base-2 | C | cpu | 1 | default | 09fce1f5d670 | 0/1 | 29.29% | 34.22% | 36.64% | no | — | 29.29% | — |
| 3 | myga-base | C | cpu | 1 | default | 92b5b5296d70 | 1/1 | 165.93% | 208.03% | 179.80% | no | — | 165.93% | — |
| 4 | ulsg-base | J | cpu | 1 | default | 5a1d1f4c85ba | 1/1 | 125.13% | 121.93% | 126.44% | no | — | 125.13% | — |

## Individual pairs

Line numbers refer to the input JSONL. Rates give policies per second in measured pass order. Spread is the range divided by the median within those three passes. Strict counts are recorded aggregate deviations. Recoveries are reported Julia worker events. A dash means unavailable.

| Group | Line | Block | Best | First | Middle | H policies/s | F policies/s | H spread | F spread | Strict H / F | Recoveries |
|---|---:|---|---:|---:|---:|---|---|---:|---:|---|---:|
| 1 | 1 | 0 HF | 136.18% | 84.07% | 147.08% | 4888.5 / 3869.2 / 3768.7 | 4109.8 / 6657.0 / 5691.0 | 23.52% | 52.99% | 0 / 0 | — |
| 2 | 2 | 0 HF | 29.29% | 34.22% | 36.64% | 1370.8 / 1749.8 / 1252.3 | 469.1 / 502.3 / 512.5 | 31.12% | 9.07% | 0 / 0 | — |
| 3 | 3 | 0 HF | 165.93% | 208.03% | 179.80% | 3608.8 / 4524.2 / 4153.3 | 7507.1 / 7177.7 / 7467.5 | 23.29% | 4.57% | 0 / 0 | — |
| 4 | 4 | 0 HF | 125.13% | 121.93% | 126.44% | 6520.2 / 6287.3 / 5270.9 | 7949.9 / 7858.8 / 8158.9 | 22.86% | 3.72% | 0 / 0 | 0 |

## Process observations

Times are seconds. Outside is invocation wall time less the three measured passes. It includes warmup and any setup, startup, validation or I/O inside that invocation. Load, compile, initial run and warmup are worker-reported and may overlap. The journal does not isolate all startup, JIT, build or I/O costs. CPU times and peak KiB come from the process usage stamp. Peak memory need not represent the entire worker pool.

| Group | Line | Side | Wall | Three passes | Outside | Load | Compile | Initial run | Warmup | User | System | Peak KiB |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 1 | H | 9.2087 | 6.5552 | 2.6535 | — | — | — | 1.9931 | 9.0113 | 0.1246 | 41436 |
| 1 | 1 | F | 7.4507 | 5.1233 | 2.3274 | — | — | — | 1.7096 | 7.1187 | 0.1716 | 49216 |
| 2 | 2 | H | 20.8080 | 13.9556 | 6.8524 | — | — | — | 6.1642 | 22.2669 | 0.2312 | 56576 |
| 2 | 2 | F | 56.1017 | 40.3748 | 15.7270 | — | — | — | 14.9708 | 55.2569 | 0.3701 | 69448 |
| 3 | 3 | H | 11.7830 | 8.2758 | 3.5072 | — | — | — | 3.0321 | 11.6383 | 0.1493 | 41672 |
| 3 | 3 | F | 7.0692 | 4.5521 | 2.5171 | — | — | — | 1.8940 | 6.7462 | 0.1869 | 50536 |
| 4 | 4 | H | 23.1917 | 4.5193 | 18.6724 | — | — | — | 6.6285 | 20.9745 | 1.9113 | 437260 |
| 4 | 4 | F | 64.7556 | 3.3804 | 61.3752 | — | 17.8216 | — | 18.8868 | 62.7501 | 1.6959 | 611532 |

Failed lines excluded from calculations — none.

