# Julia route

From authoring-trial with the SDK environment active, run
`python jl/route.py /tmp/jl-case month1 override restore guard preissue`.
Use a fresh output directory. Set POC_BOOK to another VA input directory.
For edits put a complete set of methods in POC_EDITS/<case>.jl. Copy the
generated base.jl or month1.jl there and edit the Julia only. Include typed
parameters and a typed scalar return. The generated JSON, .bin, .i64 and .ids
are intermediate artifacts for validation by ../native.py.

The pinned native-study Julia VA port supplies the book, surrounding graph,
recursive policy caches and source methods. route.py materializes typed
revisions, including the unadjusted annual scan from annual.jl and original
consumer keys. The inherited wd_in_year runs only for prefix diagnostics.
The amount helper has a real Float64 argument outside the integer cache.
The identity accessor bypasses the inherited Float64 cache and is tested with
a large Int64. Editing any helper creates a new Julia method world.
The seven wrappers call the current task's world dynamically to avoid
recompiling the entire recursive graph on every helper edit. New projections
get separate Policy objects. Concurrent cooperative tasks replay two pinned
worlds on policy 6. The inheritance test simulates inheritance by materializing
only effective methods and changing Refs.

capture.jl binds the Julia syntax to native methods, captures assignment,
branch and loop syntax before expansion and records dispatch, inferred results,
call keys, nested guards, source lines and world changes. route.py prints the
supported expression subset as Python AST input to the shared compiler.
The common pass owns temporal bounds and memory sizing. Dispatch records
are signature lookups against the typed Cell catalog plus native execution,
not exhaustive inference of every possible runtime argument or all path
conditions. No claim for arbitrary Julia, aliasing, method piracy, stale
overloads in untrusted edits, or a persistent server. The library graph and
Julia host remain costs even with a common C++ emitter. The old 1% pattern
matcher is unused.

## Engineering journal, 16 Dec 2026 UTC

- 12:46:47–12:49:50 implemented capture, report and printer. The first
  smoke invocation did nothing because the CLI entry point had not yet
  been attached. A corrected smoke built base, quarterdoc and amount1.
  Base agreed with shipped within 1.19e-11 absolute maximum error.
- 12:49:50–12:51:47 repair. The initial resident approach invalidated
  callers on body redefinition. -O0 with inlining disabled still spent
  11.88 s projecting the next revision on a busy machine. Stopped the
  superseded full run after month1. Switched to -O1, dynamic boundary,
  identity bypass and pinned-world session checks. Intermediate five-case
  run had 69.08 s first projection and 0.49–1.02 s subsequent projections
  under contention. Julia 1.13 can warn about accessing newly introduced
  bindings in an earlier world during inspection. Future Julia versions
  require revalidation. These are engineering observations only.
- Validation and notes overlap the coordinator's suite. No independent
  agent billing or exact active/wait breakdown available. No packages
  installed beyond Julia and standard libraries. Inspect native fields
  for per-run binding, projection, compilation and revision evidence.
