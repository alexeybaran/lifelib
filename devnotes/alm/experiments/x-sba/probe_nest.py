"""Probes: how the nest path k > trial b > month u can be expressed with today's collect.

Each probe is a minimal reproducer on a toy model whose path data is one big array
(``Path[k].data()``, 8 MB) and whose trial holds a recursion over months.  Run:

    /home/user/.venv-alm/bin/python probe_nest.py [--json results/probe_nest.json]

Prints, for each probe, what works, the exact error where it does not, and what is left
cached afterwards (ItemSpaces, collect results, live big arrays).
"""
import gc
import json
import sys
import traceback
import weakref

import numpy as np
import modelx as mx

import solverlib
from solverlib import least_feasible

BIG = 1_000_000          # doubles per path array (8 MB)
RESULTS = {}
ALIVE = []       # weak references to every big array the toy formulas create


class Tracker:
    """Passed to formulas as a class Reference (a function Reference would become a Cells)."""
    @staticmethod
    def track(a):
        ALIVE.append(weakref.ref(a))
        return a


track = Tracker.track


def record(name, ok, detail):
    RESULTS[name] = {'ok': ok, **detail}
    print('%-34s %-5s %s' % (name, 'OK' if ok else 'FAIL', json.dumps(detail, default=str)))


def big_arrays():
    gc.collect()
    return sum(1 for r in ALIVE if r() is not None)


def collect_entries(space):
    runner = space._impl.collect_runner
    return len(runner.data) if runner is not None else None


def toy(name):
    m = mx.new_model(name)
    path = m.new_space('Path', formula=lambda k: None)
    path.np = np
    path.BIG = BIG
    path.Tracker = Tracker
    path.new_cells('data', lambda: Tracker.track(np.full(BIG, 1.0 + k)))
    path.new_cells('need', lambda: 100.0 * (1 + k))          # the answer per path

    trial = m.new_space('Trial', formula=lambda k, b, dummy: {'refs': {'path': Path[k]}})
    trial.Path = path
    trial.path = None
    trial.new_cells('one', lambda: (0,))
    # a monthly recursion; the trial is feasible iff b >= need
    trial.new_cells('cash', lambda u: b - path.need() if u == 0 else cash(u - 1) + 0.0 * path.data()[u])
    trial.new_cells('min_cash', lambda: min(cash(u) for u in range(12)))
    trial.set_collect(over={'dummy': trial.one},
                      outputs=lambda: {'sum': {'min_cash': min_cash()}})
    return m, path, trial


def probe_e1_driver():
    """E1: Trial(k, b, dummy) collected over a one-element domain; solver in the driver."""
    m, path, trial = toy('E1')
    try:
        out = {}
        for k in range(3):
            r = least_feasible(lambda b: trial.collect(k, b).sum.min_cash >= 0.0, 0.0, 1000.0,
                               xtol=1e-3)
            out[k] = (round(r.x, 3), r.nfev)
        detail = {'answers': out, 'collect_results_cached': collect_entries(trial),
                  'Path_items': len(path.itemspaces), 'Trial_items': len(trial.itemspaces),
                  'big_arrays_alive': big_arrays()}
        del path[0]
        detail['after_del_Path0'] = {'collect_results_cached': collect_entries(trial),
                                     'Path_items': len(path.itemspaces),
                                     'big_arrays_alive': big_arrays()}
        trial.clear_items()
        detail['after_Trial.clear_items'] = {'collect_results_cached': collect_entries(trial)}
        record('E1 one-element domain, driver', True, detail)
    finally:
        m.close()


def probe_e1_cell():
    """E1': the solve as a Cell of Path[k] (solver called from a formula)."""
    m, path, trial = toy('E1cell')
    path.Trial = trial
    path.solverlib = solverlib
    path.new_cells('requirement', lambda: solverlib.least_feasible(
        lambda b: Trial.collect(k, b).sum.min_cash >= 0.0, 0.0, 1000.0, xtol=1e-3).x)
    res = m.new_space('Res')
    res.Path = path
    res.new_cells('req', lambda k: Path[k].requirement())
    try:
        vals = [res.req(k) for k in range(3)]
        detail = {'answers': [round(v, 3) for v in vals],
                  'collect_results_cached': collect_entries(trial),
                  'Path_items': len(path.itemspaces), 'big_arrays_alive': big_arrays()}
        del path[1]
        detail['after_del_Path1'] = {
            'collect_results_cached': collect_entries(trial),
            'Res.req cached keys': sorted(k for k in res.req),
            'big_arrays_alive': big_arrays()}
        record('E1b solve in a Cell of Path[k]', True, detail)
    except Exception as e:
        record('E1b solve in a Cell of Path[k]', False, {'error': repr(e)[:400]})
    finally:
        m.close()


