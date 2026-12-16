# Fresh VA builds

Each row uses one independent O1 build and one shipped worker. Times are descriptive. Build includes staging, lowering and linking. No pass was timed for ranking. Changes are relative to shipped raw values at the specified tolerance.

| Revision | Changed entries | Policies | Continuous errors | Decision errors | Build s |
|---|---:|---:|---:|---:|---:|
| [base](receipts/fix-base.json) | 0 | 0 | 0 | 0 | 8.60 |
| [fee](receipts/fix-fee.json) | 3,824 | 1 | 0 | 0 | 7.63 |
| [withdrawal](receipts/fix-withdrawal.json) | 55,320 | 17 | 0 | 0 | 7.28 |
| [lag1](receipts/fix-lag1.json) | 24 | 11 | 0 | 0 | 8.88 |
| [lag2](receipts/fix-lag2.json) | 24 | 11 | 0 | 0 | 7.96 |
| [double](receipts/fix-double.json) | 24 | 11 | 0 | 0 | 7.28 |
| [guard](receipts/fix-guard.json) | 24 | 11 | 0 | 0 | 7.73 |
| [credit](receipts/fix-credit.json) | 6,125 | 23 | 0 | 0 | 8.54 |
| [three](receipts/fix-three.json) | 0 | 0 | 0 | 0 | 7.75 |
| [override](receipts/fix-override.json) | 90,654 | 20 | 0 | 0 | 7.61 |
| [restore](receipts/fix-restore.json) | 0 | 0 | 0 | 0 | 7.56 |
| [extra-upstream](receipts/extra-upstream.json) | 3,715 | 1 | 0 | 0 | 8.58 |
| [extra-credit](receipts/extra-credit.json) | 6,890 | 22 | 0 | 0 | 8.48 |
| [extra-two](receipts/extra-two.json) | 0 | 0 | 0 | 0 | 8.01 |

## Scalar probe seconds by helper factor

| Entry | ×1 | ×2 | ×3 |
|---|---:|---:|---:|
| [cpp](receipts/cpp.jsonl) | 0.080 | 0.057 | 0.046 |
| [py](receipts/py.jsonl) | 0.019 | 0.027 | 0.013 |
| [cs](receipts/cs.jsonl) | 3.350 | 3.368 | 3.574 |
| [jl](receipts/jl.jsonl) | 0.376 | 0.227 | 0.211 |
| [rs](receipts/rs.jsonl) | 0.168 | 0.073 | 0.112 |
| [codon](receipts/codon.jsonl) | 4.101 | 3.229 | 3.322 |
| [mojo](receipts/mojo.jsonl) | 3.161 | 2.545 | 2.654 |

Each observation includes writing source, launch, any compiler work and validation. Caches, drivers and startup boundaries differ. These do not measure recurring throughput or C5.
