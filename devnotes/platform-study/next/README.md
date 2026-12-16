# Platform decision trial

[Decision](DECISION.md) · [Results](TABLES.md) · [Assessment](ASSESSMENT.md) · [Frozen tests](manifest.json) · [Original brief](TRIAL.md)

## Reproduction

Apply the supplied patch at the repository root of a clean lifelib worktree at 3521dcd880a83dc0454998d5a6ff3e2d5dab3893, or use this checkout. Only trusted formulas are supported. From the repository root run

```bash
bash devnotes/platform-study/next/replay.sh audit
bash devnotes/platform-study/next/replay.sh core
```

Audit rechecks the supplied receipts and disposable archive mutations. Core regenerates the controls, negative tests, standalone settlement repair, Python helper spike, 14 VA runs, raw sessions and fault probes. For the complete comparative replay replace core with all. This adds seven scalar probes and the pinned Julia and Roslyn trials. Run the separate post-freeze diagnostics from this folder with `python boundary.py`, `bash coefficient.sh`, `python identity.py` and `python preissue.py`. Each replay writes a fresh sibling directory and isolated builds below verified/build. Keep at least 2 GB free. The checkout needs no remote write access. No service is started.

Linux x86-64, Python 3.12.14 with NumPy 2.3.5 and SciPy 1.17.0, GNU tools and g++ 14.2 with OpenMP are sufficient for core. [Environment snapshot](receipts/environment.lock) records hardware, cgroup, CPU affinity, load, versions and SDK archive hashes. It includes unrelated preinstalled packages. The native run used the layout in [env.sh](env.sh). Set SDK to a writable directory containing the extracted .NET SDK 10.0.405 under dn, Julia 1.13.4 under jl, Rust compiler and std 1.90.0 under rs, Codon Linux x86_64 v0.20.8 under codon, and the PyPI packages mojo, mojo-compiler and mojo-compiler-mojo-libs 1.2.0 installed with --no-deps --target under mojo. Use a writable SDK/home. The local SDKs are outside the patch. No offline deployment claim.

## Reading the evidence

- The original implementation is unchanged. [Baseline controls](receipts/status) ran before the edits. [Regression driver](regression.py) stages each revision independently. The stored JSON records source, plan, header, binary and output hashes and the worker command result. The original smoke journal lives in [its log](receipts/suite.sh%20smoke.log). Temporary absolute paths in receipts identify the generating run.
- [Checks](checks.py) require the expected review, smoke and full CPU run lists, including book, worker count and multiplicity. On three altered archives the [old audit accepted all three](receipts/before.log). The expected failing ledger assertion comes last. [Settlement](settlement.py) patches only a disposable copy. It handles expiry and excludes swap principal. The scalar and batch PV each grow to 0.08 at 1.0308. [Independent cash ledger](ledger.json) checks both signs, next cash, fixed and floating principal and no second payment.
- [Scalar screen](screen.py) calls native fee definitions through explicit loops. [Python VA spike](spike.py) edits only the helper on its second pass. [Native probes](native.sh) copy the pinned projects. [Discriminating edits](discriminate.py) add helpers to the model snippets. The recorded Julia harness parse error was corrected before using the result. The first .NET run needed a writable home and temporary directory. Mojo warned about unavailable crash reporting.
- [Repair](repair.py) reuses the planner and position loop, propagates the final fold expression, maps quarterly recursion to a carry and specializes a constant annual predicate. [Guard handling](lazy.py) inlines a pure return under a syntactically matching bound. No manual digest approval. The first run failed on eager evaluation and missing return_first_mths. See [first status](receipts/fix-status), [retry](receipts/retry-status), [final checks](receipts/checked-status) and [extra tests](receipts/extra-status). Historical errors are preserved as first-*.err. The initial/ directory predates the stronger decision and ID checks.
- [Acceptance](acceptance.py) uses the raw Cells for 21 discrete columns and reconstructs the extra annual prefix from withdrawal events or the constant-false specialization. The C++ host emits input IDs separately. The harness checks continuous and discrete files, all padding, exact zeros, finite values, shape and dtype. The host still relies on the harness for schema and revision metadata. This is a material gap. Wall in each JSON ends before the extra independent decision pass. Build includes preparation through linking. Neither is a scored feedback time.
- [Fault probes](faults.py) include a freshly built FP32 substitution, changed helper, out-of-domain metadata and invalid history. [MYGA C](flags.py) quarantines the outputs and diagnoses the source by replaying the oracle. [Raw sessions](sessions.py) use 100 synchronized evaluations each, with selected evidence retained. The accounting check expands the charge and benefit totals. A first draft attempted to query output aliases as Cells. The final script calls claims by benefit type.

[Source diffs](receipts/sources.diff) were extracted from 20 original staging directories by matching binary SHA-256, then verifying the exact input and header digest. The file also records the linked libraries and generated file list. After a fresh run, use `python inventory.py` from its new directory while the staging directories still exist. The override changes refs.json, with its construction in regression.py. No stored receipt or expected answer is a generation input.

## Repeatability

A second `bash replay.sh all` completed with exit 0. See the [second tables](receipts/replay/TABLES.md) and [cross-run checks](receipts/repeat.log). Run `python compare_runs.py receipts/replay` here to check the selected fields, scalar observations and traces. Binary digests can vary with absolute staging paths. The comparison includes source, plan, generated model header and numerical output digests. Both runs used the same host and implementer.