def probe_e2_over_k():
    """E2: Trial2(k, bvec) collected over k, b a tuple of per-path funding (lockstep)."""
    m, path, _ = toy('E2')
    t2 = m.new_space('Trial2', formula=lambda k, bvec: {'refs': {'path': Path[k]}})
    t2.Path = path
    t2.path = None
    t2.new_cells('paths', lambda: (0, 1, 2))
    t2.new_cells('min_cash', lambda: bvec[k] - path.need())
    t2.set_collect(over={'k': t2.paths},
                   outputs=lambda: {'individual': {'min_cash': min_cash()}})
    try:
        lo, hi = [0.0] * 3, [1000.0] * 3
        n = 0
        while max(h - l for l, h in zip(lo, hi)) > 1e-3:
            mid = tuple((l + h) / 2 for l, h in zip(lo, hi))
            r = t2.collect(mid).individual
            n += 1
            for k in range(3):
                if r[k].min_cash >= 0:
                    hi[k] = mid[k]
                else:
                    lo[k] = mid[k]
        record('E2 collect over k, b tuple', True, {
            'answers': [round(h, 3) for h in hi], 'collect_calls': n,
            'collect_results_cached': collect_entries(t2), 'Path_items': len(path.itemspaces),
            'big_arrays_alive': big_arrays()})
    except Exception as e:
        record('E2 collect over k, b tuple', False, {'error': repr(e)[:400]})
    finally:
        m.close()


def probe_child_space_collect():
    """Collect declared on a child Space, reached through an ItemSpace Path[k].Trial."""
    m = mx.new_model('Child')
    path = m.new_space('Path', formula=lambda k: None)
    child = path.new_space('Trial', formula=lambda b, dummy: None)
    child.new_cells('one', lambda: (0,))
    child.new_cells('min_cash', lambda: b - 100.0 * (1 + k))
    try:
        child.set_collect(over={'dummy': child.one},
                          outputs=lambda: {'sum': {'min_cash': min_cash()}})
        item_child = path[1].Trial
        detail = {'type(Path[1].Trial)': type(item_child).__name__}
        try:
            detail['Path[1].Trial[150.0, 0].min_cash()'] = item_child[150.0, 0].min_cash()
        except Exception as e:
            detail['Path[1].Trial[150.0, 0].min_cash()'] = '%s: %s' % (
                type(e).__name__, str(e).splitlines()[0][:200])
        try:
            v = item_child.collect(150.0).sum.min_cash
            record('Path[k].Trial.collect', True, {**detail, 'value': v})
        except Exception as e:
            record('Path[k].Trial.collect', False, {
                **detail, 'error': '%s: %s' % (type(e).__name__, str(e)[:300])})
    except Exception as e:
        record('Path[k].Trial.collect', False, {'error': repr(e)[:400]})
    finally:
        m.close()


def probe_private_item_as_argument():
    """Path collected over k; its private item passes itself (or its Cell) to Trial.collect."""
    m, path, trial = toy('Priv')
    t3 = m.new_space('Trial3', formula=lambda p, b, dummy: {'refs': {'path': p}})
    t3.path = None
    t3.new_cells('one', lambda: (0,))
    t3.new_cells('min_cash', lambda: b - path.need())
    t3.set_collect(over={'dummy': t3.one}, outputs=lambda: {'sum': {'min_cash': min_cash()}})
    path.Trial3 = t3
    path.new_cells('paths', lambda: (0, 1, 2))
    path.new_cells('req', lambda: Trial3.collect(_self, 150.0).sum.min_cash)
    path.set_collect(over={'k': path.paths}, outputs=lambda: {'individual': {'req': req()}})
    try:
        v = path.collect()
        record('private Path item as Trial arg', True, {'value': repr(v)})
    except Exception as e:
        record('private Path item as Trial arg', False, {
            'error': '%s: %s' % (type(e).__name__, ' | '.join(str(e).splitlines()[:3])[:400])})
    finally:
        m.close()


