"""m2opt.protocol -- the back-end protocol between the problem layer and any solver (axis S, S2).

The layer hands a back end a ``StandardForm`` (plain arrays, nothing solver-specific) and gets a
``SolverResult`` back (plain arrays and a status, never an exception for a solver outcome).
Warm state travels in and out as a ``WarmStart`` of plain arrays, so a run's carry can hold it
and a checkpoint can restore it.  Each back end declares ``Capabilities``; the layer refuses a
problem class a back end cannot take *before* any solver is called (``CapabilityError``), and a
router (``route``) picks a back end that can.

    min  1/2 x'Qx + c'x + c0
    s.t. row_lo <= A x <= row_hi
         col_lo <=   x <= col_hi
         x_j integer where integrality[j] == 1

Conventions fixed here so every adapter agrees:
* ``Q`` is the full symmetric matrix (CSC), PSD.  The layer builds it as a sum of squares, so it
  is PSD by construction; ``check_psd`` exists for user-supplied matrices.
* Duals: ``row_dual[i]`` = d objective / d (active bound of row i), in the *minimisation*
  sense (the layer multiplies by its own sense).  ``col_dual`` likewise (reduced costs).
* ``basis``: int8 per column and per row, HiGHS's codes (0 lower, 1 basic, 2 upper, 3 zero/free,
  4 nonbasic).  A QP back end's warm state is (x, y) instead.
"""
from __future__ import annotations

import dataclasses as dc
import time
from typing import Callable, Optional

import numpy as np
import scipy.sparse as sp

STATUSES = ('optimal', 'infeasible', 'unbounded', 'infeasible_or_unbounded', 'time_limit',
            'iteration_limit', 'error', 'inaccurate')


class ProtocolError(Exception):
    """Base class for errors raised by the protocol (never for a solver *outcome*)."""


class CapabilityError(ProtocolError):
    """The back end cannot take this problem class.  Raised before any solver call."""

    def __init__(self, backend, pclass, routes=()):
        self.backend, self.pclass, self.routes = backend, pclass, tuple(routes)
        msg = (f'back end {backend!r} cannot solve a {pclass.upper()} '
               f'(it declares {BACKENDS[backend].caps.classes() if backend in BACKENDS else "?"})')
        if routes:
            msg += f'; back ends that can: {", ".join(routes)}'
        msg += ('. Choose one with solve(..., backend=...) or backend="auto", or state the '
                'problem without the integer or the quadratic part.')
        super().__init__(msg)


class NonConvexError(ProtocolError):
    """A quadratic objective that is not convex in the problem's sense."""


@dc.dataclass(frozen=True)
class Capabilities:
    lp: bool = True
    qp: bool = False
    milp: bool = False
    miqp: bool = False
    duals: bool = True
    basis: bool = False          # can take and return a simplex basis
    primal_dual_start: bool = False  # can take (x, y) as a start
    mip_start: bool = False
    iis: bool = False            # names an irreducible infeasible subset
    farkas: bool = False         # returns an infeasibility certificate (dual ray)
    releases_gil: Optional[bool] = None   # measured in X16, not assumed
    deterministic: Optional[bool] = None  # measured in X16

    def accepts(self, pclass):
        return bool(getattr(self, pclass))

    def classes(self):
        return [k for k in ('lp', 'qp', 'milp', 'miqp') if getattr(self, k)]


