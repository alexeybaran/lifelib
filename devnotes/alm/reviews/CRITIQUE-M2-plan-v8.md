# Independent critique of plan version 8: findings and what was done

Reviewer: an independent agent that had not seen the plan before (2026-12-09). It spot-checked
fifteen figures of section 3 against records and raw files and found them correct; the
misstatements it found are in finding 3. Not checked by it: `p1/x02`, the `pc*` raw files,
`p1/x12` raw results, F2 identity files, harness and `m2opt` code.

| # | Severity | Finding | Disposition in version 9 |
|---|---|---|---|
| 1 | blocker | Gate 1 decided components whose evidence was scheduled after it | Cheap evidence moved before Gate 1 (phase P1c); components 3, 8, 9, 10, 12, 13 decided at Gate 2; 4 and 11 provisional at Gate 1 with reopening conditions |
| 2 | blocker | "Compiled" undefined; component 10's leaning contradicted T-2 and T-5 | Section 2a defines the three runtimes by what runs where; tolerance of v7 restored |
| 3 | major | Seven misstatements (funding share mixed two series; threads figure; stale kernel floor; "memory flat"; scaling table already done; budget sub-items do not sum and double count stresses; statistics and modes mixed) | Corrected in section 3 and in the run-time table rules; RUNTIME-BUDGET to be rebuilt from timers |
| 4 | major | T-3 at 2 % already fails (5.8 to 8 %) and shrinks as the loop gets faster | Absolute limits per decision and per funding month |
| 5 | major | T-2 partly trivial, partly unreachable, reference undefined | A target per part; reference run, policy settings, candidate set and statistic fixed |
| 6 | major | Breakdown leaves out between-decision policies, checkpoints, interpreter start; memo fill misplaced | Nine parts defined by timers that sum to wall clock within 3 % |
| 7 | major | Leaning for the shared table not supported; v7's adoption rule dropped silently | Rule restated; leaning "undecided" until `p1/f8` and F6 |
| 8 | major | Missing components: between-decision policies, market and scenario input, user-added instrument types, credit events and accounting basis, throughput over scenarios | Rows 16 to 20 added; scope proposals put to the owner at Gate 1 |
| 9 | major | Eight "still needed" items had no worker | Each assigned in section 6 |
| 10 | major | P2a and P2b not independent; more than two workers possible | Phases reordered; platform review counts as a worker |
| 11 | major | Assembly-style test too late; three overlapping fresh-worker exercises | Styles compared on stubs before the skeleton; R5 and one change scenario by one worker; Milestone I side dropped |
| 12 | major | Optimiser stack untested on real decisions; cold restart not bit-equal there (6.8e-8), warm against cold up to 1e-6 | Real decisions through the protocol before Gate 1; basis arrays mandatory in checkpoints of optimiser policies; REVIEWS corrected |
| 13 | major | Evidence for free-threaded Python and prebuilt binaries too thin | X13 widened; Windows and macOS stated as not testable here, with a proposal |
| 14 | major | Timing noise exceeds the decision band | Measurement protocol for gate figures |
| 15 | major | T-4 undefined for the run | Output memory flat; run memory bounded per path with a measured figure |
| 16 | minor | Two leanings were not choices | Defaults stated |
| 17 | minor | Reference assemblies: "Gate 1 selects" against "all built" | All built except as section 5 says |
| 18 | minor | No Milestone I baseline for simple rebalancing | Baseline named |
| 19 | minor | Largest open amounts omitted liability sensitivities and solver time | Added |
| 20 | minor | Evidence on paths that do not last; dependence on forked platform | Risks added; fallback without platform changes stated |
