# CORE-1 — the asset / derivative / cash / portfolio core of the lifelib ALM

The reference core of the lifelib ALM programme (PLAN §12): market contexts, instruments as
packages of legs, rows supplied by Cell-modelled assets, cash and collateral accounts, the
portfolio recursion with an evolving universe of cohorts, one strategy interface (a rule that
sells and a mandate optimiser), liabilities through a lifelib product model, and the five
framework-neutral calls a regulatory layer builds on. Interfaces: [`INTERFACES.md`](INTERFACES.md).
Results and decisions traced: [`REPORT.md`](REPORT.md).

```
almcore/          scenariolib, marketlib, assetlib, portfoliolib, solverlib, mandate, aggregate
model/            the modelx model builder (build.py) and its Cells; export / compile; replay
frameworks/       regulatory data only (Bermuda SBA paths, as an example)
tests/            library tests, model tests (exported model), live-modelx tests
bench/            W1, cohorts / merging, parallel scenarios, parity
```

## Build

```bash
uv venv --python 3.13 ~/.venv-alm          # and ~/.venv-alm-ft with --python 3.14t
uv pip install numpy pandas scipy "Cython>=3.3" setuptools pytest highspy QuantLib psutil openpyxl
uv pip install -e ~/src/modelx -e ~/src/modelx-cython -e <this lifelib checkout>
# modelx and modelx-cython: alexeybaran/*, branch claude/lifelib-asset-alm-library-s3l80l
# lifelib-assets (BondPortfolio, schedules) cloned at ~/src/lifelib-assets
python build_ext.py                        # kernels -> ~/alm_build/core1/pkg (1 min)
```

`almcore_path` puts the compiled copy first and keeps it first (`almcore_path.setup()` after
any `sys.path` change; `ALMCORE_PURE=1` runs everything as Python). The pure-Python modules of
the copy are links to this tree and only the two kernels are compiled, so editing a module
needs no rebuild; adding a module does (`python build_ext.py`).
`tests/test_almcore.py::test_compiled_kernels_in_use` fails if a script silently imports the
Python kernels.

## Test

```bash
python -m pytest -q tests                  # 110 tests: library, mandate, model (exported T = 36), live
ALMCORE_PURE=1 python -m pytest -q tests/test_almcore.py
bash rerun.sh                              # tests + headline numbers from built artifacts
```

## A worked example (30 lines)

```python
import almcore_path                                     # compiled kernels first
from almcore.portfoliolib import RunSpec, StrategySpec, Position, Scaled, FromRun
from model import build, universe as U, views

T = 36
specs = {0: RunSpec(horizon=T),                                    # outer projection, the rule
         1: RunSpec(horizon=T, strategy=StrategySpec('mandate')),  # same with the optimiser
         2: RunSpec(horizon=T, v0=12, opening=FromRun(0, 0, 11))}  # forward view from node 12
m = build.build_model(horizon=T, specs=specs)

R = m.Path[0].Run[0]                          # path 0 (deterministic), run 0
for t in range(T):
    R.cash(t)                                 # the recursion, month by month
print(R.month_row(23))                        # cash, value, sales, margin, identities
print(R.decision(23)['plan'].buy_rows)        # what the strategy bought at the close of 23

F = m.Path[views.forward_id(0, 12)].Run[2]    # a run on the forward view from node 12
print(F.cash(T - 1), F.shortfall(T - 1))

L = m.Path[0].Liabilities
print(L.value(23, -1), L.sensitivities(23))   # liability value and five key rates (USD)

m.Path.path_ids = (0, 9001)                   # aggregate over paths (declared outputs)
res = m.Path.collect()
print(res.individual[9001].runs[0]['shortfall'][23], res.sum.shortfall[23])

Trial = build.derive_run(m, 'Trial', lambda b: None,          # a framework's funding trial
                         lambda: RunSpec(horizon=T_, opening=Scaled(amount=b)),
                         refs=dict(RunSpec=RunSpec, Scaled=Scaled, T_=T))
print(m.Path[0].Trial[2.0e6].cash(T - 1))
```

Monthly reinvestment between decisions is a strategy setting, e.g.
`StrategySpec('mandate', (('between', 'reinvest'),))`: the LP at its decisions, and each month
the liquidity above the target (`reinvest_target`, default 'next_decision') invested in the
decision's own purchases first and the SAA's representatives for the rest
(`reinvest_source`, default 'hybrid' since the owner's decision of 2026-12-03; 'saa' and
'decision' are settings, 'decision' not recommended -- INTERFACES.md).

**Your own strategy**: a subclass of `Strategy` with a `kind` and `decide(inputs) -> TradePlan`
(`plan_from_units(inputs, buy, sell)` builds the plan from units), registered with
`build_model(strategies={kind: class})`. The contract (what a strategy reads, returns, and what
the core does around it, what the model checks) is INTERFACES.md §4a; three examples are in
`tests/example_strategy.py` (equal weight, a barbell, a barbell with a par-swap overlay).
`python examples/user_strategy.py` runs a user's ladder strategy against the core's rule on a
small model in about 30 s.

## Run the measurements

```bash
python bench/parity.py build ~/alm_build/core1/small         # THE compiled model (~10 min):
                                                              # the T = 36 parity model, ranges
                                                              # declared to 600 months
python bench/w1_build.py ~/alm_build/core1/w1                 # export W1 (T = 600; no compile)
taskset -c 0 python bench/w1.py ~/alm_build/core1/w1 core_model_cy 0   # W1 compiled: the small
                                                              # model with W1's inputs bound
python bench/cohorts.py build ~/alm_build/core1/cohorts; python bench/cohorts.py run ... R
python bench/parallel.py build ~/alm_build/core1/par 600 5000  # then, under 3.14t:
ALMCORE_PATH=~/alm_build/core1/pkg314t python bench/parallel.py run DIR core_model W N
```

**One compiled model per model structure.** A model is compiled once, from a small model (the
parity model: 36 months, a toy book, the designed trace sample) with every range declared for
the largest case (600 months, any book size, any number of cohorts or decisions). A large model
of the same structure is exported only; `model.export.load(DIR, 'core_model_cy')` loads the one
compiled model (`$ALM_COMPILED`, default `~/alm_build/core1/small`) and binds the large model's
inputs to it -- every Reference holding data: horizon, books, templates, run specs, closes
(`model.compile.bind` / `load_bound`). A month beyond the declared ranges raises naming the Cell
and the range.
