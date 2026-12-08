"""Load a P0 capture of a Milestone I W1 run (written by capture.py; layout in MANIFEST.md).

    import loader
    cap = loader.Capture('/root/alm_build/m2/capture', 0)     # run 0
    cap.manifest            # dict (manifest.json)
    cap.log                 # replay.trade_log(R) of the run: the input of model/replay.py
    cap.monthly[t]          # month t: plan, trades, receipts, margin, liquidity, closing state
    cap.values[t][d]        # unit values of cohort d at close t: pv, pvc, pvd [npkg], lv [nleg]
    cap.books[d]            # the cohort's LegBook / FlowBook (unattached)
    cap.market, cap.liabilities, cap.universe, cap.pools   # path-level, shared by runs on path 0
    cap.ctx(t)              # the MarketContext of close t (node t + 1), rebuilt (needs almcore)
    cap.attached(d)         # cohort d's book attached to the set's labels and CSA table

Files are read when first used.  Pickles holding almcore objects (books, plans, market,
universe, pools, decision inputs, run_spec) need ``almcore`` importable: put a core tree on
sys.path first (``loader.use_core()`` does it with the tree the build was made from, or with
ALMCORE_SRC); the plain-data files (log, monthly, values, opening, liabilities, month_rows) need
only NumPy.
"""
import json
import os
import pickle
import sys
from functools import cached_property
from pathlib import Path

DEFAULT_ROOT = '/root/alm_build/m2/capture'


def use_core(src=None, compiled=True):
    """Make ``almcore`` importable: the core tree ``src`` (default ALMCORE_SRC, else the tree
    the Milestone I build was made from).  ``compiled``: through almcore_path (the compiled
    kernels of ALM_BUILD, default /root/alm_build/core1; its guard needs the matching tree),
    else the pure-Python sources (ALMCORE_PURE=1)."""
    src = src or os.environ.get('ALMCORE_SRC', '/home/user/alm_build/integ/devnotes/alm/core')
    if not compiled:
        os.environ['ALMCORE_PURE'] = '1'
    os.environ.setdefault('ALM_BUILD', '/root/alm_build/core1')
    if src not in sys.path:
        sys.path.insert(0, src)
    import almcore_path  # noqa: F401
    almcore_path.setup()
    return src


def _load(path):
    with open(path, 'rb') as f:
        return pickle.load(f)


class Capture:
    def __init__(self, root=DEFAULT_ROOT, run=0):
        self.root = Path(root)
        self.run = int(run)
        self.dir = self.root / f'run{self.run}'
        self.path_dir = self.root / 'path0'
        if not (self.dir / 'manifest.json').exists():
            raise FileNotFoundError(f'no capture of run {run} under {root} (run capture.py)')

    @cached_property
    def manifest(self):
        return json.loads((self.dir / 'manifest.json').read_text())

    # -- per run ------------------------------------------------------------------------
    @cached_property
    def log(self):
        return _load(self.dir / 'log.pkl')

    @cached_property
    def monthly(self):
        return _load(self.dir / 'monthly.pkl')

    @cached_property
    def values(self):
        return _load(self.dir / 'values.pkl')

    @cached_property
    def opening(self):
        return _load(self.dir / 'opening.pkl')

    @cached_property
    def month_rows(self):
        return json.loads((self.dir / 'month_rows.json').read_text())

    @cached_property
    def books(self):
        return _load(self.dir / 'books.pkl')

    @cached_property
    def plans(self):
        return _load(self.dir / 'plans.pkl')

    @cached_property
    def run_spec(self):
        return _load(self.dir / 'run_spec.pkl')

    @cached_property
    def decision_inputs(self):
        f = self.dir / 'decision_inputs.pkl'
        return _load(f) if f.exists() else {}

    # -- per path -----------------------------------------------------------------------
    @cached_property
    def market(self):
        return _load(self.path_dir / 'market.pkl')

    @cached_property
    def liabilities(self):
        return _load(self.path_dir / 'liabilities.pkl')

    @cached_property
    def universe(self):
        return _load(self.path_dir / 'universe.pkl')

    @cached_property
    def pools(self):
        return _load(self.path_dir / self.manifest['pools_file'])

    # -- helpers (need almcore) ---------------------------------------------------------
    def ctx(self, t, shock=-1):
        """MarketContext of close t (node t + 1); ``shock``: index into shock_list."""
        import almcore.marketlib as mkl
        m = self.market
        sh = mkl.Shock('none') if shock < 0 else m['shock_list'][shock]
        return mkl.make_context(m['set_info'], m['scen_path'], t + 1, sh, m['n_table'],
                                m['fixings'])

    def attached(self, d):
        from almcore import assetlib
        return assetlib.attach(self.books[d], self.market['set_info'], self.universe['csas'],
                               label=f'cohort {d}')

    @property
    def months(self):
        return range(self.manifest['v0'], self.manifest['last'] + 1)