@dc.dataclass
class WarmStart:
    """Warm state as plain arrays (picklable; ``to_npz``/``from_npz`` for checkpoints)."""
    col_status: Optional[np.ndarray] = None   # int8[n]  (simplex basis)
    row_status: Optional[np.ndarray] = None   # int8[m]
    x: Optional[np.ndarray] = None            # float64[n] primal start (QP, MIP start)
    y: Optional[np.ndarray] = None            # float64[m] dual start (QP)
    col_labels: Optional[np.ndarray] = None   # optional: labels so a basis survives a change
    row_labels: Optional[np.ndarray] = None   #   of structure (mapped by ``remap``)
    native: object = dc.field(default=None, repr=False, compare=False)
    # ``native``: the solver's own basis object, kept so that consecutive decisions do not
    # pay for the conversion; arrays are made from it only when asked (checkpoint, pickle).
    # X16: the conversion costs ~0.4 ms of a ~25 ms decision.

    def materialize(self):
        if self.native is not None and self.col_status is None:
            n = self.native
            self.col_status = np.fromiter((int(s) for s in n.col_status), np.int8,
                                          len(n.col_status))
            self.row_status = np.fromiter((int(s) for s in n.row_status), np.int8,
                                          len(n.row_status))
        return self

    def __getstate__(self):
        self.materialize()
        st = dict(self.__dict__)
        st['native'] = None
        return st

    def arrays(self):
        self.materialize()
        return {f.name: getattr(self, f.name) for f in dc.fields(self)
                if f.name != 'native' and getattr(self, f.name) is not None}

    def to_npz(self, path):
        np.savez(path, **self.arrays())

    @classmethod
    def from_npz(cls, path):
        with np.load(path, allow_pickle=False) as z:
            return cls(**{k: z[k] for k in z.files})

    def nbytes(self):
        return sum(v.nbytes for v in self.arrays().values())

    def remap(self, col_labels, row_labels):
        """Carry the basis to a new structure by label: unknown columns start at lower
        bound, unknown rows basic (their slack in the basis).  A basis with the wrong number of
        basic variables is repaired by the solver (HiGHS does; otherwise it is dropped)."""
        out = WarmStart(col_labels=np.asarray(col_labels), row_labels=np.asarray(row_labels))
        for kind, old_lab, new_lab, default in (('col', self.col_labels, col_labels, 0),
                                                 ('row', self.row_labels, row_labels, 1)):
            st = getattr(self, f'{kind}_status')
            new = np.full(len(new_lab), default, np.int8)
            if st is not None and old_lab is not None:
                pos = {lab: i for i, lab in enumerate(old_lab.tolist())}
                for j, lab in enumerate(np.asarray(new_lab).tolist()):
                    i = pos.get(lab)
                    if i is not None:
                        new[j] = st[i]
            setattr(out, f'{kind}_status', new)
        return out


@dc.dataclass
class StandardForm:
    c: np.ndarray
    A: sp.csc_matrix
    row_lo: np.ndarray
    row_hi: np.ndarray
    col_lo: np.ndarray
    col_hi: np.ndarray
    c0: float = 0.0
    Q: Optional[sp.csc_matrix] = None
    integrality: Optional[np.ndarray] = None
    row_name: Callable[[int], str] = None      # lazy: index -> name (the layer's labels)
    col_name: Callable[[int], str] = None
    row_groups: dict = dc.field(default_factory=dict)   # {name: (start, stop)}
    col_blocks: dict = dc.field(default_factory=dict)   # {name: (start, stop)}
    sense: float = 1.0      # +1 the user minimises, -1 the user maximised (c, Q are negated)

    @property
    def shape(self):
        return self.A.shape

    @property
    def pclass(self):
        q = self.Q is not None and self.Q.nnz > 0
        i = self.integrality is not None and bool(np.any(self.integrality))
        return {(False, False): 'lp', (True, False): 'qp', (False, True): 'milp',
                (True, True): 'miqp'}[(q, i)]

    def objective(self, x):
        v = float(self.c @ x + self.c0)
        if self.Q is not None:
            v += 0.5 * float(x @ (self.Q @ x))
        return v

    def check(self, x, tol=1e-6):
        """Max violation of rows, bounds, integrality (relative to 1 + |bound|)."""
        ax = self.A @ x
        sc_r = 1 + np.maximum(np.abs(np.where(np.isfinite(self.row_lo), self.row_lo, 0)),
                              np.abs(np.where(np.isfinite(self.row_hi), self.row_hi, 0)))
        vr = np.maximum(self.row_lo - ax, ax - self.row_hi) / sc_r
        vc = np.maximum(self.col_lo - x, x - self.col_hi)
        vi = 0.0
        if self.integrality is not None and np.any(self.integrality):
            k = self.integrality == 1
            vi = float(np.max(np.abs(x[k] - np.round(x[k])))) if k.any() else 0.0
        return dict(rows=float(max(vr.max(initial=0), 0)), cols=float(max(vc.max(initial=0), 0)),
                    integrality=vi)

    def to_mps(self, path):
        """Write the problem (QPS when Q is present) through HiGHS, for replay elsewhere."""
        from .backends.highs import HighsBackend
        h = HighsBackend()._load(self)
        h.writeModel(str(path))


@dc.dataclass
class SolverResult:
    status: str
    x: Optional[np.ndarray] = None
    obj: Optional[float] = None
    row_activity: Optional[np.ndarray] = None
    row_dual: Optional[np.ndarray] = None
    col_dual: Optional[np.ndarray] = None
    warm: Optional[WarmStart] = None
    mip_gap: Optional[float] = None
    bound: Optional[float] = None
    iterations: int = 0
    seconds: float = 0.0           # inside the solver's run call
    wall: float = 0.0              # whole adapter call: load + run + read back
    solver: str = ''
    version: str = ''
    options_used: dict = dc.field(default_factory=dict)
    diagnosis: dict = dc.field(default_factory=dict)   # raw messages; 'iis', 'farkas' when infeasible

    @property
    def ok(self):
        return self.status == 'optimal'


