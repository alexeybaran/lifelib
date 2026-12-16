# Rates computed from validated receipts

Rates in policies/s. Each unedited cell gives original worker → current worker (retention). Python uses the median of five paired time ratios. C# uses an unpaired original five-run median and a single new observation. Julia has one pair. No comparison to archived laptop rates enters the calculation.

| Book | Workers | C++ → Python-generated C++ | Original .NET → C# | Original Julia → Julia |
|---|---:|---:|---:|---:|
| VA | 1 | 5,545 → 6,052 (1.067) | 2,787 → 816 (0.293) | 4,278 → 227 (0.053) |
| VA | 4 | 20,117 → 21,195 (1.053) | 8,270 → 2,380 (0.288) | 11,091 → 699 (0.063) |
| MYGA | 1 | 13,655 → 13,821 (1.043) | 6,695 → 1,467 (0.219) | 10,257 → 602 (0.059) |
| MYGA | 4 | 39,591 → 39,925 (1.032) | 22,416 → 4,690 (0.209) | 30,751 → 1,742 (0.057) |
| ULSG | 1 | 15,665 → 13,996 (0.919) | 6,879 → 1,058 (0.154) | 10,731 → 448 (0.042) |
| ULSG | 4 | 57,751 → 53,903 (0.923) | 22,282 → 3,204 (0.144) | 33,888 → 1,168 (0.034) |

[Originals and Python](evidence/timing-originals.jsonl) · [C#](evidence/timing-cs-base.jsonl) · [C# quiet repeat](evidence/timing-cs-recheck.jsonl) · [Julia](evidence/timing-jl-base.jsonl)

| MYGA transfer | Python | C# | Julia |
|---|---:|---:|---:|
| W1 | 14,110 | 1,475 | 599 |
| W4 | 40,387 | 4,540 | 1,686 |

[Python](evidence/timing-transfer.jsonl) · [C#](evidence/timing-cs-transfer.jsonl) · [Julia](evidence/timing-jl-transfer.jsonl)

| 100,000 policies at W4 | Original C++ | Python-generated C++ | Original .NET |
|---|---:|---:|---:|
| VA | 16,935 | 22,200 | 8,423 |
| MYGA | 40,252 | 41,097 | 27,872 |
| ULSG | 54,740 | 47,046 | 21,427 |

[Scale observations](evidence/timing-scale.jsonl) are single samples. The native edited workers were not run at this scale. See [measurements](MEASUREMENTS.md) for all limitations.
