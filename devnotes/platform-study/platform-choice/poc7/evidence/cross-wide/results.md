# Development comparisons against the pinned handover

Each pair runs the matched control and the editable candidate in fresh processes. Times include projection and reduction. Recovery uses the median of paired warm minima ratios. A single pair gives a diagnostic only. No pair in this table earns confirmation credit.

| Product revision | Route | Mode | Workers | JIT | Pairs | H seconds | F seconds | Recovery |
|---|---|---|---:|---|---:|---:|---:|---:|
| base-2 | C | cpu | 1 | default | 1 | 3.3392 | 12.4788 | 26.8% |
| base-2 | J | cpu | 1 | default | 1 | 2.2882 | 7.3166 | 31.3% |
| base-2 | P | cpu | 1 | default | 1 | 1.5043 | 1.0120 | 148.7% |
| base-2 | C | recursive | 1 | default | 1 | 12.9502 | 10.5580 | 122.7% |
| base-2 | J | recursive | 1 | default | 1 | 10.6772 | 10.3500 | 103.2% |
| base-2 | P | recursive | 1 | default | 1 | 10.2110 | 9.5769 | 106.6% |
| myga-base | C | cpu | 1 | default | 1 | 1.8543 | 2.0891 | 88.8% |
| myga-base | J | cpu | 1 | default | 1 | 1.4314 | 1.0601 | 135.0% |
| myga-base | P | cpu | 1 | default | 1 | 1.0860 | 0.4125 | 263.3% |
| myga-base | C | recursive | 1 | default | 1 | 9.9213 | 7.7949 | 127.3% |
| myga-base | J | recursive | 1 | default | 1 | 9.2538 | 8.7442 | 105.8% |
| myga-base | P | recursive | 1 | default | 1 | 9.2722 | 8.3413 | 111.2% |
| ulsg-base | C | cpu | 1 | default | 1 | 1.4600 | 1.9612 | 74.4% |
| ulsg-base | J | cpu | 1 | default | 1 | 1.1709 | 1.4597 | 80.2% |
| ulsg-base | P | cpu | 1 | default | 1 | 0.9002 | 0.3975 | 226.4% |
| ulsg-base | C | recursive | 1 | default | 1 | 10.3652 | 7.6614 | 135.3% |
| ulsg-base | J | recursive | 1 | default | 1 | 9.9749 | 9.3769 | 106.4% |
| ulsg-base | P | recursive | 1 | default | 1 | 9.5413 | 9.3707 | 101.8% |

Failed attempts retained in this journal are excluded from ratios (0).
