"""Clarabel (interior point, conic: LP and convex QP) and OSQP (ADMM: LP and convex QP, warm
startable) adapters.  Both take rows ``lo <= Ax <= hi`` and column bounds by stacking the
column bounds as identity rows; duals are mapped back to the HiGHS convention of the protocol
(d objective / d active bound, minimisation sense)."""
import time

import numpy as np
import scipy.sparse as sp

from ..protocol import Backend, Capabilities, SolverResult, WarmStart, register


def _split(sf):
    """Rows and column bounds as one system lo <= [A; I_b] x <= hi (only bounded columns)."""
    m, n = sf.shape
    bnd = np.nonzero(np.isfinite(sf.col_lo) | np.isfinite(sf.col_hi))[0]
    E = sp.csc_matrix((np.ones(len(bnd)), (np.arange(len(bnd)), bnd)), shape=(len(bnd), n))
    M = sp.vstack([sf.A, E], format='csc')
    lo = np.concatenate([sf.row_lo, sf.col_lo[bnd]])
    hi = np.concatenate([sf.row_hi, sf.col_hi[bnd]])
    return M, lo, hi, bnd


# ------------------------------------------------------------------------------- Clarabel

try:
    import clarabel
    _CLARABEL = True
except ImportError:                      # pragma: no cover
    _CLARABEL = False


@register
class ClarabelBackend(Backend):
    name = 'clarabel'
    caps = Capabilities(lp=True, qp=True, milp=False, miqp=False, duals=True, basis=False,
                        primal_dual_start=False, iis=False, farkas=True,
                        releases_gil=None, deterministic=None)
    version = getattr(clarabel, '__version__', '') if _CLARABEL else ''

    @staticmethod
    def available():
        return _CLARABEL

    def _settings(self, time_limit):
        s = clarabel.DefaultSettings()
        s.verbose = False
        s.time_limit = float(time_limit)
        for k, v in dict(tol_gap_abs=1e-9, tol_gap_rel=1e-9, tol_feas=1e-9,
                         **self.options).items():
            setattr(s, k, v)
        return s

    def _cone_form(self, sf):
        M, lo, hi, bnd = _split(sf)
        eq = np.isfinite(lo) & np.isfinite(hi) & (lo == hi)
        up = np.isfinite(hi) & ~eq
        dn = np.isfinite(lo) & ~eq
        ie, iu, idn = np.nonzero(eq)[0], np.nonzero(up)[0], np.nonzero(dn)[0]
        Acone = sp.vstack([M[ie], M[iu], -M[idn]], format='csc')
        b = np.concatenate([hi[ie], hi[iu], -lo[idn]])
        cones = []
        if len(ie):
            cones.append(clarabel.ZeroConeT(len(ie)))
        if len(iu) + len(idn):
            cones.append(clarabel.NonnegativeConeT(len(iu) + len(idn)))
        n = sf.shape[1]
        P = sp.triu(sf.Q, format='csc') if sf.Q is not None else sp.csc_matrix((n, n))
        return P, Acone, b, cones, (ie, iu, idn, len(lo))

    def _solve(self, sf, warm, *, time_limit, want_warm, explain):
        P, Acone, b, cones, (ie, iu, idn, ntot) = self._cone_form(sf)
        solver = clarabel.DefaultSolver(P, np.asarray(sf.c, float), Acone, b, cones,
                                        self._settings(time_limit))
        t0 = time.perf_counter()
        sol = solver.solve()
        secs = time.perf_counter() - t0
        st = str(sol.status)
        status = {'Solved': 'optimal', 'PrimalInfeasible': 'infeasible',
                  'DualInfeasible': 'unbounded', 'AlmostSolved': 'inaccurate',
                  'MaxTime': 'time_limit', 'MaxIterations': 'iteration_limit'}.get(
                      st.split('.')[-1], 'error')
        r = SolverResult(status, seconds=secs, iterations=int(sol.iterations),
                         options_used=dict(tol=1e-9, **self.options))
        r.diagnosis['clarabel_status'] = st
        z = np.asarray(sol.z)
        dual_all = np.zeros(ntot)                       # d obj / d bound, min sense
        k = 0
        for idx, sgn in ((ie, -1.0), (iu, -1.0), (idn, 1.0)):
            dual_all[idx] += sgn * z[k:k + len(idx)]
            k += len(idx)
        m = sf.shape[0]
        if status in ('optimal', 'inaccurate'):
            r.x = np.asarray(sol.x)
            r.obj = sf.objective(r.x)
            r.row_activity = sf.A @ r.x
            r.row_dual = dual_all[:m]
            cd = np.zeros(sf.shape[1])
            _, _, _, bnd = _split_bounds(sf)
            cd[bnd] = dual_all[m:]
            r.col_dual = cd
            if want_warm:
                r.warm = WarmStart(x=r.x.copy(), y=r.row_dual.copy())
        elif status == 'infeasible' and explain:
            r.diagnosis['farkas'] = dual_all[:m]
            r.diagnosis['farkas_cols'] = dual_all[m:]
        return r


