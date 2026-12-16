# D · Direct composition

Run from this directory with Python 3.12 and NumPy.

```sh
python check.py && python holdout.py
```

The acceptance rule for VA is finite closing values and exact numeric equality for all held balances, depletion decisions, and the two shipped outputs av_pp and sa_pp_1 on each policy's projected horizon. Synthetic prices use the provisional 1e-6 absolute plus 1e-10 relative limit. Holdout outputs require exact equality and zero terminal survivors after maturity.

The independent implementation in direct.py (67 lines) carries each fund and one depletion flag. A premium purchase precedes withdrawal, growth and capped fee collection. The check adapter (91 lines) executes the trusted raw Projection formulas in round2/va-inputs with memoization. It supplies **external** net premium, withdrawal due, growth and fee due, which may themselves read recursive balances. This isolates the transition. It does not replace the VA rider engine or propagate a changed transition through its feedback. The transition state is linear in fund count and independent of projection length. The recursive test adapter retains history. Its timings cannot establish bounded worker throughput.

receipt.json records a passing run over 14,398 months, including delayed issue, and 9,252 month-end depleted states. The timer sums individual step calls with clock overhead, excluding driver preparation, checks and process startup. A ten-position synthetic case separately changes withdrawal and charge amounts through exhaustion. The direct asset probe prices three fixed cash-flow rows on two discount grids and checks six prices against scalar sums. It omits instrument construction and trading.

After freezing direct.py and check.py in frozen.sha256, the D implementer selected Term_US_SEC from the pinned library. The new requirement was to admit 5% anniversary conversions before lapse, including future issue and final maturity. holdout.py (76 lines including harness) compares a hand-composed transition against 14 extracted pinned Cells on six actual points under zero and stressed conversion, using synthetic monthly mortality and lapse. holdout.json records 6,932 policy-months across the two runs, with all six outputs equal. This required another transition. It gives no evidence that a compiler or other front end handles the holdout automatically. Selection was independent of the primary implementation, with the same person selecting and implementing the D holdout. No timed independent change gate is claimed.
