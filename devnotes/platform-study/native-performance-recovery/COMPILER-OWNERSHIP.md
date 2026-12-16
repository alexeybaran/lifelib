# Compiler ownership

The [source inventory](evidence/ownership.jsonl) is generated from the candidate build entry points and the reused fixture and oracle files. Reproduce it from the lifelib root with `python devnotes/platform-study/native-performance-recovery/inventory.py`. The line counter reports physical lines and nonblank lines after dropping line-leading comments and common multiline comment blocks. Its declaration count covers explicit type, module and function declarations it recognizes. Field, method and expression counts need language syntax analysis for exact totals. The `--generated` option counts emitted source without folding it into maintained code.

## C#

Roslyn binds native methods before rewriting. The compiler records method symbols and call-site source locations. Typed memo entry points wrap the existing method bodies. Dense caches have a typed sparse overflow path for exact out-of-range keys. The scheduled emitter specializes finite key domains, extracts relative and absolute dependency times, solves producer order and uses typed slots, rings or tables. The authored source and the typed input boundary still own financial calculations and book shape. The scheduler owns guard, retiming and lifetime proofs.

The `legacy`, `sparse`, `mono` and `dense` recursion variants permit removal of closure allocation, the legacy active-key set and some dictionary lookups without changing declarations. Run the same revision and selected report with `CS_CACHE` set consistently at compilation and execution. Compare the [actual memo fill disassembly](cs/evidence/premiums.jit.txt) and [query receipt](cs/evidence/expense-query.jsonl). The first query exercises misses and the repeat exercises a single cached result. Its elapsed time alone cannot estimate full-book speed.

The remaining custom compiler work includes classification of Cell parameters, proof of some finite bounds, traversal into authored helper methods, offset inference and the scheduled storage layout. Roslyn still owns overload resolution, conversions, lexical scope and numerical typing. See the [lag-13 model-only edit](cs/new3.patch) and [dormant helper edit](cs/new4.patch) for relevant changes to the authored source and the [poisoned schedule runs](cs/evidence/schedule-poison-verification.jsonl) for executable separation between recursion and loop.

## Julia

The recursive path captures native syntax and emits typed methods specialized on the current model. Compact typed epoch banks cache bounded keys and a typed tuple dictionary retains sparse keys. The query boundary chooses a fresh module so a replaced method signature cannot dispatch to the previous revision. The loop separately rewrites reachable Cell reads to ordered typed state. Julia owns native expressions, arithmetic and dispatch for retained helper calls. The planner owns graph discovery, finite key specialization, annual and monthly clocks, retiming and history allocation.

Automatic scheduling still requires explicit rejection when bounds or a safe execution order cannot be proved. The typed cache is independent of the planner and can be verified without compiling scheduled bodies. The evidence should be compared at equal report coverage, including guarded future-year inputs and position widths up to four. Prepared control generation is external to this candidate and excluded from its custom compiler count.

## Scope of the comparison

Both implementations reuse the original data supplements and contract. The inventory includes them as maintained dependency files and counts native model formulas separately. `replay.sh`, the evaluation harness and the timing control adapter are shared experiment tooling. Model-only edits carry native source additions. A faster cache without equivalent coverage or a smaller compiler that refuses an existing contract case still needs separate evidence before it can guide a platform choice.
