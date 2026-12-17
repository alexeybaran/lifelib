# Development comparisons against the pinned handover

Each pair runs the matched control and the editable candidate in fresh processes. Times include projection and reduction. Recovery uses the median of paired warm minima ratios. A single pair gives a diagnostic only. No pair in this table earns confirmation credit.

| Product revision | Route | Mode | Workers | JIT | Pairs | H seconds | F seconds | Recovery |
|---|---|---|---:|---|---:|---:|---:|---:|
| base-2 | C | cpu | 1 | default | 1 | 2.9123 | 13.0037 | 22.4% |
| myga-transfer | C | cpu | 1 | default | 2 | 1.7101 | 1.7945 | 95.3% |
| myga-transfer | J | cpu | 1 | default | 2 | 1.3241 | 0.9052 | 146.8% |
| myga-transfer | C | cpu | 1 | release | 2 | 1.9793 | 2.1163 | 93.6% |
| myga-transfer | C | recursive | 1 | default | 2 | 8.0289 | 10.0635 | 79.8% |
| myga-transfer | J | recursive | 1 | default | 1 | 7.2504 | 9.5390 | 76.0% |
| ulsg-base | C | cpu | 1 | default | 1 | 2.0095 | 6.5440 | 30.7% |

Failed attempts retained in this journal are excluded from ratios (0).