class Handle:
    """Arrays of one path behind identity hashing (a 'path data' value)."""
    __slots__ = ('data', 'need', '__weakref__')

    def __init__(self, data, need):
        self.data, self.need = data, need


def probe_handle_argument():
    """Path collected over k; path data built in the private item, passed as a Handle."""
    m = mx.new_model('Handle')
    path = m.new_space('PathC', formula=lambda k: None)
    t4 = m.new_space('Trial4', formula=lambda h, b, dummy: None)
    t4.new_cells('one', lambda: (0,))
    t4.new_cells('min_cash', lambda: b - h.need + 0.0 * h.data[0])
    t4.set_collect(over={'dummy': t4.one}, outputs=lambda: {'sum': {'min_cash': min_cash()}})
    path.np, path.BIG, path.Handle, path.Trial4, path.Tracker = np, BIG, Handle, t4, Tracker
    path.solverlib = solverlib
    path.new_cells('paths', lambda: (0, 1, 2))
    path.new_cells('handle', lambda: Handle(Tracker.track(np.full(BIG, 1.0 + k)), 100.0 * (1 + k)))
    path.new_cells('req', lambda: solverlib.least_feasible(
        lambda b: Trial4.collect(handle(), b).sum.min_cash >= 0.0, 0.0, 1000.0, xtol=1e-3).x)
    path.set_collect(over={'k': path.paths}, outputs=lambda: {'individual': {'req': req()}})
    try:
        v = path.collect().individual
        detail = {'answers': [round(v[k].req, 3) for k in range(3)],
                  'Trial4_collect_results': collect_entries(t4),
                  'big_arrays_alive (handles retained by Trial4 cache keys)': big_arrays()}
        t4.clear_items()
        detail['after Trial4.clear_items'] = {
            'Trial4_collect_results': collect_entries(t4),
            'PathC_collect_results': collect_entries(path),
            'big_arrays_alive': big_arrays()}
        record('Handle object as collect arg', True, detail)
    except Exception as e:
        record('Handle object as collect arg', False, {'error': repr(e)[:400]})
    finally:
        m.close()


def probe_domain_rules():
    m = mx.new_model('Dom')
    s = m.new_space('S', formula=lambda i, p: None)
    s.new_cells('dom', lambda: ())
    s.new_cells('loans', lambda p: tuple(range(p)))
    s.new_cells('v', lambda: float(i))
    for label, over in (('empty domain', {'i': s.dom}), ('domain with argument', {'i': s.loans})):
        try:
            s.set_collect(over=over, outputs=lambda: {'sum': {'v': v()}})
            s.collect(3)
            record(label, True, {})
        except Exception as e:
            record(label, False, {'error': '%s: %s' % (type(e).__name__,
                                                       ' | '.join(str(e).splitlines()[:3])[:300])})
    m.close()


def probe_per_key_clear():
    """Is there a way to drop ONE collect result (e.g. one trial) without dropping all?"""
    m, path, trial = toy('Clr')
    try:
        trial.collect(0, 10.0)
        trial.collect(0, 20.0)
        found = [a for a in ('clear_at', 'clear_collect', 'del_collect_result')
                 if hasattr(trial, a)]
        try:
            trial.clear_at(0, 10.0)        # clear_at deletes ItemSpaces, keyed by all params
            err = None
        except Exception as e:
            err = '%s: %s' % (type(e).__name__, str(e)[:200])
        record('per-key clear of a collect result', False, {
            'candidate methods present': found, 'Trial.clear_at(0, 10.0)': err,
            'results still cached': collect_entries(trial),
            'only way': 'Trial.clear_items() / clear_all() drops every result of Trial'})
    finally:
        m.close()


if __name__ == '__main__':
    for probe in (probe_e1_driver, probe_e1_cell, probe_e2_over_k, probe_child_space_collect,
                  probe_private_item_as_argument, probe_handle_argument, probe_domain_rules,
                  probe_per_key_clear):
        try:
            probe()
        except Exception:
            traceback.print_exc()
            RESULTS[probe.__name__] = {'ok': False, 'error': traceback.format_exc()[-800:]}
    if '--json' in sys.argv:
        with open(sys.argv[sys.argv.index('--json') + 1], 'w') as f:
            json.dump(RESULTS, f, indent=1, default=str)
