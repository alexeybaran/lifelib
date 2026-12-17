# Development comparisons against the pinned handover

Each pair runs the matched control and the editable candidate in fresh processes. Times include projection and reduction. Recovery uses the median of paired warm minima ratios. A single pair gives a diagnostic only. No pair in this table earns confirmation credit.

| Product revision | Route | Mode | Workers | JIT | Pairs | H seconds | F seconds | Recovery |
|---|---|---|---:|---|---:|---:|---:|---:|
| base-2 | C | cpu | 1 | default | 1 | 3.7988 | 12.9710 | 29.3% |
| myga-base | C | cpu | 1 | default | 1 | 2.4756 | 1.4919 | 165.9% |
| ulsg-base | C | cpu | 1 | default | 1 | 1.8411 | 1.3520 | 136.2% |
| ulsg-base | J | cpu | 1 | default | 1 | 1.3803 | 1.1031 | 125.1% |

Failed attempts retained in this journal are excluded from ratios (0).
