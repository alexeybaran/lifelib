# Independent binary comparison

Run `python strict/test_check.py` from verified. The 22 JSON lines in evidence.jsonl
were produced with this command. Inputs are synthetic fault fixtures. The 23 × 20 × 735
VA layout uses claims_death at quantity 9 and separately checks all 22 discrete
channels per policy. The 1 bp and 25 bp probes each use two policies and 39 PVs
per policy. Their identical synthetic key values isolate checker behavior.
They do not measure finite-shock valuation accuracy.

Each trial declares the mandatory comparison set before generating either side
(see declare and emit in test_check.py). To compare another pair, run

    python strict/check.py manifest.json reference_dir candidate_dir

A producer writes only the declared binaries and receipt.json to its own directory.
The receipt binds the literal manifest bytes, observed policy IDs in output order,
observed shapes and dtypes, and file hashes. Each policy occupies one lane on axis
zero of per-policy arrays. Padding is forbidden. Use canonical little endian, C
order. Use separate files with exact=true for discrete quantities carried in
FP64, including statuses and decisions. All Boolean and integer files are exact.
Bump 0 denotes product comparisons. Bumps 1 and 25 require the complete risk triplet,
closes −1, 11, 23 in that order, base first then keys 0 through 11 for PV.
The manifest is trusted and must come from the run owner. Raw binaries cannot
prove their own dtype, row identity, or provenance. The two actual producers must
supply this metadata independently. The test generator simulates those receipts.

Exit 0 PASS requires every comparison to succeed. Exit 1 FAIL indicates numerical
differences beyond the frozen limit of 1e-6 + 1e-10 × |reference|, any nonzero
candidate on a reference zero, or an exact mismatch. Exit 2 INVALID includes
missing pairs, malformed data, unsupported parameters and nonfinite values.
A runner may record SKIP for omitted optional work or UNAVAILABLE for an absent
dependency before invocation. Neither qualifies a mandatory comparison.
Use alongside the original product checkers for any additional gates.

The unchanged historical precision_check.py in gpu-pilot/backends/precision
runs in a separate process for each pair. The legacy 0.5% time-zero total screen
accepted reversed keys, later values multiplied by ten, and offsetting policy PV
errors for **each** bump. Its VA screen also accepted a million-unit death spike
on a zero series, NaN there, and an absent pair of discrete files. The strict
comparison rejected every injected fault and accepted the three controls.
