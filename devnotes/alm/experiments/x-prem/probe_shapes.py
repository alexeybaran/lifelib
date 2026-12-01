"""Probe: which solver call shapes and unknown placements work live and exported (toy model).

A toy "projection" whose value is affine or not in an unknown premium p, so that each shape
can be exercised in seconds.  Every probe prints OK/FAIL with the exact exception text.

    python probe_shapes.py EXPORT_DIR
"""
import gc
import importlib
import shutil
import sys
import traceback
from pathlib import Path

import modelx as mx

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import premsolve  # noqa: E402

RESULTS = {}


def probe(name):
    def deco(fn):
        try:
            out = fn()
            RESULTS[name] = ('OK', out)
            print(f'OK    {name}: {out}')
        except Exception as e:      # noqa: BLE001
            msg = f'{type(e).__name__}: {e}'.splitlines()[0][:300]
            RESULTS[name] = ('FAIL', msg)
            print(f'FAIL  {name}: {msg}')
        return fn
    return deco


# ----------------------------------------------------------------------------------------
# toy model
#   Proj[idx, prem]       unknown as a Space parameter (i), collect over idx
#   ProjR[idx]            unknown as a Reference prem_ref (ii)
#   Calib[idx]            the per-point solve as a Cell, with a child Space Trial[prem] (C)
#   CalibC[idx]           the projection with a Cells parameter p (iii), solve inside the item
#   Book                  book-level solve through Proj.collect(prem)  (case 3)

T = 24


def _cf(t):
    # premium income less a premium-dependent lapse-driven claim (non-affine in prem)
    return prem_rate() * surv(t) - claim(t)


def build():
    m = mx.new_model('Toy')
    base = m.new_space('Base')
    base.T = T
    base.target = 0.1
    base.solver = premsolve
    base.new_cells('face', lambda: 100.0 + 10 * idx)
    base.new_cells('lapse', lambda: 0.02 + 0.001 * prem_rate())
    base.new_cells('surv', lambda t: 1.0 if t == 0 else surv(t - 1) * (1 - lapse() - 0.01))
    base.new_cells('claim', lambda t: 0.01 * face() * surv(t))
    base.new_cells('cf', _cf)

    def pv_cf():
        s = 0.0
        for t in range(T):
            s += cf(t) * 0.99 ** t
        return s

    def pv_prem():
        s = 0.0
        for t in range(T):
            s += prem_rate() * surv(t) * 0.99 ** t
        return s
    base.new_cells('pv_cf', pv_cf)
    base.new_cells('pv_prem', pv_prem)
    base.new_cells('residual', lambda: pv_cf() - target * pv_prem())

    # (i) Space parameter
    proj = m.new_space('Proj', bases=base, formula=lambda idx, prem: None)
    proj.new_cells('prem_rate', lambda: prem)
    proj.new_cells('points', lambda: tuple(range(5)))
    proj.set_collect(over={'idx': proj.points},
                     outputs=lambda: {'individual': {'residual': residual()},
                                      'sum': {'pv_cf': pv_cf(), 'pv_prem': pv_prem()}})
    # (ii) Reference
    projr = m.new_space('ProjR', bases=base, formula=lambda idx: None)
    projr.prem_ref = 1.0
    projr.new_cells('prem_rate', lambda: prem_ref)

    # (C) per-point solve as a Cell, trial projections in a child Space of the item
    calib = m.new_space('Calib', formula=lambda idx: None)
    calib.solver = premsolve
    calib.new_cells('points', lambda: tuple(range(5)))
    trial = calib.new_space('Trial', bases=base, formula=lambda prem: None)
    trial.new_cells('prem_rate', lambda: prem)
    calib.new_cells('premium_lambda',
                    lambda: solver.root(lambda p: Trial[p].residual(), 1.0, 50.0,
                                        xtol=1e-10).x)
    calib.set_collect(over={'idx': calib.points},
                      outputs=lambda: {'individual': {'premium': premium_lambda()}})

    # (iii) Cells parameter: the item holds every trial
    calibc = m.new_space('CalibC', formula=lambda idx: None)
    calibc.T = T
    calibc.target = 0.1
    calibc.solver = premsolve
    calibc.new_cells('points', lambda: tuple(range(5)))
    calibc.new_cells('face', lambda: 100.0 + 10 * idx)
    calibc.new_cells('lapse', lambda p: 0.02 + 0.001 * p)
    calibc.new_cells('surv', lambda t, p: 1.0 if t == 0 else surv(t - 1, p) * (1 - lapse(p) - 0.01))
    calibc.new_cells('claim', lambda t, p: 0.01 * face() * surv(t, p))

    def residual_p(p):
        s = 0.0
        for t in range(T):
            s += (p * surv(t, p) - claim(t, p) - target * p * surv(t, p)) * 0.99 ** t
        return s
    calibc.new_cells('residual', residual_p)
    calibc.new_cells('premium_bound', lambda: solver.root(residual, 1.0, 50.0, xtol=1e-10).x)
    calibc.new_cells('premium_lambda',
                     lambda: solver.root(lambda p: residual(p), 1.0, 50.0, xtol=1e-10).x)
    calibc.set_collect(over={'idx': calibc.points},
                       outputs=lambda: {'individual': {'premium': premium_bound()}})

    # (3) book level through collect(prem)
    book = m.new_space('Book')
    book.Proj = proj
    book.solver = premsolve
    book.target = 0.1
    book.new_cells('book_residual',
                   lambda s: Proj.collect(s).sum.pv_cf - target * Proj.collect(s).sum.pv_prem)
    book.new_cells('scale', lambda: solver.root(book_residual, 1.0, 50.0, xtol=1e-10).x)
    book.new_cells('scale_lambda', lambda: solver.root(
        lambda s: Proj.collect(s).sum.pv_cf - target * Proj.collect(s).sum.pv_prem,
        1.0, 50.0, xtol=1e-10).x)
    return m


