"""X-PREM measurements: one configuration per process, JSON on stdout.

    python bench.py RUNTIME BUILD_DIR SHAPE --variant V --target K --n N [--repeats R]
                    [--workers W] [--retain]

RUNTIME  live | export | compiled
SHAPE    item      script: premsolve.root_item(PricingS, (i,), 'residual')   unknown = Space param
         ref       script: PricingR.prem_ref = p; PricingR[i].residual(); del  unknown = Reference
         calib     Calib.collect(): solve inside each collect item, Trial[p] child items
         calib_lambda | calib_object | calib_item   Calib[i].solve_* (call shapes), item deleted
         calibk    CalibK.collect(): solve through PricingK.collect(idx, p) (one-element collect)
         calibc    CalibC.collect(): the unknown as a Cells parameter p
         affine    Calib[i].solve_affine(), item deleted
         lockstep  premsolve.roots over PricingV.collect(rates by point)        (case 1, batched)
         cells     premsolve.roots over PricingV.collect(rates by rating cell)  (case 2)
         cells_seq one root per rating cell, residual summed over PricingS items (case 2)
         book      Book.scale() (Brent) over PricingS.collect(s)              (case 3)
         book_affine Book.scale_affine()
"""
import argparse
import gc
import importlib
import json
import math
import os
import resource
import statistics
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import premsolve  # noqa: E402
from model_refs import set_points, set_refs  # noqa: E402


def rss_mb():
    with open('/proc/self/statm') as f:
        return int(f.read().split()[1]) * os.sysconf('SC_PAGE_SIZE') / 2**20


def load(runtime, build_dir):
    if runtime == 'live':
        import model as M
        return M.build_model()
    sys.path.insert(0, str(Path(build_dir).resolve()))
    name = 'TermPricing_nomx' + ('_cy' if runtime == 'compiled' else '')
    mod = importlib.import_module(name)
    if runtime == 'compiled':
        cls = importlib.import_module(name + '._mx_classes')
        assert cls.__file__.endswith(('.so', '.pyd')), cls.__file__
    return mod.mx_model


def fresh(base, runtime):
    """A model to compute on: live is the same model with its caches cleared; an export or a
    compiled model is a new instance (References are bound before any calculation)."""
    if runtime == 'live':
        base.Data.model_point_table()
        for n in ('PricingR', 'PricingS', 'PricingV', 'PricingK', 'Calib', 'CalibK', 'CalibC',
                  'Book'):
            getattr(base, n).clear_all()
        return base
    return type(base)()


def brackets(m, variant, i):
    if variant == 0:
        return 0.2, 5.0
    return float(m.Data.bracket_lo()[i]), float(m.Data.bracket_hi()[i])


def count_items(m):
    """Live ItemSpaces left (in the model's own item tables)."""
    out = {}
    for n in ('PricingR', 'PricingS', 'PricingV', 'PricingK', 'Calib', 'CalibK', 'CalibC'):
        sp = getattr(m, n)
        try:
            items = sp.itemspaces if hasattr(sp, 'itemspaces') else sp._mx_itemspaces
            out[n] = len(items)
        except Exception:      # noqa: BLE001
            out[n] = None
    return out


KINDS = ('Trial', 'PricingR', 'PricingS', 'PricingV', 'PricingK', 'Calib', 'CalibK', 'CalibC',
         'ItemSpace', 'CollectResult')


def count_objects():
    """Objects alive after gc, by class name (compiled/exported Space classes are _c_<Space>;
    live modelx ItemSpaces are ItemSpace/ItemSpaceImpl)."""
    out = {}
    for o in gc.get_objects():
        n = type(o).__name__
        if n.startswith('_c_'):
            n = n[3:]
        if n in KINDS or n == 'ItemSpaceImpl':
            out[n] = out.get(n, 0) + 1
    return out


def collect_cache_sizes(m):
    out = {}
    for n in ('PricingS', 'PricingV', 'PricingK', 'Calib', 'CalibK', 'CalibC'):
        sp = getattr(m, n)
        cache = getattr(sp, '_mx_collect_cache', None)
        if cache is None:
            runner = getattr(getattr(sp, '_impl', None), 'collect_runner', None)
            cache = runner.data if runner is not None else None
        out[n] = None if cache is None else len(cache)
    return out


