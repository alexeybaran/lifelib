# Development comparisons against the pinned handover

Each pair runs the matched control and the editable candidate in fresh processes. Times include projection and reduction. Recovery uses the median of paired warm minima ratios. A single pair gives a diagnostic only. No pair in this table earns confirmation credit.

| Product revision | Route | Mode | Workers | JIT | Pairs | H seconds | F seconds | Recovery |
|---|---|---|---:|---|---:|---:|---:|---:|
| amount2-2 | J | cpu | 1 | default | 1 | 1.8756 | 1.3140 | 142.7% |
| amount2-2 | J | cpu | 4 | default | 1 | 1.3142 | 0.6714 | 195.8% |
| base-2 | J | cpu | 1 | default | 1 | 2.1205 | 1.7300 | 122.6% |
| base-2 | J | cpu | 4 | default | 1 | 1.3086 | 1.0044 | 130.3% |

Failed attempts retained in this journal are excluded from ratios (0).
