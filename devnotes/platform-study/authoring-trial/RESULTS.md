# Checked coverage

[Public index](evidence/public/accepted.json) binds the 63 native reports and 63 worker reports to individual receipts. Each row below passed through Python, Roslyn and Julia. Counts are changed continuous entries against the unedited control on the same book. The last two columns count mismatches at the two boundaries. Each check includes padding, exact zeros, finite values, IDs, 338,100 FP64 entries and 371,910 integer/decision entries. Each worker also matched 33,810 values of the actual bonus and lapse factor. The Julia native maximum absolute error was 1.22 × 10⁻¹¹ rounded up. The other native results and all integrated results were exact on the public data.

| Revision | Width | Changed | Policies | Native errors | Worker errors |
|---|---:|---:|---:|---:|---:|
| [base](evidence/public/oracle-base-2.json) | 2 | 0 | 0 | 0 | 0 |
| [lag1](evidence/public/oracle-lag1-2.json) | 2 | 24 | 11 | 0 | 0 |
| [lag2](evidence/public/oracle-lag2-2.json) | 2 | 24 | 11 | 0 | 0 |
| [month1](evidence/public/oracle-month1-2.json) | 2 | 24 | 11 | 0 | 0 |
| [month2](evidence/public/oracle-month2-2.json) | 2 | 24 | 11 | 0 | 0 |
| [amount1](evidence/public/oracle-amount1-2.json) | 2 | 24 | 11 | 0 | 0 |
| [amount2](evidence/public/oracle-amount2-2.json) | 2 | 24 | 11 | 0 | 0 |
| [quarter](evidence/public/oracle-quarter-2.json) | 2 | 0 | 0 | 0 | 0 |
| [quarter](evidence/public/oracle-quarter-3.json) | 3 | 3,824 | 1 | 0 | 0 |
| [quarterdoc](evidence/public/oracle-quarterdoc-2.json) | 2 | 0 | 0 | 0 | 0 |
| [quarterdoc](evidence/public/oracle-quarterdoc-3.json) | 3 | 3,824 | 1 | 0 | 0 |
| [credit](evidence/public/oracle-credit-2.json) | 2 | 0 | 0 | 0 | 0 |
| [credit](evidence/public/oracle-credit-3.json) | 3 | 6,125 | 23 | 0 | 0 |
| [credit](evidence/public/oracle-credit-4.json) | 4 | 0 | 0 | 0 | 0 |
| [withdrawal](evidence/public/oracle-withdrawal-2.json) | 2 | 55,320 | 17 | 0 | 0 |
| [current](evidence/public/oracle-current-2.json) | 2 | 55,320 | 17 | 0 | 0 |
| [guard](evidence/public/oracle-guard-2.json) | 2 | 24 | 11 | 0 | 0 |
| [preissue](evidence/public/oracle-preissue-2.json) | 2 | 24 | 11 | 0 | 0 |
| [override](evidence/public/oracle-override-2.json) | 2 | 90,654 | 20 | 0 | 0 |
| [restore](evidence/public/oracle-restore-2.json) | 2 | 24 | 11 | 0 | 0 |
| [fee](evidence/public/oracle-fee-2.json) | 2 | 3,824 | 1 | 0 | 0 |
| [h1](evidence/h1/oracle-h1-2.json) | 2 | 24 | 11 | 0 | 0 |
| [h2](evidence/h2/oracle-h2-2.json) | 2 | 0 | 0 | 0 | 0 |
| [h2](evidence/h2/oracle-h2-3.json) | 3 | 6,979 | 22 | 0 | 0 |

## What the cases distinguish

- At ID 4 month 74 the [fractional premium](evidence/public/oracle-amount1-2.json) pays 193.24641075617797 at 1%. Both helper forms and the direct lag agree across the book. The generated amount helper accepts f64. The month helper has a scheduled dependency. The [lag1](evidence/public/py-lag1.json) and [lag2](evidence/public/py-lag2.json) premium histories change from depth 1 to 2, using 2 and 4 slots respectively.
- Policy 6 month 2 cash flow rises from 268.649695 to 293.535887 only on the three-position challenge. The charge is 334.903853. Both body layouts work. Within a revision, the [same executable](evidence/public/cs-quarterdoc.json) ran shipped first. The [credit](evidence/public/jl-credit.json) changes nothing at widths two and four and changes 6,125 entries at width three. Width ten fails input validation.
- [Base](evidence/public/oracle-base-2.json) reads the closing month for 14,383 active lapse evaluations and checks 175 eligible bonus decisions. ID 1 month 120 looks ahead to 131, where a withdrawal removes the bonus and gives a 0.6 lapse factor. The delay becomes zero for the constant predicate. Current and false produce the same 20-column report, yet 166 prefix values differ. Compare [current](evidence/public/py-current.json) and [false](evidence/public/py-withdrawal.json). Consumer outputs alone would miss this error.
- [ID 23](evidence/public/native-py-preissue-2.json) remains outside cover at month 2. The positive revision leaves the partial function unevaluated. [Faults](evidence/faults.log) include the weaker guard, exact large ID, swapped input identities with equal output, exchanged result rows and precision substitution. [Python](py/check.json), [Roslyn](cs/contracts.json) and [Julia](evidence/public/native-jl-guard-2.json) provide native checks. Input refusal and wrong provisional reports quarantined by validation are both negative-test successes. Mutation logs use “safe refusal” for any rejection by the gate. They do not prove an external publishing service safe.
- [Change one](evidence/h1/accepted.json) and [change two](evidence/h2/accepted.json) each passed, followed by [63 pairs](evidence/h1/public-repeat.json) and [63 pairs](evidence/h2/public-repeat.json) respectively. These are nonblind only. The [MYGA challenge](transfer/README.md) passed arithmetic and failed integrated reuse for every route.

See [engineering journal](JOURNAL.md) for role separation, timeline, failures and limitations. Recheck archived receipts with `python verify_archive.py` from this folder. This audit cannot replace executing the trial.
