# Exported Projection route

Run from authoring-trial with assertions enabled.

```bash
python py/check.py | diff - py/check.json
python py/route.py /tmp/py-revisions $(python -c 'import json;print(json.load(open("manifest.json"))["cases"])')
```

Set POC_BOOK to a VA input directory for a different position fixture. The schema and projection lengths remain pinned. Each revision writes the effective Python source and binding observations to CASE.json, the native report to CASE.bin (23 × 20 × 735 little-endian FP64), diagnostic decisions to CASE.i64 (23 × 22 × 735 little-endian signed integers in contract order), and policy IDs to CASE.ids. The native run uses verified/oracle.Model as a recursive interpreter with **candidate** code and assumptions. This reuses the reference runtime and limits independence. It consumes no precomputed answers. Live modelx was unavailable in the Python environment and was outside this exported-model variant.

For an evaluator edit add an elif for the new case above the final fallback in model.py definitions. Set cells[name] to the full annotated Python function or modify an inherited definition there. Bind a helper by calling it directly from the edited Cell. Root definitions come from the pinned export with signatures taken from types.json. Helper annotations are authored. The source positions in bind.py refer to these effective definitions after normalization. Integer tags refer to Python int and require an Int64 range at interchange. Boolean arguments must match exactly. Type evidence for external Cells comes from the export's observed tags, with point_id declared explicitly. Guard and call lists are syntactic. Relative bounds apply only to recognized keys and use the VA anniversary contract. The binder is a small trusted subset without full path analysis. History safety and code generation belong to the shared lowerer.

One interpreter loads the book once and discards memoized values on revision changes. Inheritance is simulated with dictionary overlay. check.py overlaps two isolated sessions and restores serialized source and refs. Annual diagnostics run the same predicate with the explicit range end additionally limited to t + 1. The actual annual consumers continue to see the full scan. This projection assumes an ascending monthly scan and the shared VA book layout.

## Journal, 16 Dec 2026 UTC

- 12:46:57–12:48:36 inspected exports, implemented revision builder, type checker and native execution. Importing modelx failed (module absent). First pass executed all 17 shipped continuous reports in one interpreter. Both helper forms agreed bytewise at each rate. Withdrawal and current also agreed on continuous reports, so those alone do not distinguish the edit.
- 12:48:36–12:50:00 added negative, concurrency and restore tests, replaced assumed integer keys by exported argkinds and added native decisions and IDs. Base prefix digest matched the previous unedited decision control. Current and false produced different decision digests. The weakened guard failed in partial_fee line 3 for policy 6 month 1 as intended. See check.json.
- Approximately 3.5 minutes wall through documentation including overlapping tests, under 10 seconds blocking on test completion. No active-time or monetary cost meter. No comparative timing. Model construction and edits are in model.py. bind.py is the compiler extension, route.py the native bridge and VA diagnostics, check.py the tests. The original model and recursive runtime are reused. The shared C++ worker and lowerer are counted outside this directory.
