# Development comparisons against the pinned handover

Each pair runs the matched control and the editable candidate in fresh processes. Times include projection and reduction. Recovery uses the median of paired warm minima ratios. A single pair gives a diagnostic only. No pair in this table earns confirmation credit.

| Product revision | Route | Mode | Workers | JIT | Pairs | H seconds | F seconds | Recovery |
|---|---|---|---:|---|---:|---:|---:|---:|
| ulsg-base | C | cpu | 1 | default | 1 | 1.4600 | 1.9612 | 74.4% |
| ulsg-base | J | cpu | 1 | default | 1 | 1.1709 | 1.4597 | 80.2% |
| ulsg-base | P | cpu | 1 | default | 1 | 0.9002 | 0.3975 | 226.4% |
| ulsg-base | C | recursive | 1 | default | 1 | 10.3652 | 7.6614 | 135.3% |
| ulsg-base | J | recursive | 1 | default | 1 | 9.9749 | 9.3769 | 106.4% |
| ulsg-base | P | recursive | 1 | default | 1 | 9.5413 | 9.3707 | 101.8% |

Failed attempts retained in this journal are excluded from ratios (0).
