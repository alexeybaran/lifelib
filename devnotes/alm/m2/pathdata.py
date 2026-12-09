"""Path-level inputs of the step, from a P0-style capture (no modelx).

``PathData`` is what every run on one path shares: the scenario set's labels, the market
contexts (rebuilt bit-equal from the captured ingredients), cash accrual and FX, liability
payments and the liability figures at the valuation closes, the CSA table, the opening book and
its receipts table, the struck candidate pools by decision month, and (for monthly
reinvestment) the candidate templates.  ``month_inputs(t)`` is the per-month record the step
reads (X1-SPEC §2); contexts are built by ``prepare()`` before any clock starts.
"""
from __future__ import annotations

import pickle
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

import env

env.setup()

from almcore import assetlib  # noqa: E402
import almcore.marketlib as mkl  # noqa: E402
import loader  # noqa: E402  (p0/capture/loader.py)

J = 5                                     # key tenors per currency (build.py: J=5)
KR_COLS = tuple(range(10))                # (currency, key) columns of decisions (build.py)


@dataclass
class MonthInputs:
    """What month t's step reads from the path (X1-SPEC §2).  Lazy items (shocked contexts,
    pools, liability figures) are read through ``path``."""
    t: int
    ctx: object
    acc: np.ndarray
    fxv: np.ndarray
    pay: np.ndarray            # [C] liability payment (reporting currency only)
    date: int
    is_decision: bool
    path: object = field(repr=False, default=None)


class Capture(loader.Capture):
    """loader.Capture with runs named by a string ('run2x', 'runberm') as well as by id."""

    def __init__(self, root=env.CAPTURE, run=0):
        if isinstance(run, int) or str(run).isdigit():
            super().__init__(root, int(run))
            return
        self.root = Path(root)
        self.run = str(run)
        self.dir = self.root / (self.run if self.run.startswith('run') else f'run{self.run}')
        self.path_dir = self.root / 'path0'
        if not (self.dir / 'manifest.json').exists():
            raise FileNotFoundError(f'no capture {run} under {root}')


