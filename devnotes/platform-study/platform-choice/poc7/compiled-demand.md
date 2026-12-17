# Demand queries against compiled Python workers

The probe starts a fresh interpreter for each P recursive candidate. It checks the SHA256 of `identity.json` against the shipped F receipt in `evidence/portfolio.jsonl`, verifies each listed file before and after the probe and matches the effective source to both modes of `evidence/runs.jsonl`. It loads the existing compiled Projection extension with the incumbent loader. The loader prepares the input tables. No gather, full projection, loop worker, model rebuild or timing run is involved.

For the first policy, query `pols_if_at` at months 120, 3 and 120 with key 1 (BEF_DECR). Compare each result with the independent in-force column. Then query expenses twice at a month where the edit changes the result. The gold array digest must match the corresponding reference receipt. The probe requires exact reference zero and applies the study tolerance to nonzero values.

## Observations

Each of the six projections started with zero populated tags. Both repeated calls found their exact cache entry populated and added zero entries. No `net_cf` month was populated. Deleting the Projection item and requesting it again produced an empty set of tags.

| Case | New entries across five queries | Populated / total | Untouched Cells | Expense month | Expense |
|---|---|---|---|---|---|
| ulsg-base | 3383, 95, 0, 2106, 0 | 5584 / 173293 | 29 | 80 | 4.66737849 |
| S-fee | 3383, 95, 0, 2107, 0 | 5585 / 174651 | 29 | 80 | 4.72164005 |
| myga-base | 6193, 1, 0, 4, 0 | 6198 / 156449 | 38 | 0 | 4.16666667 |
| myga-transfer | 6193, 1, 0, 4, 0 | 6198 / 156449 | 38 | 0 | 4.35416667 |
| base-2 | 8217, 1, 0, 4, 0 | 8222 / 273937 | 88 | 2 | 16.69499488 |
| amount2-2 | 8217, 1, 0, 7, 0 | 8225 / 273937 | 87 | 2 | 2016.69499488 |

[Raw receipts](evidence/compiled-demand.jsonl) include the worker and gold digests, exact values, untouched Cell names and observed fills. The generated mx2cy wrappers test a scalar or indexed `_has_` tag before evaluating a formula and set that tag after storing its result. The probe counts transitions in these tags and infers hits from the requested tag before a call. It does not instrument the internal call graph. Untouched means every observed tag for the Cell remained clear. Object-based keyed helpers and power memo tables have separate storage outside this count.

This probe reads only the known CPython layout. It parses the generated C Projection struct, checks the computed size against the loaded type and copies the inline tag bytes without changing the object or following pointers. The C file is a local layout aid whose hash is recorded separately from the verified extension. Run only on trusted builds. A different ABI or generated layout needs separate inspection.

## Reproduction

From the PoC 7 directory, with RUN pointing to the scratch tree containing the six verified F builds and matching gold files, run the following commands. The first command checks the archived evidence offline. The other two regenerate and compare the observations.

```sh
python -m unittest compiled_demand_test
python -B compiled_demand.py --root "$RUN" > "$RUN/compiled-demand.jsonl"
cmp evidence/compiled-demand.jsonl "$RUN/compiled-demand.jsonl"
```

The two revisions of each product use different compiled extensions and effective sources. This establishes sparse access on those specific workers. The experiment does not exercise a live reference update, in-flight edit, rollback or invalidation within one loaded binary. Those require separate session evidence.