class Backend:
    """An adapter.  Subclasses set ``name``, ``caps`` and implement ``_solve``."""
    name = 'abstract'
    caps = Capabilities()
    version = ''

    def __init__(self, **options):
        self.options = options

    def check(self, sf: StandardForm):
        pc = sf.pclass
        if not self.caps.accepts(pc):
            raise CapabilityError(self.name, pc, [n for n, b in BACKENDS.items()
                                                  if b.caps.accepts(pc)])

    #: scale the objective of a QP so that max|c| = 1 (or max|Q| = 1 when c = 0) before the
    #: solver sees it; obj and duals are scaled back.  X16: HiGHS's QP solver returned
    #: "optimal" 2 % away from the optimum on P5 as stated (costs 1e-7, Hessian 1e2).
    scale_qp_objective = True

    def solve(self, sf: StandardForm, warm: Optional[WarmStart] = None, *, time_limit=60.0,
              want_warm=True, explain=True, verify=True) -> SolverResult:
        self.check(sf)
        t0 = time.perf_counter()
        bad = invalid_input(sf)
        if bad:
            # X16 E5: HiGHS 1.16 did not return (time limit ignored) on a NaN cost
            r = SolverResult('error', diagnosis=dict(invalid_input=bad))
            r.wall = time.perf_counter() - t0
            r.solver, r.version = self.name, self.version
            return r
        s = objective_scale(sf) if (self.scale_qp_objective and sf.Q is not None) else 1.0
        sfs = sf if s == 1.0 else dc.replace(sf, c=sf.c * s, Q=sf.Q * s, c0=sf.c0 * s)
        try:
            r = self._solve(sfs, warm, time_limit=time_limit, want_warm=want_warm,
                            explain=explain)
        except CapabilityError:
            raise
        except Exception as e:           # a solver crash is an outcome, not an exception
            r = SolverResult('error', diagnosis=dict(exception=repr(e)))
        if s != 1.0:
            r.diagnosis['objective_scale'] = s
            if r.obj is not None:
                r.obj = r.obj / s
            for k in ('row_dual', 'col_dual'):
                if getattr(r, k) is not None:
                    setattr(r, k, getattr(r, k) / s)
            if r.warm is not None and r.warm.y is not None:
                r.warm.y = r.warm.y / s
        if verify and r.x is not None and r.status in ('optimal', 'inaccurate'):
            t1 = time.perf_counter()
            kk = kkt(sf, r)
            r.diagnosis['kkt'] = kk
            r.diagnosis['kkt_seconds'] = time.perf_counter() - t1
            if r.status == 'optimal' and not kk['ok']:
                r.diagnosis['solver_status'] = r.status
                r.status = 'inaccurate'
        r.wall = time.perf_counter() - t0
        r.solver, r.version = self.name, self.version
        return r

    def _solve(self, sf, warm, *, time_limit, want_warm, explain):
        raise NotImplementedError


BACKENDS: dict = {}


def register(cls):
    BACKENDS[cls.name] = cls
    return cls


# preference order for 'auto' per class (fast, deterministic, exact first)
# X16: QP -> Clarabel (0.37 s and exact duals against HiGHS 0.97 s with duals off by 3.5e-6 on
# P5); MILP -> SCIP (2.2 s against HiGHS 20.8 s on P6, same objective; but SCIP holds the
# interpreter lock: on threads use processes or HiGHS); LP -> HiGHS.
PREFERENCE = dict(lp=['highs', 'scip', 'clarabel', 'osqp'],
                  qp=['clarabel', 'highs', 'osqp', 'scip'],
                  milp=['scip', 'highs'],
                  miqp=['scip'])


def route(sf: StandardForm, backend='auto', **options) -> Backend:
    """A back-end instance for this problem.  ``backend``: a name, an instance, or 'auto'."""
    from . import backends  # noqa: F401  (registers the adapters)
    if isinstance(backend, Backend):
        backend.check(sf)
        return backend
    if backend == 'auto':
        for n in PREFERENCE[sf.pclass]:
            if n in BACKENDS and BACKENDS[n].available():
                return BACKENDS[n](**options)
        raise CapabilityError('auto', sf.pclass)
    b = BACKENDS[backend](**options)
    b.check(sf)
    return b


