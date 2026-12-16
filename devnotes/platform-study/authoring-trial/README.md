# PoC 3 · authoring trial

[Decision](DECISION.md) · [Coverage](RESULTS.md) · [Timing](TIMING.md) · [Journal](JOURNAL.md) · [Transfer](transfer/README.md)

The full handover command below wraps the [frozen VA replay](replay.sh) with the post-freeze transfer, measurement and archive checks.

From the repository root in an isolated Linux checkout with trusted model code run

```bash
bash devnotes/platform-study/authoring-trial/run.sh
```

Use the [pinned layout](../next/env.sh) with Python 3.12.14, NumPy 2.3.5, SciPy 1.17.0, GNU g++ 14.2 OpenMP, SDK/dn/dotnet 10.0.405 and SDK/jl/bin/julia 1.13.4. Set SDK to an absolute writable directory (default /workspace/sdk). Allow several GB of temporary space. No live modelx dependency. The code at f67d8deb is inherited without changes. Controls write their usual scratch directories. All new trial builds run in fresh private directories. Never load untrusted models.

## Evidence contract

[Brief](BRIEF.md) and [manifest](manifest.json) fix the scope. The historical [audit](evidence/audit), [core](evidence/core.log), [controls](evidence/control) and [probe](evidence/probe) use the old semantics. The probe must find 6, 6, 0 and 3,824 errors. Its success earns no candidate credit.

[Python](py/README.md), [Roslyn](cs/README.md) and [Julia](jl/README.md) each execute the complete report in a resident process per book using native recursive code. Every case rematerializes effective definitions from the pin. Look for native-ROUTE-CASE-WIDTH.json under evidence/public for bindings, source, IDs and checked counts. ROUTE-CASE.json contains build, ABI, schedule (delay, depth, ring slots), binary and per-book results. oracle-CASE-WIDTH.json records independent controls, cash trace, prefix and consumer examples. Inspect the corresponding files in the replay work directory for generated headers, full plans and provisional binary data.

The bridge uses trusted Python function syntax as interchange. [Lowering](lower.py) stages the pin, drops all reviewed target replacements, copies the source scan's initial state and event into an existential prefix recurrence and redirects its two closing-month uses. The quarterly domain is mapped to successive months, the recursive edge to the previous distinct quarter, and position reads to bounded slots. The common planner derives actual iteration order, history and delays. Scalar key types now travel through export, precision analysis and C++ signatures. Partial helpers are substituted only under recognized guards. [Independent acceptance](independent.py) edits a separate pristine raw graph. [Worker](worker.py) checks 20 original FP64 columns, 22 Int64 decision columns and two extra FP64 consumer columns including padding. [Collector](collect.py) reopens every report before recording set acceptance. These are local trusted launcher manifests. The kernels do not independently authenticate a run. Replacing a trusted launcher or forging its records is outside the test.

## Limits fixed before reveal

The three ports share one product-specific compiler. It still knows the quarter clock and fee domain, annual closure and lookback contract, position layout and two partial-call shapes. The pinned surrounding graph has additional hand-written adjustments. The scan transformer assumes a canonical bounded existential loop and close-only consumers. It does not prove arbitrary source edits safe. The continuous and discrete checks are the publication boundary. The five-month truncation microtest exercises raw semantics only. Inheritance is simulated. The native adapters use different caches, source mappings and invalidation strategies. The source hash, plan, executable, schema and emitted IDs are assembled by a common launcher. There is no independent per-language deployment manifest or untrusted artifact admission service.

Four roles used separate agent contexts with common filesystem access. Holdouts count as nonblind. The third transfer commitment is f7073c6e1e97da0f3ac9e628858d2d4604b54a7a64dfff7a3c953741b579333d. The evaluator supplies only model edits, book and independent reference after freeze. [Challenge](challenge.py) runs each edit independently, reprojects public native cases, checks unchanged public definitions, reruns frozen executables and tests faults. No timing credit for parallel correctness work. [Batch](batch.py) is a separate exploratory check of each exact amount2 binary at one and four workers. No speed promotion on these O1 builds.
