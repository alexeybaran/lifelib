"""The two other protocol alternatives, built as adapters so they can be measured on the same
standard form:

* S3 ``cvxpy``: delegate to CVXPY's solver interface (CVXPY canonicalises the problem on every
  call, then calls Clarabel, HiGHS or SCIP).
* S4 ``subprocess``: the solver runs in another process; the standard form and the warm state
  are pickled across a pipe.  ``mode='persistent'`` keeps one worker process (one per thread);
  ``mode='spawn'`` starts a fresh interpreter per solve (a solver executable called per
  decision).
"""
import multiprocessing as mp
import pickle
import subprocess
import sys
import time

import numpy as np

from ..protocol import Backend, Capabilities, SolverResult, WarmStart, register, BACKENDS

# ------------------------------------------------------------------------------- S3: CVXPY

try:
    import cvxpy as cp
    _CVXPY = True
except ImportError:                      # pragma: no cover
    _CVXPY = False


@register
class CvxpyBackend(Backend):
    name = 'cvxpy'
    caps = Capabilities(lp=True, qp=True, milp=True, miqp=True, duals=True, basis=False,
                        primal_dual_start=False, iis=False, farkas=False)
    version = getattr(cp, '__version__', '') if _CVXPY else ''
    SOLVER = dict(lp='HIGHS', qp='CLARABEL', milp='HIGHS', miqp='SCIP')

    @staticmethod
    def available():
        return _CVXPY

    def _solve(self, sf, warm, *, time_limit, want_warm, explain):
        t0 = time.perf_counter()
        m, n = sf.shape
        integer = sf.integrality is not None and bool(np.any(sf.integrality))
        if integer:
            ii = np.nonzero(np.asarray(sf.integrality) == 1)[0]
            x = cp.Variable(n, integer=[(int(i),) for i in ii])
        else:
            x = cp.Variable(n)
        lo, hi = sf.row_lo, sf.row_hi
        eq = np.isfinite(lo) & np.isfinite(hi) & (lo == hi)
        up = np.isfinite(hi) & ~eq
        dn = np.isfinite(lo) & ~eq
        cons, which = [], []
        A = sf.A.tocsr()
        for mask, kind in ((eq, 'eq'), (up, 'up'), (dn, 'dn')):
            idx = np.nonzero(mask)[0]
            if not len(idx):
                continue
            Ai = A[idx]
            if kind == 'eq':
                cons.append(Ai @ x == hi[idx])
            elif kind == 'up':
                cons.append(Ai @ x <= hi[idx])
            else:
                cons.append(Ai @ x >= lo[idx])
            which.append((idx, kind))
        bl, bu = np.isfinite(sf.col_lo), np.isfinite(sf.col_hi)
        if bl.any():
            cons.append(x[np.nonzero(bl)[0]] >= sf.col_lo[bl])
        if bu.any():
            cons.append(x[np.nonzero(bu)[0]] <= sf.col_hi[bu])
        obj = sf.c @ x + sf.c0
        if sf.Q is not None and sf.Q.nnz:
            obj = obj + 0.5 * cp.quad_form(x, cp.psd_wrap(sf.Q))
        prob = cp.Problem(cp.Minimize(obj), cons)
        pc = sf.pclass
        solver = self.options.get('solver', self.SOLVER[pc])
        t_build = time.perf_counter() - t0
        t1 = time.perf_counter()
        try:
            prob.solve(solver=solver, verbose=False)
        except cp.error.SolverError as e:
            return SolverResult('error', diagnosis=dict(exception=repr(e), build=t_build))
        secs = time.perf_counter() - t1
        st = prob.status
        status = {'optimal': 'optimal', 'infeasible': 'infeasible', 'unbounded': 'unbounded',
                  'optimal_inaccurate': 'inaccurate'}.get(st, 'error')
        r = SolverResult(status, seconds=secs, options_used=dict(solver=solver))
        stats = prob.solver_stats
        r.diagnosis.update(cvxpy_build=t_build, cvxpy_status=st,
                           solver_seconds=getattr(stats, 'solve_time', None),
                           canonicalise=secs - (getattr(stats, 'solve_time', None) or 0.0))
        if x.value is not None:
            r.x = np.asarray(x.value, float)
            r.obj = sf.objective(r.x)
            r.row_activity = sf.A @ r.x
            if not integer:
                rd = np.zeros(m)
                for (idx, kind), c in zip(which, cons):
                    dv = c.dual_value
                    if dv is None:
                        continue
                    rd[idx] += (-1.0 if kind in ('eq', 'up') else 1.0) * np.asarray(dv)
                r.row_dual = rd
        return r


# ------------------------------------------------------------------------------- S4: subprocess

def _strip(sf):
    """The picklable part of a standard form (names are callables of the layer)."""
    import dataclasses as dc
    return dc.replace(sf, row_name=None, col_name=None)


def _worker(conn):
    from m2opt.protocol import BACKENDS as B
    from m2opt import backends  # noqa: F401
    while True:
        try:
            msg = conn.recv_bytes()
        except EOFError:
            break
        if not msg:
            break
        name, opts, sf, warm, tl = pickle.loads(msg)
        r = B[name](**opts).solve(sf, warm, time_limit=tl)
        conn.send_bytes(pickle.dumps(r, protocol=5))


_SPAWN_SRC = r'''
import sys, pickle
sys.path.insert(0, sys.argv[1])
from m2opt.protocol import BACKENDS
from m2opt import backends
name, opts, sf, warm, tl = pickle.load(sys.stdin.buffer)
r = BACKENDS[name](**opts).solve(sf, warm, time_limit=tl)
sys.stdout.buffer.write(pickle.dumps(r, protocol=5))
'''


@register
class SubprocessBackend(Backend):
    """``inner``: the adapter run in the other process (default 'highs')."""
    name = 'subprocess'
    caps = Capabilities(lp=True, qp=True, milp=True, miqp=True, duals=True, basis=True,
                        mip_start=True, iis=True, farkas=True)
    version = ''

    @staticmethod
    def available():
        return True

    def __init__(self, inner='highs', mode='persistent', **options):
        super().__init__(**options)
        self.inner, self.mode = inner, mode
        self._proc = self._conn = None

    def check(self, sf):
        BACKENDS[self.inner](**self.options).check(sf)

    def _root(self):
        import os
        return os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

    def _start(self):
        ctx = mp.get_context('spawn')
        a, b = ctx.Pipe()
        sys.path.insert(0, self._root()) if self._root() not in sys.path else None
        self._proc = ctx.Process(target=_worker, args=(b,), daemon=True)
        self._proc.start()
        self._conn = a

    def close(self):
        if self._conn is not None:
            self._conn.send_bytes(b'')
            self._proc.join(5)
            self._conn = self._proc = None

    def _solve(self, sf, warm, *, time_limit, want_warm, explain):
        t0 = time.perf_counter()
        payload = pickle.dumps((self.inner, self.options, _strip(sf), warm, time_limit),
                               protocol=5)
        t_pickle = time.perf_counter() - t0
        if self.mode == 'persistent':
            if self._conn is None:
                self._start()
            self._conn.send_bytes(payload)
            r = pickle.loads(self._conn.recv_bytes())
        else:
            out = subprocess.run([sys.executable, '-c', _SPAWN_SRC, self._root()],
                                 input=payload, capture_output=True, check=True)
            r = pickle.loads(out.stdout)
        r.diagnosis['ipc_bytes'] = len(payload)
        r.diagnosis['pickle_seconds'] = t_pickle
        r.diagnosis['inner_wall'] = r.wall
        return r