class PathData:
    def __init__(self, root=env.CAPTURE, run=0, horizon=None):
        self.cap = cap = Capture(root, run)
        man = cap.manifest
        m = cap.market
        u = cap.universe
        self.info = m['set_info']
        self.scen_path = m['scen_path']
        self.fixings = m['fixings']
        self.n_table = m['n_table']
        self.shock_list = list(m['shock_list'])
        self.shock_names = list(m['shock_names'])
        self.csas = u['csas']
        self.codes = u['codes']
        self.defaults = dict(u['strategy_defaults'])
        self.C, self.REP, self.NS = int(man['C']), int(man['REP']), int(man['NS'])
        self.T = int(man['T']) if horizon is None else int(horizon)
        cur = self.info.currencies
        self.csa_ccy = np.asarray(self.csas.ccy(cur))
        self.csa_rate_ccy = np.asarray(self.csas.rate_ccy(cur))
        self.acc = {int(t): np.asarray(v) for t, v in m['acc'].items()}
        self.fxv = {int(t): np.asarray(v) for t, v in m['fxv'].items()}
        self.date = {int(t): int(v) for t, v in m['date'].items()}
        L = cap.liabilities
        self.payment = {int(t): float(v) for t, v in L['payment'].items()}
        self.closes = tuple(sorted(int(c) for c in L['closes']))
        self.liab_flows = {int(c): np.asarray(v) for c, v in L['expected_flows'].items()}
        self.liab_val = {int(c): float(v) for c, v in L['value'].items()}
        self.liab_kr_ = {int(c): np.asarray(v) for c, v in L['kr'].items()}
        self.n_risk = len(self.shock_list) - 2      # 17 risk shocks; the 2 named stresses follow
        self._ctx = {}
        self._ctx_sh = {}
        self._pools = None
        self._templates = None
        self._opening = None
        self._opening_R = None
        self._risk_plan = None

    # ---- market ---------------------------------------------------------------------------
    def ctx(self, t):
        c = self._ctx.get(t)
        if c is None:
            c = self._ctx[t] = mkl.make_context(self.info, self.scen_path, t + 1, mkl.Shock('none'),
                                                self.n_table, self.fixings)
        return c

    def ctx_shock(self, t, j):
        k = (t, j)
        c = self._ctx_sh.get(k)
        if c is None:
            c = self._ctx_sh[k] = mkl.make_context(self.info, self.scen_path, t + 1,
                                                   self.shock_list[j], self.n_table, self.fixings)
        return c

    def drop_shocked(self, t=None):
        """Release shocked contexts (of close t, or all)."""
        if t is None:
            self._ctx_sh.clear()
        else:
            for k in [k for k in self._ctx_sh if k[0] == t]:
                del self._ctx_sh[k]

    def shock_index(self, name):
        return self.shock_names.index(name)

    def risk_plan(self):
        if self._risk_plan is None:
            self._risk_plan = assetlib.RiskPlan(self.shock_list[:self.n_risk], self.info)
        return self._risk_plan

    def liab_payment(self, t):
        out = np.zeros(self.C)
        out[self.REP] = self.payment[t]
        return out

    def month_inputs(self, t, run_spec):
        return MonthInputs(t=t, ctx=self.ctx(t), acc=self.acc[t], fxv=self.fxv[t],
                           pay=self.liab_payment(t), date=int(self.ctx(t).date),
                           is_decision=bool(run_spec.is_decision(t)), path=self)

    def prepare(self, months, run_spec):
        """Month inputs of ``months`` (contexts built now: before any clock)."""
        return {t: self.month_inputs(t, run_spec) for t in months}

    # ---- liabilities (one-way) ------------------------------------------------------------
    def floor_close(self, t):
        return max(c for c in self.closes if c <= t)

    def liab_value(self, c):
        return self.liab_val[c]

    def liab_kr(self, c):
        return self.liab_kr_[c]

    def expected_flows(self, c):
        return self.liab_flows[c]

    def liab_ladder(self, c, edges):
        f = self.liab_flows[c]
        out = np.zeros((self.C, len(edges)))
        cum = np.concatenate([[0.0], np.cumsum(f)])
        for b, e in enumerate(edges):
            out[self.REP, b] = cum[min(int(e), len(f))]
        return out

    # ---- books ----------------------------------------------------------------------------
    def attach(self, book, label='book'):
        return assetlib.attach(book, self.info, self.csas, label=label)

    def opening_book(self):
        if self._opening is None:
            self._opening = self.attach(self.cap.universe['opening_book'].with_origin(0),
                                        'opening book')
        return self._opening

    def opening_R(self):
        if self._opening_R is None:
            self._opening_R = assetlib.receipts(self.opening_book(), self.fixings, 0, self.T)
        return self._opening_R

    def receipts_table(self, book):
        # F8: cached on the attached book (a path-level table: instrument and path only)
        R = getattr(book, '_m2_R', None)
        if R is None:
            R = assetlib.receipts(book, self.fixings, 0, self.T)
            try:
                object.__setattr__(book, '_m2_R', R)
            except (AttributeError, TypeError):
                pass
        return R

    def pool(self, dm):
        """(attached struck pool, derivative strike cost per unit) at decision dm."""
        if self._pools is None:
            self._pools = self.cap.pools
            self._pool_att = {}
        a = self._pool_att.get(dm)
        if a is None:
            p = self._pools[dm]
            a = self._pool_att[dm] = (self.attach(p['book'], f'candidates at node {dm + 1}'),
                                      np.asarray(p['dcost']))
        return a

    def template(self, dm):
        """The candidate template of decision dm (unstruck; monthly reinvestment)."""
        if self._templates is None:
            with open(self.cap.path_dir / 'templates.pkl', 'rb') as f:
                self._templates = pickle.load(f)
        return self._templates[dm]

    def drop_pool(self, dm):
        if self._pools is not None:
            self._pool_att.pop(dm, None)
