# Fresh VA builds

Each row uses one independent O1 build and one shipped worker. Times are descriptive. Build includes staging, lowering and linking. No pass was timed for ranking. Changes are relative to shipped raw values at the specified tolerance.

| Revision | Changed entries | Policies | Continuous errors | Decision errors | Build s |
|---|---:|---:|---:|---:|---:|
| [base](receipts/fix-base.json) | 0 | 0 | 0 | 0 | 7.62 |
| [fee](receipts/fix-fee.json) | 3,824 | 1 | 0 | 0 | 8.47 |
| [withdrawal](receipts/fix-withdrawal.json) | 55,320 | 17 | 0 | 0 | 8.29 |
| [lag1](receipts/fix-lag1.json) | 24 | 11 | 0 | 0 | 7.51 |
| [lag2](receipts/fix-lag2.json) | 24 | 11 | 0 | 0 | 7.50 |
| [double](receipts/fix-double.json) | 24 | 11 | 0 | 0 | 7.69 |
| [guard](receipts/fix-guard.json) | 24 | 11 | 0 | 0 | 9.19 |
| [credit](receipts/fix-credit.json) | 6,125 | 23 | 0 | 0 | 7.67 |
| [three](receipts/fix-three.json) | 0 | 0 | 0 | 0 | 8.15 |
| [override](receipts/fix-override.json) | 90,654 | 20 | 0 | 0 | 7.39 |
| [restore](receipts/fix-restore.json) | 0 | 0 | 0 | 0 | 7.39 |
| [extra-upstream](receipts/extra-upstream.json) | 3,715 | 1 | 0 | 0 | 7.55 |
| [extra-credit](receipts/extra-credit.json) | 6,890 | 22 | 0 | 0 | 7.12 |
| [extra-two](receipts/extra-two.json) | 0 | 0 | 0 | 0 | 7.94 |

## Scalar probe seconds by helper factor

| Entry | ×1 | ×2 | ×3 |
|---|---:|---:|---:|
| [cpp](receipts/cpp.jsonl) | 0.053 | 0.047 | 0.046 |
| [py](receipts/py.jsonl) | 0.016 | 0.014 | 0.014 |
| [cs](receipts/cs.jsonl) | 3.363 | 2.824 | 3.401 |
| [jl](receipts/jl.jsonl) | 0.281 | 0.223 | 0.227 |
| [rs](receipts/rs.jsonl) | 0.110 | 0.055 | 0.055 |
| [codon](receipts/codon.jsonl) | 3.445 | 3.576 | 3.620 |
| [mojo](receipts/mojo.jsonl) | 1.008 | 0.927 | 0.957 |

Each observation includes writing source, launch, any compiler work and validation. Caches, drivers and startup boundaries differ. These do not measure recurring throughput or C5.