def oracle(i):
    """Independent re-statement of the toy residual, solved by plain bisection."""
    def r(p):
        face = 100.0 + 10 * i
        lapse = 0.02 + 0.001 * p
        s, surv = 0.0, 1.0
        for t in range(T):
            if t:
                surv *= (1 - lapse - 0.01)
            s += (p * surv - 0.01 * face * surv - 0.1 * p * surv) * 0.99 ** t
        return s
    lo, hi = 1.0, 50.0
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        if (r(lo) < 0) == (r(mid) < 0):
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


ORACLE = [oracle(i) for i in range(5)]


def run_live(m):
    print('--- live')

    @probe('live (i) script: root over Proj[idx, p].residual(), items retained')
    def _():
        out = []
        for i in range(5):
            out.append(premsolve.root(lambda p: m.Proj[i, p].residual(), 1.0, 50.0, xtol=1e-10).x)
        n = len(m.Proj.itemspaces)
        assert max(abs(a - b) for a, b in zip(out, ORACLE)) < 1e-8
        return f'items left in Proj: {n}'

    @probe('live (i) del items after each root')
    def _():
        m.Proj.clear_items()
        for i in range(5):
            premsolve.root(lambda p: m.Proj[i, p].residual(), 1.0, 50.0, xtol=1e-10)
            m.Proj.clear_items()
        return f'items left: {len(m.Proj.itemspaces)}'

    @probe('live (ii) script: assign Reference per trial')
    def _():
        out = []
        for i in range(5):
            def f(p):
                m.ProjR.prem_ref = p
                return m.ProjR[i].residual()
            out.append(premsolve.root(f, 1.0, 50.0, xtol=1e-10).x)
        assert max(abs(a - b) for a, b in zip(out, ORACLE)) < 1e-8
        return 'matches oracle'

    @probe('live (C) Calib[idx].premium_lambda(): child Trial[p] items inside a static item')
    def _():
        v = m.Calib[2].premium_lambda()
        assert abs(v - ORACLE[2]) < 1e-8
        return f'Trial items left under Calib[2]: {len(m.Calib[2].Trial.itemspaces)}'

    @probe('live (C) Calib.collect(): solve inside each collect item, child items')
    def _():
        r = m.Calib.collect()
        v = [r.individual[i].premium for i in range(5)]
        assert max(abs(a - b) for a, b in zip(v, ORACLE)) < 1e-8
        return f'Calib items after collect: {len(m.Calib.itemspaces)}'

    @probe('live (iii) CalibC.collect(): Cells parameter p, bound Cell passed to root')
    def _():
        r = m.CalibC.collect()
        v = [r.individual[i].premium for i in range(5)]
        assert max(abs(a - b) for a, b in zip(v, ORACLE)) < 1e-8
        return f'items after: {len(m.CalibC.itemspaces)}'

    @probe('live (iii) lambda in formula')
    def _():
        v = m.CalibC[1].premium_lambda()
        assert abs(v - ORACLE[1]) < 1e-8
        return f'residual cache entries in CalibC[1]: {len(m.CalibC[1].residual)}'

    @probe('live (3) Book.scale() bound Cell')
    def _():
        s = m.Book.scale()
        return f'scale={s:.10f}, cached book_residual={len(m.Book.book_residual)}'

    @probe('live (3) Book.scale_lambda()')
    def _():
        s = m.Book.scale_lambda()
        return f'scale={s:.10f}'


