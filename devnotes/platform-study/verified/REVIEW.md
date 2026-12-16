# Independent replay and edit challenge

I ran `bash suite.sh smoke` from this directory in the shared Linux environment. It exited 0. My journal was `build/smokeoiay12d4`. This was a fresh generation and build in each case with GCC, O1, no LTO and one worker. Both workers matched the adjusted recursive evaluator exactly on 338,100 continuous and 371,910 discrete entries each. The baseline evaluator matched the shipped file and the edited evaluator matched edited raw recursion. Per-case wall times through verification were 9.464 s and 11.470 s. These include the recursive checks and exclude the other suite commands. Concurrent work and sample size preclude a timing rank.

I checked the edit separately from both formula evaluators. Starting with baseline worker output, add 1% of the premium two months earlier to expenses and subtract it from net cash flow from month 2 to each policy's last projected month. Across the two worker files 24 entries changed on 11 policies. The predicted file differed from actual at one coordinate by 2.84e-14. This is within the frozen tolerance and consistent with operation ordering. The dependency trial is credible for this edit. Most entries are unchanged, so entry count overstates coverage of the changed path.

## Blind requirement after the edit list was frozen

Require a one-unit opening account credit exclusively on contracts holding three positions. Change the raw Projection `av_pp` final line to `return total + (1.0 if t == 0 and subaccount_count() == 3 else 0.0)`. The shipped two-position book never triggers this. Require propagation to generated code or an explicit refusal to compile an out-of-date adjustment.

In two fresh temporary directories I called `experiment.stage(root, "va", "base")`, edited only the second formulas.json as above with json.dumps, then ran `python -E -s derive.py` in each. At review time both exited 0. Formula file SHA-256 changed from `ae18b3e318b4a9b04ecb2344863d6dffa867b5853096feb9c2a94a2146f0be1f` to `21b79c2a0405c003d5f2b7d7a63769279e927063beced7633e428f161b838144`. Both plan hashes were `e4c399839520b3c4333be94fb18c843c9c072ebed7ce4d0b8375ce4aa3cc6e6a`. The overlay replaced the entire edited Cell. This is a failure of revision fidelity before execution. Pin raw source hashes for adjusted Cells and reject drift until each transformation can be derived directly. The branch also needs a valid three-position valuation test before accepting automatic support.

## Decision

Keep the adjusted path as an experimental control for bounded edits. The worker's discrete comparison set comes from the candidate plan itself. A future regression could remove a discrete Cell from both checked sides. Freeze the required decision names and lane identifiers independently before using this as an acceptance gate. The smoke trial establishes neither general native authoring nor a winner across languages.