def _split_bounds(sf):
    bnd = np.nonzero(np.isfinite(sf.col_lo) | np.isfinite(sf.col_hi))[0]
    return None, None, None, bnd


# ------------------------------------------------------------------------------- OSQP

try:
    import osqp
    _OSQP = True
except ImportError:                      # pragma: no cover
    _OSQP = False


@register
class OsqpBackend(Backend):
    """First-order; accuracy set to eps 1e-7 with solution polishing.  Warm start (x, y)."""
    name = 'osqp'
    caps = Capabilities(lp=True, qp=True, milp=False, miqp=False, duals=True, basis=False,
                        primal_dual_start=True, iis=False, farkas=True,
                        releases_gil=None, deterministic=None)
    version = getattr(osqp, '__version__', '') if _OSQP else ''

    @staticmethod
    def available():
        return _OSQP

    def _solve(self, sf, warm, *, time_limit, want_warm, explain):
        M, lo, hi, bnd = _split(sf)
        n = sf.shape[1]
        P = sp.triu(sf.Q, format='csc') if sf.Q is not None else sp.csc_matrix((n, n))
        opts = dict(verbose=False, eps_abs=1e-7, eps_rel=1e-7, polishing=True,
                    max_iter=200000, time_limit=float(time_limit))
        opts.update(self.options)
        prob = osqp.OSQP()
        prob.setup(P, np.asarray(sf.c, float), M, np.where(np.isfinite(lo), lo, -np.inf),
                   np.where(np.isfinite(hi), hi, np.inf), **opts)
        used = None
        m = sf.shape[0]
        if warm is not None and warm.x is not None and len(warm.x) == n:
            y = np.zeros(M.shape[0])
            if warm.y is not None and len(warm.y) == m:
                y[:m] = -warm.y                      # protocol dual -> OSQP's y
            prob.warm_start(x=warm.x, y=y)
            used = 'primal_dual'
        t0 = time.perf_counter()
        res = prob.solve()
        secs = time.perf_counter() - t0
        st = res.info.status
        status = {'solved': 'optimal', 'solved inaccurate': 'inaccurate',
                  'primal infeasible': 'infeasible', 'dual infeasible': 'unbounded',
                  'maximum iterations reached': 'iteration_limit',
                  'run time limit reached': 'time_limit'}.get(st, 'error')
        r = SolverResult(status, seconds=secs, iterations=int(res.info.iter), options_used=opts)
        r.diagnosis.update(osqp_status=st, warm=used, polish=getattr(res.info, 'status_polish', None))
        if status in ('optimal', 'inaccurate'):
            r.x = np.asarray(res.x)
            r.obj = sf.objective(r.x)
            r.row_activity = sf.A @ r.x
            y = np.asarray(res.y)
            r.row_dual = -y[:m]
            cd = np.zeros(n)
            cd[bnd] = -y[m:]
            r.col_dual = cd
            if want_warm:
                r.warm = WarmStart(x=r.x.copy(), y=r.row_dual.copy())
        elif status == 'infeasible' and explain:
            cert = getattr(res, 'prim_inf_cert', None)
            if cert is not None:
                r.diagnosis['farkas'] = -np.asarray(cert)[:m]
        return r