def run_shape(m, shape, variant, target, pts, retain):
    """Return {i: (x, fx, status, evaluations)} and extra counters."""
    res, extra = {}, {}
    xtol = 1e-9
    if shape == 'item':
        for i in pts:
            lo, hi = brackets(m, variant, i)
            r = premsolve.root_item(m.PricingS, (i,), 'residual', lo, hi, xtol=xtol,
                                    release=not retain)
            res[i] = (r.x, r.fx, r.status, r.evaluations)
    elif shape == 'ref':
        for i in pts:
            lo, hi = brackets(m, variant, i)

            def f(p):
                m.PricingR.prem_ref = p
                v = m.PricingR[i].residual()
                del m.PricingR[i]
                return v
            r = premsolve.root(f, lo, hi, xtol=xtol)
            res[i] = (r.x, r.fx, r.status, r.evaluations)
    elif shape in ('calib', 'calibk', 'calibc', 'calibn', 'calibr'):
        space = {'calib': m.Calib, 'calibk': m.CalibK, 'calibc': m.CalibC,
                 'calibn': m.CalibN, 'calibr': m.CalibR}[shape]
        out = space.collect()
        for i in pts:
            o = out.individual[i]
            res[i] = (o.premium, o.fx, o.status, o.evaluations)
    elif shape in ('calib_lambda', 'calib_object', 'calib_item', 'affine', 'calib_bound'):
        cell = {'calib_lambda': 'solve_lambda', 'calib_object': 'solve_object',
                'calib_item': 'solve_item', 'affine': 'solve_affine',
                'calib_bound': 'solve'}[shape]
        for i in pts:
            t = getattr(m.Calib[i], cell)()
            res[i] = tuple(t[:4])
            if not retain:
                del m.Calib[i]
    elif shape == 'lockstep':
        n = max(pts) + 1
        calls = [0]

        def F(xs):
            rates = [1.0] * n
            for i, x in zip(pts, xs):
                rates[i] = x
            calls[0] += 1
            r = m.PricingV.collect(tuple(rates))
            return [r.individual[i].residual for i in pts]
        lo = [brackets(m, variant, i)[0] for i in pts]
        hi = [brackets(m, variant, i)[1] for i in pts]
        rs = premsolve.roots(F, lo, hi, xtol=xtol)
        for i, r in zip(pts, rs):
            res[i] = (r.x, r.fx, r.status, r.evaluations)
        extra['batched_evaluations'] = calls[0]
    elif shape == 'cells':
        m.PricingV.rate_key = m.PricingV.BY_CELL
        cell_of = [int(c) for c in m.Data.rating_cell()]
        ncell = 18
        members = {c: [i for i in pts if cell_of[i] == c] for c in range(ncell)}
        used = [c for c in range(ncell) if members[c]]
        calls = [0]
        tm = m.Book.target_margin

        def F(xs):
            rates = [1.0] * ncell
            for c, x in zip(used, xs):
                rates[c] = x
            calls[0] += 1
            r = m.PricingV.collect(tuple(rates))
            out = []
            for c in used:
                s = 0.0
                for i in members[c]:
                    o = r.individual[i]
                    s += o.pv_net_cf - tm * o.pv_premiums
                out.append(s)
            return out
        lo = [0.2 if variant == 1 else 0.2] * len(used)
        hi = [60.0 if variant == 1 else 5.0] * len(used)
        rs = premsolve.roots(F, lo, hi, xtol=xtol)
        for c, r in zip(used, rs):
            res[c] = (r.x, r.fx, r.status, r.evaluations)
        extra['batched_evaluations'] = calls[0]
        extra['cell_sizes'] = {c: len(members[c]) for c in used}
    elif shape == 'cells_seq':
        cell_of = [int(c) for c in m.Data.rating_cell()]
        members = {}
        for i in pts:
            members.setdefault(cell_of[i], []).append(i)
        tm = m.Book.target_margin
        projections = 0
        for c, mem in sorted(members.items()):
            def f(x):
                nonlocal projections
                s = 0.0
                for i in mem:
                    it = m.PricingS[i, x]
                    s += it.pv_net_cf() - tm * it.pv_premiums()
                    del m.PricingS[i, x]
                    projections += 1
                return s
            r = premsolve.root(f, 0.2, 60.0 if variant == 1 else 5.0, xtol=xtol)
            res[c] = (r.x, r.fx, r.status, r.evaluations)
        extra['projections'] = projections
    elif shape in ('book', 'book_affine'):
        t = m.Book.scale() if shape == 'book' else m.Book.scale_affine()
        res['book'] = tuple(t[:4])
    else:
        raise ValueError(shape)
    return res, extra


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('runtime')
    ap.add_argument('build_dir')
    ap.add_argument('shape')
    ap.add_argument('--variant', type=int, default=1)
    ap.add_argument('--target', type=int, default=0)
    ap.add_argument('--n', type=int, default=20)
    ap.add_argument('--first', type=int, default=0)
    ap.add_argument('--repeats', type=int, default=1)
    ap.add_argument('--workers', type=int, default=1)
    ap.add_argument('--retain', action='store_true')
    ap.add_argument('--ftol', type=float, default=-1.0)
    ap.add_argument('--results', action='store_true', help='include every root in the JSON')
    a = ap.parse_args()
    sys.setrecursionlimit(20_000)
    import threading
    threading.stack_size(64 * 2**20)
    out = {}

    def body():
        t0 = time.perf_counter()
        base = load(a.runtime, a.build_dir)
        base.Data.model_point_table()
        out['load_s'] = time.perf_counter() - t0
        pts = tuple(range(a.first, a.first + a.n))
        times, rss_after = [], []
        rss0 = rss_mb()
        gc.collect()
        for rep in range(a.repeats):
            m = fresh(base, a.runtime)
            set_refs(m, variant=a.variant, target_kind=a.target, root_ftol=a.ftol)
            set_points(m, pts)
            if a.runtime == 'compiled':
                m._mx_collect_workers = a.workers
            elif a.runtime == 'export' and a.workers > 1:
                m._mx_collect_workers = a.workers
            # read the shared Data vectors before timing (as run_sec.py does)
            for v in ('bracket_lo', 'bracket_hi', 'rating_cell', 'mort_table_array',
                      'age_at_entry', 'is_female', 'class_factor', 'policy_term',
                      'prem_cycle', 'sum_assured', 'point_id'):
                getattr(m.Data, v)()
            t0 = time.perf_counter()
            res, extra = run_shape(m, a.shape, a.variant, a.target, pts, a.retain)
            times.append(time.perf_counter() - t0)
            out['items_left'] = count_items(m)
            out['collect_cache_entries'] = collect_cache_sizes(m)
            out['rss_mb_before_gc'] = rss_mb()
            gc.collect()
            rss_after.append(rss_mb())
            out['live_objects'] = count_objects()
            if rep < a.repeats - 1 and a.runtime != 'live':
                del m
                gc.collect()
        evals = [r[3] for r in res.values()]
        statuses = {}
        for r in res.values():
            statuses[r[2]] = statuses.get(r[2], 0) + 1
        npt = len(res) if a.shape not in ('book', 'book_affine', 'cells', 'cells_seq') else a.n
        out.update(dict(
            runtime=a.runtime, shape=a.shape, variant=a.variant, target=a.target, n=a.n,
            first=a.first, workers=a.workers, repeats=a.repeats, retain=a.retain,
            python=sys.version.split()[0],
            gil=getattr(sys, '_is_gil_enabled', lambda: True)(),
            times_s=times, min_s=min(times), median_s=statistics.median(times),
            per_point_ms_min=1000 * min(times) / npt,
            evaluations_mean=statistics.mean(evals), evaluations_max=max(evals),
            evaluations_total=sum(evals), statuses=statuses,
            rss_mb_start=rss0, rss_mb_after_gc=rss_after, peak_rss_mb=resource.getrusage(
                resource.RUSAGE_SELF).ru_maxrss / 1024,
            loadavg=os.getloadavg(), extra=extra))
        if a.results:
            out['results'] = {str(k): list(v) for k, v in res.items()}
        else:
            out['sample'] = {str(k): list(v) for k, v in list(res.items())[:5]}
    th = threading.Thread(target=body)
    th.start()
    th.join()
    print(json.dumps(out, default=str))


if __name__ == '__main__':
    main()
