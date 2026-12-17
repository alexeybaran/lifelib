# Development comparisons against the pinned handover

Each pair runs the matched control and the editable candidate in fresh processes. Times include projection and reduction. Recovery uses the median of paired warm minima ratios. A single pair gives a diagnostic only. No pair in this table earns confirmation credit.

| Product revision | Route | Mode | Workers | JIT | Pairs | H seconds | F seconds | Recovery |
|---|---|---|---:|---|---:|---:|---:|---:|
| S-fee | P | cpu | 1 | default | 1 | 0.7357 | 0.4456 | 165.1% |
| S-fee | P | cpu | 4 | default | 1 | 0.2972 | 0.1534 | 193.8% |
| S-fee | C | recursive | 1 | default | 1 | 7.2657 | 6.7940 | 106.9% |
| S-fee | P | recursive | 1 | default | 1 | 5.6455 | 5.0181 | 112.5% |
| S-fee | C | recursive | 4 | default | 1 | 3.0023 | 2.4488 | 122.6% |
| S-fee | P | recursive | 4 | default | 1 | 2.6298 | 2.8648 | 91.8% |
| amount2-2 | P | cpu | 1 | default | 1 | 1.3410 | 0.8846 | 151.6% |
| amount2-2 | P | cpu | 4 | default | 1 | 0.5614 | 0.4920 | 114.1% |
| amount2-2 | C | recursive | 1 | default | 1 | 8.5996 | 6.9458 | 123.8% |
| amount2-2 | P | recursive | 1 | default | 1 | 9.3271 | 9.8414 | 94.8% |
| amount2-2 | C | recursive | 4 | default | 1 | 3.5476 | 4.0304 | 88.0% |
| amount2-2 | P | recursive | 4 | default | 1 | 3.4521 | 3.1292 | 110.3% |
| base-2 | C | cpu | 1 | default | 1 | 3.3392 | 12.4788 | 26.8% |
| base-2 | J | cpu | 1 | default | 1 | 2.2882 | 7.3166 | 31.3% |
| base-2 | P | cpu | 1 | default | 1 | 1.5043 | 1.0120 | 148.7% |
| base-2 | P | cpu | 4 | default | 1 | 0.5794 | 0.4064 | 142.6% |
| base-2 | C | recursive | 1 | default | 1 | 12.9502 | 10.5580 | 122.7% |
| base-2 | J | recursive | 1 | default | 1 | 10.6772 | 10.3500 | 103.2% |
| base-2 | P | recursive | 1 | default | 1 | 10.2110 | 9.5769 | 106.6% |
| base-2 | C | recursive | 4 | default | 1 | 3.9807 | 4.2694 | 93.2% |
| base-2 | P | recursive | 4 | default | 1 | 4.3240 | 4.0840 | 105.9% |
| myga-base | C | cpu | 1 | default | 1 | 1.8543 | 2.0891 | 88.8% |
| myga-base | J | cpu | 1 | default | 1 | 1.4314 | 1.0601 | 135.0% |
| myga-base | P | cpu | 1 | default | 1 | 1.0860 | 0.4125 | 263.3% |
| myga-base | J | cpu | 4 | default | 1 | 0.5010 | 0.5883 | 85.2% |
| myga-base | P | cpu | 4 | default | 1 | 0.4056 | 0.1866 | 217.4% |
| myga-base | C | recursive | 1 | default | 1 | 9.9213 | 7.7949 | 127.3% |
| myga-base | J | recursive | 1 | default | 1 | 9.2538 | 8.7442 | 105.8% |
| myga-base | P | recursive | 1 | default | 1 | 9.2722 | 8.3413 | 111.2% |
| myga-base | C | recursive | 4 | default | 1 | 3.4012 | 2.4416 | 139.3% |
| myga-base | P | recursive | 4 | default | 1 | 2.6015 | 2.2830 | 114.0% |
| myga-transfer | P | cpu | 1 | default | 1 | 0.9782 | 0.4275 | 228.8% |
| myga-transfer | P | cpu | 4 | default | 1 | 0.3732 | 0.1778 | 209.8% |
| myga-transfer | C | recursive | 1 | default | 1 | 9.3123 | 6.1649 | 151.1% |
| myga-transfer | P | recursive | 1 | default | 1 | 5.2881 | 6.1509 | 86.0% |
| myga-transfer | C | recursive | 4 | default | 1 | 3.3125 | 2.6303 | 125.9% |
| myga-transfer | P | recursive | 4 | default | 1 | 2.5208 | 3.3729 | 74.7% |
| ulsg-base | C | cpu | 1 | default | 1 | 1.4600 | 1.9612 | 74.4% |
| ulsg-base | J | cpu | 1 | default | 1 | 1.1709 | 1.4597 | 80.2% |
| ulsg-base | P | cpu | 1 | default | 1 | 0.9002 | 0.3975 | 226.4% |
| ulsg-base | P | cpu | 4 | default | 1 | 0.2591 | 0.1434 | 180.8% |
| ulsg-base | C | recursive | 1 | default | 1 | 10.3652 | 7.6614 | 135.3% |
| ulsg-base | J | recursive | 1 | default | 1 | 9.9749 | 9.3769 | 106.4% |
| ulsg-base | P | recursive | 1 | default | 1 | 9.5413 | 9.3707 | 101.8% |
| ulsg-base | C | recursive | 4 | default | 1 | 3.2585 | 2.8737 | 113.4% |
| ulsg-base | P | recursive | 4 | default | 1 | 3.6486 | 3.6152 | 100.9% |

Failed attempts retained in this journal are excluded from ratios (0).