def invalid_input(sf, top=5):
    """Names of the columns and rows whose data cannot be solved: NaN or infinite cost or
    coefficient, NaN bound, lower bound above upper.  Empty when the form is valid.
    ~0.2 ms at W1 size."""
    out = []
    nm_c = sf.col_name or (lambda j: f'col {j}')
    nm_r = sf.row_name or (lambda i: f'row {i}')
    bad = np.nonzero(~np.isfinite(sf.c))[0]
    out += [f'cost of {nm_c(int(j))} is {sf.c[j]}' for j in bad[:top]]
    if not np.all(np.isfinite(sf.A.data)):
        k = np.nonzero(~np.isfinite(sf.A.data))[0][:top]
        cols = np.searchsorted(sf.A.indptr, k, side='right') - 1
        out += [f'coefficient of {nm_c(int(j))} in {nm_r(int(sf.A.indices[i]))} is '
                f'{sf.A.data[i]}' for i, j in zip(k, cols)]
    if sf.Q is not None and not np.all(np.isfinite(sf.Q.data)):
        out.append('quadratic objective has a non-finite entry')
    for what, lo, hi, nm in (('row', sf.row_lo, sf.row_hi, nm_r), ('column', sf.col_lo, sf.col_hi, nm_c)):
        k = np.nonzero(np.isnan(lo) | np.isnan(hi) | (lo > hi))[0]
        out += [f'{what} {nm(int(i))}: bounds [{lo[i]}, {hi[i]}]' for i in k[:top]]
    return out


def objective_scale(sf):
    cm = float(np.max(np.abs(sf.c))) if len(sf.c) else 0.0
    if cm > 0:
        return 1.0 / cm
    qm = float(np.max(np.abs(sf.Q.data))) if sf.Q is not None and sf.Q.nnz else 0.0
    return 1.0 / qm if qm > 0 else 1.0


def kkt(sf, r, tol_feas=1e-6, tol_gap=1e-6):
    """Solver-independent check of a returned solution, from the standard form alone:
    primal violation (relative), and -- for continuous problems with duals -- the relative
    duality gap computed from the returned duals.  ``ok`` is False when a bound is exceeded.

    Dual objective (min sense, duals as d objective / d active bound):
        D = c0 - 1/2 x'Qx + sum_i y_i b_i + sum_j z_j l_j
    with b_i the row bound on the side the dual points to (lo for y > 0, hi for y < 0) and
    l_j likewise; gap = |P - D| / max(1, |P|).  A dual on an infinite bound counts as a gap."""
    x = r.x
    pv = sf.check(x)
    out = dict(primal_violation=max(pv['rows'], pv['cols']), integrality=pv['integrality'])
    ok = out['primal_violation'] <= tol_feas and pv['integrality'] <= 1e-6
    integer = sf.integrality is not None and bool(np.any(sf.integrality))
    if not integer and r.row_dual is not None and r.col_dual is not None:
        y, z = r.row_dual, r.col_dual
        Qx = sf.Q @ x if sf.Q is not None else np.zeros_like(x)
        P = float(sf.c @ x + 0.5 * x @ Qx + sf.c0)

        def side(d, lo, hi):
            b = np.where(d > 0, lo, np.where(d < 0, hi, 0.0))
            bad = (d != 0) & ~np.isfinite(b)
            return np.where(np.isfinite(b), b, 0.0), bad

        br, badr = side(y, sf.row_lo, sf.row_hi)
        bc, badc = side(z, sf.col_lo, sf.col_hi)
        D = float(sf.c0 - 0.5 * x @ Qx + y @ br + z @ bc)
        stat = sf.c + Qx - sf.A.T @ y - z
        scale = max(1.0, float(np.max(np.abs(sf.c))) if len(sf.c) else 1.0)
        out.update(primal_obj=P, dual_obj=D, rel_gap=abs(P - D) / max(1.0, abs(P)),
                   stationarity=float(np.max(np.abs(stat), initial=0)) / scale,
                   # what the dual residual can hide: sum |residual_j x_j|, relative to |P|
                   residual_effect=float(np.abs(stat) @ np.abs(x)) / max(1.0, abs(P)),
                   dual_on_infinite_bound=int(badr.sum() + badc.sum()))
        ok = ok and out['rel_gap'] <= tol_gap and out['residual_effect'] <= tol_gap \
            and out['dual_on_infinite_bound'] == 0
    out['ok'] = bool(ok)
    return out


def check_psd(Q, tol=1e-9):
    """Smallest eigenvalue of a symmetric Q (dense check; for user-supplied matrices only)."""
    Qd = Q.toarray() if sp.issparse(Q) else np.asarray(Q)
    if not np.allclose(Qd, Qd.T, atol=1e-12 * max(1.0, np.abs(Qd).max())):
        raise NonConvexError('Q is not symmetric')
    lam = float(np.linalg.eigvalsh(Qd).min())
    if lam < -tol * max(1.0, np.abs(Qd).max()):
        raise NonConvexError(f'Q is not positive semidefinite (smallest eigenvalue {lam:.3g})')
    return lam
