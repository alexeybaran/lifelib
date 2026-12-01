# Response to CRITIQUE-v0.1

Orchestrator's disposition of each point, 2026-12-01. "Checked" means verified independently
against the branches, not taken from the review.

| Point | Disposition | Change in v0.2 |
|---|---|---|
| B1 W5 arithmetic used a run-off speed and omitted stress multipliers | Accepted. The prior figure was never re-measured here | PLAN §2.1 is now a range table with sources and "to be measured"; the "liability is the bottleneck" claim is withdrawn; X-COST builds the cost model |
| B2 SBA residual should be a no-borrowing condition | Accepted as the design default; the rule itself stays *unverified* until R1 | ARCH §4.7 uses a monotone feasibility predicate on minimum cash; C18 and H5/H6 added |
| B3 memory contract not deliverable | Accepted. Checked: clear cascades to dependents; collect releases only private items | ARCH §1 states both facts; §5 separates needed lifetime from what exists; window retention demoted; monthly risk matrices removed |
| B4 platform before evidence | Accepted | Wave 1 is baseline-only; P-SCOPE and P-EXT are conditional on H7 and H3 |
| B5 toolchain cannot test parallel claims | Accepted | free-threaded 3.14 venv added; protocol separates pinned single-thread and multi-worker runs; budgets restated for 4 cores |
| "No nested collect" wrong | Accepted. Checked in dv01 (`Valuation` calls `Actual.collect`) | ARCH §1 rewritten with the actual limits |
| Liability adapter reads outputs that do not exist | Accepted. Checked in `dv01_sec/model.py` | ARCH §4.4 is now an interface the adapter must provide; work is in X-SKEL |
| Sign conventions cancel by accident | Accepted | ARCH §2.1 fixes one convention |
| `cfunc` not callable from Python | Accepted | sketches use `ccall` at boundaries |
| `native_sources` copies are different types | Accepted | ARCH §6: one installed distribution; C12 lead is a wheel |
| Parameter `t` shadowing in inherited formulas | Accepted | naming rule in ARCH §2.1; valuation month is `v` |
| Missing blocks: scenario data model, credit, BSCR, fungible blocks, reporting | Accepted | added to ARCH §4 and §4.7, UC10, X-SCEN |
| A1 two-pass structure | Accepted as the **central structure to test**, not yet as a decision: values at arbitrary months are still needed for funding sales | ARCH §3; X-UNIT compares three pass-1 representations |
| A3 vectorise SBA paths; A5 proxies; A6 derivatives as legs | Accepted as alternatives | C11, C17, C9 |
| H2/H8/H9 already answered by prior work | Partly accepted. Prior answers predate the baseline, so the measurements stay, as inputs to decisions rather than as hypotheses with a foregone result | hypotheses renumbered and re-thresholded |
| Milestone gates not measurable; M6 bundled | Accepted | PLAN §6 |