def run_export(m, folder):
    print('--- export')
    folder = Path(folder)
    if (folder / 'Toy_nomx').exists():
        shutil.rmtree(folder / 'Toy_nomx')
    m.export(folder / 'Toy_nomx')
    sys.path.insert(0, str(folder))
    mod = importlib.import_module('Toy_nomx')
    em = mod.mx_model

    @probe('export (i) script root over Proj[idx, p]')
    def _():
        out = [premsolve.root(lambda p: em.Proj[i, p].residual(), 1.0, 50.0, xtol=1e-10).x
               for i in range(5)]
        assert max(abs(a - b) for a, b in zip(out, ORACLE)) < 1e-8
        return f'items left {len(em.Proj._mx_itemspaces) if hasattr(em.Proj, "_mx_itemspaces") else "?"}'

    @probe('export (ii) assign Reference per trial on a live instance (no invalidation)')
    def _():
        out = []
        for i in range(5):
            def f(p):
                em.ProjR.prem_ref = p
                return em.ProjR[i].residual()
            out.append(premsolve.root(f, 1.0, 50.0, xtol=1e-10))
        r = out[0]
        err = max(abs(a.x - b) for a, b in zip(out, ORACLE))
        return f'max error vs oracle {err:.3g}; status {r.status}; iters {r.iterations}'

    @probe('export (ii) assign Reference, then new item, delete item per trial')
    def _():
        out = []
        for i in range(5):
            def f(p):
                em.ProjR.prem_ref = p
                v = em.ProjR[i].residual()
                del em.ProjR[i]
                return v
            out.append(premsolve.root(f, 1.0, 50.0, xtol=1e-10).x)
        err = max(abs(a - b) for a, b in zip(out, ORACLE))
        assert err < 1e-8, err
        return f'max error {err:.2g}'

    @probe('export (C) Calib[2].premium_lambda() child Trial items')
    def _():
        v = em.Calib[2].premium_lambda()
        assert abs(v - ORACLE[2]) < 1e-8
        return 'matches'

    @probe('export (C) Calib.collect()')
    def _():
        r = em.Calib.collect()
        v = [r.individual[i].premium for i in range(5)]
        assert max(abs(a - b) for a, b in zip(v, ORACLE)) < 1e-8
        return 'matches'

    @probe('export (iii) CalibC.collect() bound Cell')
    def _():
        r = em.CalibC.collect()
        v = [r.individual[i].premium for i in range(5)]
        assert max(abs(a - b) for a, b in zip(v, ORACLE)) < 1e-8
        return 'matches'

    @probe('export (3) Book.scale()')
    def _():
        return f'{em.Book.scale():.10f}'

    @probe('export (3) Book.scale_lambda()')
    def _():
        return f'{em.Book.scale_lambda():.10f}'
    return em


if __name__ == '__main__':
    m = build()
    run_live(m)
    run_export(m, sys.argv[1] if len(sys.argv) > 1 else '/home/user/alm_build/x-prem/toy')
