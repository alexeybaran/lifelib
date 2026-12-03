# ABS-3 — ABS on the core

Milestone C of the lifelib ALM programme (PLAN §13.4): ABS-2's loan-level ABS model as the
supplier of rows of the accepted core (CORE-1), through the supplied-rows contract alone.
The ABS reads the core's market contexts and shocks (ABS-2's rate model is dropped), its
tranche flows are valued by the core's leg kernel, and its tranches are held, sold, bought,
limited and hedged by both strategies with no ABS code in the portfolio.
Interfaces: [`INTERFACES.md`](INTERFACES.md). Results: [`REPORT.md`](REPORT.md).

```
abslib/       market rows from the core's contexts, tranche leg books and calibration, tapes, inputs
absmodel/     the model builder (core + ABS supplier), the Cells, export / trace / compile
tests/        fixture (T = 48, path 0 + the core's stress path), the gate's tests
bench/        parity (live / exported / compiled), W1-ABS, mutations, numbers for REPORT
results/      raw outputs (JSON lines) and the core changes' before / after evidence
```

## Build

As the core (`core/README.md`): `uv` venvs `~/.venv-alm` (3.13) and `~/.venv-alm-ft`
(3.14t) with numpy, pandas, scipy, Cython ≥ 3.3, setuptools, pytest, highspy, QuantLib,
psutil, openpyxl, editable modelx / modelx-cython (alexeybaran, branch
`claude/lifelib-asset-alm-library-s3l80l`) and this checkout; lifelib-assets at
`~/src/lifelib-assets`. Then

```bash
python build_ext.py        # core kernels + ABS-2's loanlib -> ~/alm_build/abs3/{core,loanlib}-<tag>-<source hash>
```

`import abs3_path` sets the paths (compiled kernels first; `ABS3_PURE=1` / `ALMCORE_PURE=1`
run the Python sources).

## Test

```bash
python -m pytest -q tests                 # 61 tests (+1 skip), live modelx, ~3 min
python bench/mutations.py                 # each mutation and the test that catches it
python bench/parity.py build DIR; python bench/parity.py check DIR   # live == exported == compiled
bash rerun.sh                             # everything above + W1-ABS, timed (REPORT)
```

## A worked example

```python
import abs3_path
from absmodel import build as B
from almcore.portfoliolib import RunSpec, StrategySpec, Position
from model import universe as U
import numpy as np

T = 48
ob = U.opening_book()
pos = Position(books=((0, ob), (-1, 'supplier')),
               units=(U.opening_weights() * 25e3, np.tile([25e3, 22e3, 8e3, 5e3], 2)))
specs = {0: RunSpec(horizon=T, opening=pos, strategy=StrategySpec('mandate'))}
m = B.build_model(horizon=T, specs=specs, flow_candidates=True, liabilities='annuity',
                  deals=B.make_deals(T, opening=((-1, 150, 11, (1, 1, .99, .97)),
                                                 (-2, 150, 12, (1, 1, .99, .97))),
                                     offers=(11, 23), n_new=100))
S = m.Path[0].Supplier
fb = S.flowbook(-1)                        # R, E, V, K of deal -1's four tranches
fb.V[:, 12], fb.K[:, 12]                   # value and risk as of node 12
S.Deal[-1].Node[12].views()                # the rates node 12 reads (base + 6 rate shocks)
S.Deal[-1].Wf.bal(24, 0)                   # the A1 balance after month 24 on the path
R = m.Path[0].Run[0]
R.cash(T - 1); R.decision(11)['flow_units']   # the optimiser bought tranches of deal 11
```
