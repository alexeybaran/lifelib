"""HiGHS adapter: LP (dual simplex), convex QP (HiGHS's active-set QP solver), MILP.  No MIQP.

Deterministic options as almopt's (``lp.py`` DEFAULT_OPTIONS): one thread, seed 0, presolve off
for LP and QP (so a basis given back is used as is); MILP with presolve on (branch and bound
without presolve is not a fair default) and still one thread and seed 0.
"""
import time

import highspy
import numpy as np

from ..protocol import Backend, Capabilities, SolverResult, WarmStart, register

_INF = highspy.kHighsInf
_STATUS = {
    'Optimal': 'optimal', 'Infeasible': 'infeasible', 'Unbounded': 'unbounded',
    'Primal infeasible or unbounded': 'infeasible_or_unbounded',
    'Time limit reached': 'time_limit', 'Iteration limit reached': 'iteration_limit',
}
_BS = [highspy.HighsBasisStatus(i) for i in range(5)]   # lookup: int8 code -> enum


def _clip(a):
    a = np.asarray(a, float)
    return np.clip(a, -_INF, _INF)


@register
class HighsBackend(Backend):
    name = 'highs'
    caps = Capabilities(lp=True, qp=True, milp=True, miqp=False, duals=True, basis=True,
                        primal_dual_start=False, mip_start=True, iis=True, farkas=True,
                        releases_gil=True, deterministic=True)
    version = '.'.join(str(v) for v in (highspy.Highs().versionMajor(),
                                        highspy.Highs().versionMinor(),
                                        highspy.Highs().versionPatch()))

    @staticmethod
    def available():
        return True

    def _options(self, pclass):
        o = dict(output_flag=False, threads=1, random_seed=0,
                 primal_feasibility_tolerance=1e-9, dual_feasibility_tolerance=1e-10)
        if pclass == 'lp':
            o.update(solver='simplex', presolve='off')
        elif pclass == 'qp':
            o.update(presolve='off')
        else:
            o.update(presolve='on', mip_rel_gap=1e-9)
        o.update({k: v for k, v in self.options.items() if k != 'iis'})
        return o

    def _load(self, sf, h=None):
        h = h or highspy.Highs()
        for k, v in self._options(sf.pclass).items():
            h.setOptionValue(k, v)
        m, n = sf.shape
        A = sf.A
        integ = (np.zeros(n, np.int32) if sf.integrality is None
                 else np.asarray(sf.integrality, np.int32))
        st = h.passModel(int(n), int(m), int(A.nnz), 1, 1, float(sf.c0), _clip(sf.c),
                         _clip(sf.col_lo), _clip(sf.col_hi), _clip(sf.row_lo), _clip(sf.row_hi),
                         np.asarray(A.indptr[:-1], np.int32), np.asarray(A.indices, np.int32),
                         np.asarray(A.data, float), integ)
        if st == highspy.HighsStatus.kError:
            raise RuntimeError('HiGHS rejected the model')
        if sf.Q is not None and sf.Q.nnz:
            import scipy.sparse as sp
            L = sp.tril(sf.Q, format='csc')       # HiGHS takes the lower triangle, column-wise
            L.sort_indices()
            st = h.passHessian(int(n), int(L.nnz), 1, np.asarray(L.indptr[:-1], np.int32),
                               np.asarray(L.indices, np.int32), np.asarray(L.data, float))
            if st == highspy.HighsStatus.kError:
                raise RuntimeError('HiGHS rejected the Hessian')
        return h

    def _solve(self, sf, warm, *, time_limit, want_warm, explain):
        h = self._load(sf)
        h.setOptionValue('time_limit', float(time_limit))
        m, n = sf.shape
        pc = sf.pclass
        used_warm = None
        nat = getattr(warm, 'native', None) if warm is not None else None
        if pc == 'lp' and nat is not None and len(nat.col_status) == n \
                and len(nat.row_status) == m:
            used_warm = 'basis' if h.setBasis(nat) != highspy.HighsStatus.kError else 'rejected'
        elif warm is not None and pc == 'lp' and warm.col_status is not None \
                and len(warm.col_status) == n and len(warm.row_status) == m:
            b = highspy.HighsBasis()
            b.col_status = [_BS[v] for v in warm.col_status.tolist()]
            b.row_status = [_BS[v] for v in warm.row_status.tolist()]
            used_warm = 'basis' if h.setBasis(b) != highspy.HighsStatus.kError else 'rejected'
        elif warm is not None and pc == 'milp' and warm.x is not None and len(warm.x) == n:
            sol = highspy.HighsSolution()
            sol.col_value = list(np.asarray(warm.x, float))
            sol.value_valid = True
            used_warm = 'mip_start' if h.setSolution(sol) != highspy.HighsStatus.kError \
                else 'rejected'
        t0 = time.perf_counter()
        st = h.run()
        retried = False
        if st == highspy.HighsStatus.kError and \
                h.getModelStatus() == highspy.HighsModelStatus.kNotset:
            # HiGHS fixes its thread scheduler per process at the first run; if another user of
            # HiGHS in this process (CVXPY's interface, real PuLP) started it with another
            # thread count, threads=1 is refused.  0 uses the existing scheduler; the serial
            # simplex is unchanged (almopt lp.py does the same).
            h.setOptionValue('threads', 0)
            h.run()
            retried = True
        secs = time.perf_counter() - t0
        ms = h.modelStatusToString(h.getModelStatus())
        status = _STATUS.get(ms, 'error')
        info = h.getInfo()
        r = SolverResult(status, seconds=secs, options_used=self._options(pc))
        r.iterations = int(info.simplex_iteration_count + max(info.qp_iteration_count, 0)
                           + max(info.ipm_iteration_count, 0))
        r.diagnosis['model_status'] = ms
        r.diagnosis['warm'] = used_warm
        if retried:
            r.diagnosis['threads_retry'] = True
        sol = h.getSolution()
        if sol.value_valid:
            r.x = np.asarray(sol.col_value)
            r.row_activity = np.asarray(sol.row_value)
            r.obj = float(info.objective_function_value)
        if sol.dual_valid:
            r.row_dual = np.asarray(sol.row_dual)
            r.col_dual = np.asarray(sol.col_dual)
        if pc in ('milp',):
            r.mip_gap, r.bound = float(info.mip_gap), float(info.mip_dual_bound)
        if want_warm and status == 'optimal':
            if pc == 'lp':
                b = h.getBasis()
                if b.valid:
                    r.warm = WarmStart(native=b)          # arrays on demand (materialize)
            elif r.x is not None:
                r.warm = WarmStart(x=r.x.copy())
        if explain and status in ('infeasible', 'infeasible_or_unbounded'):
            self._explain(h, sf, r)
        return r

    def _explain(self, h, sf, r):
        try:
            ok, has, ray = h.getDualRay()
            if has:
                r.diagnosis['farkas'] = np.asarray(ray)
        except Exception as e:                    # pragma: no cover
            r.diagnosis['farkas_error'] = repr(e)
        if not self.options.get('iis', False):
            return
        try:
            t0 = time.perf_counter()
            # optional (X16): the default strategy returned a valid but empty IIS; strategy 2
            # returned a large, non-minimal set where the dual ray named the two rows
            h.setOptionValue('iis_strategy', 2)
            st, iis = h.getIis()
            if iis.valid_ and len(iis.row_index_) + len(iis.col_index_) > 0:
                r.diagnosis['iis'] = dict(rows=list(iis.row_index_), row_bound=list(iis.row_bound_),
                                          cols=list(iis.col_index_), col_bound=list(iis.col_bound_))
            r.diagnosis['iis_seconds'] = time.perf_counter() - t0
        except Exception as e:                    # pragma: no cover
            r.diagnosis['iis_error'] = repr(e)
