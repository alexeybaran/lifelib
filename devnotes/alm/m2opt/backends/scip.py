"""SCIP adapter (PySCIPOpt): LP, QP, MILP and MIQP -- the protocol's route for mixed-integer
quadratic problems, which HiGHS cannot take.

Loading: the standard form is written once as an MPS/QPS file by HiGHS (C code) and read by
SCIP (C code); building a SCIP model term by term from Python is slower at this size (X16).
SCIP turns a quadratic objective into an epigraph constraint, solved to its feasibility
tolerance (1e-6 by default), so the continuous part of x is only accurate to about 1e-4.
``polish=True`` (default) therefore fixes the integer columns at SCIP's values and re-solves the
continuous QP with HiGHS: x and the duals of that fixed problem are then exact to HiGHS's
tolerances.  The polish is recorded in ``diagnosis``.
"""
import os
import tempfile
import time

import numpy as np

from ..protocol import Backend, Capabilities, SolverResult, WarmStart, register

try:
    import pyscipopt
    _SCIP = True
except ImportError:                      # pragma: no cover
    _SCIP = False


@register
class ScipBackend(Backend):
    name = 'scip'
    caps = Capabilities(lp=True, qp=True, milp=True, miqp=True, duals=False, basis=False,
                        primal_dual_start=False, mip_start=True, iis=True, farkas=False,
                        releases_gil=None, deterministic=None)
    version = ''
    if _SCIP:
        _m = pyscipopt.Model()
        version = f'SCIP {_m.version()} / PySCIPOpt {pyscipopt.__version__}'
        del _m

    @staticmethod
    def available():
        return _SCIP

    def _solve(self, sf, warm, *, time_limit, want_warm, explain):
        from .highs import HighsBackend
        opts = dict(self.options)
        polish = opts.pop('polish', True)
        gap = opts.pop('gap', 1e-9)
        t_load = time.perf_counter()
        h = HighsBackend()._load(sf)
        fd, path = tempfile.mkstemp(suffix='.mps')
        os.close(fd)
        try:
            h.writeModel(path)
            m = pyscipopt.Model()
            m.hideOutput()
            m.readProblem(path)
        finally:
            os.unlink(path)
        m.setParam('limits/time', float(time_limit))
        m.setParam('limits/gap', float(gap))
        m.setParam('randomization/randomseedshift', 0)
        for k, v in opts.items():
            m.setParam(k, v)
        n = sf.shape[1]
        byname = {v.name: v for v in m.getVars()}
        cols = [byname.get(f'c{j}') for j in range(n)]
        if any(c is None for c in cols):           # names as HiGHS writes them (c0, c1, ...)
            missing = sum(c is None for c in cols)
            raise RuntimeError(f'{missing} columns not found by name after reading the model')
        load = time.perf_counter() - t_load
        used = None
        if warm is not None and warm.x is not None and len(warm.x) == n:
            s = m.createSol()
            for v, val in zip(cols, warm.x):
                m.setSolVal(s, v, float(val))
            used = 'mip_start' if m.addSol(s, free=True) else 'rejected'
        t0 = time.perf_counter()
        m.optimize()
        secs = time.perf_counter() - t0
        st = m.getStatus()
        status = {'optimal': 'optimal', 'infeasible': 'infeasible', 'unbounded': 'unbounded',
                  'inforunbd': 'infeasible_or_unbounded', 'timelimit': 'time_limit',
                  'gaplimit': 'optimal'}.get(st, 'error')
        r = SolverResult(status, seconds=secs, options_used=dict(gap=gap, polish=polish, **opts))
        r.diagnosis.update(scip_status=st, load_seconds=load, warm=used)
        if m.getNSols() > 0 and status in ('optimal', 'time_limit'):
            x = np.array([m.getVal(v) for v in cols])
            r.mip_gap = float(m.getGap())
            r.bound = float(m.getDualbound())
            r.iterations = int(m.getNNodes())
            if polish and sf.integrality is not None and np.any(sf.integrality):
                x = self._polish(sf, x, r, time_limit)
            r.x = x
            r.obj = sf.objective(x)
            r.row_activity = sf.A @ x
            if want_warm:
                r.warm = WarmStart(x=x.copy())
        if explain and status == 'infeasible':
            try:
                t1 = time.perf_counter()
                m2 = pyscipopt.Model()
                m2.hideOutput()
                h.writeModel(path)
                m2.readProblem(path)
                os.unlink(path)
                m2.generateIIS()
                iis = m2.getIIS()
                sub = iis.getSubscip() if hasattr(iis, 'getSubscip') else None
                names = [c.name for c in sub.getConss()] if sub is not None else []
                r.diagnosis['iis'] = dict(row_names=names)
                r.diagnosis['iis_seconds'] = time.perf_counter() - t1
            except Exception as e:
                r.diagnosis['iis_error'] = repr(e)
        return r

    def _polish(self, sf, x, r, time_limit):
        """Fix integer columns at SCIP's (rounded) values; re-solve the continuous problem."""
        import dataclasses as dc
        from .highs import HighsBackend
        k = np.asarray(sf.integrality) == 1
        xi = np.round(x[k])
        lo, hi = sf.col_lo.copy(), sf.col_hi.copy()
        lo[k] = hi[k] = xi
        fixed = dc.replace(sf, col_lo=lo, col_hi=hi, integrality=None)
        # X16: HiGHS's QP solver ran 120 s on P5i's fixed problem; Clarabel takes ~0.4 s
        from ..protocol import BACKENDS
        name = 'clarabel' if (sf.Q is not None and BACKENDS['clarabel'].available()) else 'highs'
        p = BACKENDS[name]().solve(fixed, time_limit=time_limit, explain=False, want_warm=False)
        r.diagnosis['polish'] = dict(backend=name, status=p.status, seconds=p.seconds,
                                     obj_before=sf.objective(x),
                                     max_change=float(np.max(np.abs(p.x - x))) if p.ok else None)
        if p.ok:
            r.row_dual, r.col_dual = p.row_dual, p.col_dual   # duals of the fixed problem
            return p.x
        return x
