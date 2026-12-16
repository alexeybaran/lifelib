# P replay and limits

Run from platform-choice with the PoC 4 Python requirements active. Use an absolute scratch root containing evaluator gold and books. Build both modes first with the common screen launcher. For direct runs, use a fresh destination every time. The alternate book requires the corresponding primary CPU run in the same tree. The evaluator is responsible for admitting the outputs.

```bash
export POC5_BOOKS="$RUN/books"
python p/run.py M-forward cpu "$RUN/screen/P/M-forward/cpu/report"
python p/order.py "$RUN"
python p/interactive.py "$RUN/gold"
python p/regressions.py "$RUN"
python p/package.py "$RUN" --isolate
bash p/isolate.sh "$RUN/p-iso" M-forward M-reverse myga-base myga-transfer
python p/audit.py "$RUN/p-iso" "$RUN"
```

The ordering audit requires both MYGA modes including U1. The repeated regression script builds old and repaired workers in private scratch. The two isolation commands require Linux user namespaces. The build audit also needs a merged /usr, Debian awk alternative, a venv, g++ and strace. Unset P6_BASELINE outside negative controls.

## Scope of the evidence

1. The adapter loads the exported Projection into a live modelx base space and applies model changes to its child. It reads the effective formulas and inherited reference values back before either path. Both make an out-of-order net cash flow query before projecting. The helper edits, effective model and untouched Cells are visible in scratch. The Python loader reuses the oracle's table reader and reference decoding. The live path never calls its policy evaluator. The C++ worker uses the earlier preview flags and reports aggregate status. Per-policy zeros are expanded after aggregate success. No release approval is written.
2. The modelx process drives the recursive report and the independent resident endpoint. The latter changes inherited assumptions and actual formula text. The common client checks point 6 at month 2, the entire padded portfolio after override, two simultaneously open processes, invalid type rejection and restoration. The new lags deliberately suppress the charge at month 2. That subtest alone cannot establish the exact later payment date. The returned process high-water mark cannot establish bounded retained memory. The client does no latency scoring.
3. In the baseline partial-function inliner, an elif could disappear when only the raising branch and final return were extracted. The normalizer folds simple return tails into lazy conditional expressions before the existing inliner checks dominance. The other repair maps a full-year withdrawal query to the closing month unless an early anniversary guard already limits execution. The affected expenses delay moves from 10 to 11. The running diagnostic stays separate. These transformations cover specific AST forms. Arbitrary equivalent guards, helper signatures and untested consumers still require qualification.
4. The regression checker retains failed internal flags separately from silent numeric disagreements. Primary and alternate reports must share a binary digest. The package check permutes policy-indexed arrays in Fortran order and checks against the same permutation of independent gold. The relocated runtime includes its own loader and dependencies. Isolation mounts only the runtime, input data, output folder and device filesystem. This tests local Linux execution on a compatible CPU. Redistribution, durable installation, startup comparisons and service packaging remain open.
5. The build audit mounts a private allowlist and empty output tree for each execution. The P3 model import opens three VA documents even for MYGA. The staged versions contain empty structures. Projection source, raw tables, constants, horizon metadata, emitters and runtime code remain available. No prior schedules, worker images or answer vectors are mounted. The trace captures opens and launches. The external comparison requires byte equality to the checked screen outputs, effective source, edited diff, plan and header. It records the isolated executable hash separately.

See [order and emitted formulas](../evidence/p-order.jsonl), [guard and annual results](../evidence/p-regressions.jsonl), [resident trace](../evidence/p-interactive.jsonl) and [package](../evidence/p-package.jsonl).

[Isolated runs](../evidence/p-isolated.jsonl) cover both modes for base, transfer and both order changes. The [staged inputs](../evidence/p-isolation.sha256) include no prior builds. Scratch paths are embedded in generated executables, and isolated executable hashes differed from screen hashes. This comparison establishes agreement of the checked outputs, plans and generated model headers. It does not establish a bit-reproducible executable.
