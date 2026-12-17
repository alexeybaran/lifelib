# VA CPU profile diagnostics

Two **unscored** profiles use one worker, the original VA formula revision and 2,300 policies (100 repetitions of the 23-row shipped book). Neither is a matched timing pair. The [receipts](profiles.jsonl) retain the top eight sample locations per worker, hashes of the raw summaries and the independent totals checks.

| Worker | Observations | Maximum absolute error | Strict deviations |
|---|---|---:|---:|
| [Julia reuse](../evidence/cross-reuse/pairs.jsonl) | 1,652 snapshots. The largest self counts were 227 at `getindex`, 138 at `getproperty` and 89 at one `_setindex!` location. | 1.63e-8 | 0 |
| [C# prefix](../evidence/cross-prefix/pairs.jsonl) | Exclusive sampled thread time included 37.17% in `Projection.HotLoop`, 13.70% in `Buffer.ZeroMemoryInternal`, 11.86% in `Projection.MonthFastPart0` and 5.04% in `EH.DispatchEx`. | 0 | 0 |

Julia 1.13.4 sampled one additional warmed `cyclic!` call. The harness checked equality of the two preceding results and saved the second for independent validation. The sampled call itself has no saved output. The Julia receipt binds the staged inputs and generated report source, without a persisted machine-code image. The C# trace covers the entire invocation including startup, warmup and three passes. The worker checked stable results and reported zero fallbacks in 9,200 projections. Julia reported zero recoveries. Samples alone cannot identify the cause of an exception or quantify the benefit of changing a method. The profilers cover different intervals, so their percentages are unsuitable for ranking.

## Verify

From the PoC 7 directory in the study Python environment, run the archived binding check. This checks identities against the saved shipped and paired receipts. It does not recompute missing binaries.

```sh
python va_profile/verify.py
```

With the original scratch files, recompute both totals checks and rebuild the summary from the raw reports. The verifier validates the full VA gold digest, selects the first 20 benchmark fields and calls `incumbent.controls.verify_values` on all 14,700 aggregate entries in each file. The raw traces and generated code stay in scratch.

```sh
python va_profile/verify.py --run "$RUN" --julia "$RUN/jprofile23" \
    --csharp "$RUN/trace25/prefix" > "$RUN/va-profile-replay.jsonl"
cmp va_profile/profiles.jsonl "$RUN/va-profile-replay.jsonl"
```

## Collect fresh profiles

Follow the [study setup](../README.md) with RUN set to the parent workspace. Retain the checked [reuse and prefix builds](../TURBO.md). If preparing them anew, use the converter sources corresponding to the archived workers (Julia reuse at a03f8b88 and C# prefix at 4a69ddb6). Checkouts with different worker hashes require separate evidence. The verifier rejects build drift. Prepare once, without concurrent benchmarks.

```sh
./replay.sh reuse verify --route J --case base-2
./replay.sh reuse compare prepare --route J --case base-2 --mode cpu
./replay.sh prefix verify --route C --case base-2
./replay.sh prefix compare prepare --route C --case base-2 --mode cpu
```

Use Julia 1.13.4 on PATH or set STUDY_JULIA. Set DOTNET_ROOT to the study SDK location. If dotnet-trace is absent, install version 10.0.750501 with `dotnet tool install dotnet-trace --tool-path "$RUN/trace25" --version 10.0.750501`. DOTNET_TRACE may instead point to an existing absolute executable path.

```sh
bash va_profile/replay.sh julia "$RUN/va-profile-julia"
bash va_profile/replay.sh csharp "$RUN/va-profile-csharp"
```

Each command requires a fresh output directory and writes a verified receipt there. Sample counts and trace digests vary across invocations. The profiles never enter the timing journal.
