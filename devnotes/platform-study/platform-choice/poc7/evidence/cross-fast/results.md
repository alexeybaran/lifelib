# Development comparisons against the pinned handover

Each pair runs the matched control and the editable candidate in fresh processes. Times include projection and reduction. Recovery uses the median of paired warm minima ratios. A single pair gives a diagnostic only. No pair in this table earns confirmation credit.

| Product revision | Route | Mode | Workers | JIT | Pairs | H seconds | F seconds | Recovery |
|---|---|---|---:|---|---:|---:|---:|---:|
| base-2 | C | cpu | 1 | default | 1 | 3.6774 | 3.3118 | 111.0% |
| base-2 | J | cpu | 1 | default | 1 | 1.5976 | 2.6650 | 59.9% |
| base-2 | C | cpu | 4 | default | 1 | 1.4806 | 1.2684 | 116.7% |
| base-2 | J | cpu | 4 | default | 1 | 0.9267 | 1.4947 | 62.0% |

Failed attempts retained in this journal are excluded from ratios (0).
