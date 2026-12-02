"""Minimal reproducers of the residual gaps, on a toy (no NumPy work), live and exported.

    /home/user/.venv-alm/bin/python repro_gaps.py [--json results/repro_gaps.json]

G1  A formula of a temporary collect item cannot release an item of its own child Space:
    `del Trial[b]` raises in live modelx (TypeError: 'Namespace' object does not support item
    deletion) and WORKS in the export (and in the compiled model: probe_release.py).
G2  `collect` is not available on a child Space of a temporary item (live and export).
G3  (L1) a durable item's cached data cannot be released without invalidating the answers
    computed from it: `del Path[k]` (or clear) also clears `Path[k].answer()` and `Res.req(k)`.
G4  (L1) one durable collect result cannot be released: there is no per-key release in live
    modelx (`clear_items()` drops all), only the private dict in an export.
"""
import gc
import json
import shutil
import sys
import weakref

import modelx as mx

OUT = '/home/user/alm_build/p-child/xlevels/repro_gaps'
ALIVE = []


class Big:
    """Stands for a 30 MB trial state; weakly tracked."""
    def __init__(self, n):
        self.n = n
        ALIVE.append(weakref.ref(self))


def alive():
    gc.collect()
    return sum(1 for r in ALIVE if r() is not None)


class Probe:
    LOG = []

    @staticmethod
    def note():
        Probe.LOG.append(alive())
        return 0.0


def build():
    m = mx.new_model('Gaps')
    # L2 shape: Path collected over k, child Trial[b]
    p = m.new_space('Path', formula=lambda k: None)
    p.ids = (0, 1)
    p.Big = Big
    p.Probe = Probe
    p.new_cells('data', lambda: Big(k))
    t = p.new_space('Trial', formula="lambda b: {'refs': {'path': pspace}}")
    t.pspace = p
    t.path = None
    t.Big = Big
    t.new_cells('state', lambda: Big(b))
    t.new_cells('resid', lambda: b - 10.0 * (path.data().n + 1) + 0.0 * state().n)
    t.new_cells('one', lambda: (0,))
    p.new_cells('g1', """def g1():
    s = 0.0
    for bb in (1.0, 2.0, 3.0):
        s += Trial[bb].resid()
        del Trial[bb]
        Probe.note()
    return s""")
    p.new_cells('g2', "lambda: Trial.collect(5.0).sum.r")
    p.mode = 'g1'
    p.new_cells('out', "lambda: g1() if mode == 'g1' else g2()")
    p.set_collect(over={'k': 'ids'}, outputs=lambda: {'individual': {'out': out()}})
    # L1 shape: durable PathD[k] with an answer Cell; Res.req(k) reads it
    pd = m.new_space('PathD', formula=lambda k: None)
    pd.Big = Big
    pd.new_cells('data', lambda: Big(k))
    pd.new_cells('answer', lambda: 10.0 * (data().n + 1))
    res = m.new_space('Res')
    res.PathD = pd
    res.new_cells('req', lambda k: PathD[k].answer())
    return m


def run(m, label, results):
    def attempt(name, f):
        Probe.LOG.clear()
        try:
            v = f()
            results[label + ' ' + name] = {'ok': True, 'value': repr(v)[:200],
                                           'alive_after_each_trial': list(Probe.LOG)}
        except Exception as e:
            results[label + ' ' + name] = {'ok': False,
                                           'error': (type(e).__name__ + ': ' + str(e))[:300]}
        print(label, name, json.dumps(results[label + ' ' + name])[:400])

    live = hasattr(m.Path, '_impl')
    m.Path.mode = 'g1'
    attempt('G1 del Trial[b] in a temporary item', lambda: m.Path.collect().individual[0].out)
    if live:
        m.Path.mode = 'g2'
        attempt('G2 Trial.collect in a temporary item', lambda: m.Path.collect().individual[0].out)
    else:
        attempt('G2 Trial.collect in a temporary item (direct item)',
                lambda: m.Path[0].Trial.collect(5.0))

    def g3():
        r = m.Res.req(0) if live else m.Res.req(0)
        before = alive()
        del m.PathD[0]
        after = alive()
        if live:
            cached = list(m.Res.req)          # keys still cached in Res.req
        else:
            cached = 'export: no dependency tracking; Res.req keeps its value (stale if inputs change)'
        return {'answer': r, 'alive_before_del': before, 'alive_after_del': after,
                'Res.req cached keys after del PathD[0]': cached}
    attempt('G3 del PathD[k] also clears the answer', g3)

    def g4():
        if live:
            return {'has_clear_at_on_collect': hasattr(m.Path.collect, 'clear_at'),
                    'public_per_key_release': [a for a in dir(m.Path) if 'collect' in a]}
        return {'export_collect_cache_is_private_dict': type(m.Path._mx_collect_cache).__name__}
    attempt('G4 per-key release of a collect result', g4)


def main():
    results = {}
    m = build()
    run(m, 'live', results)
    m.Path.mode = 'g1'
    shutil.rmtree(OUT, ignore_errors=True)
    m.export(OUT + '/gaps_pkg')
    m.close()
    sys.path.insert(0, OUT)
    import gaps_pkg
    run(gaps_pkg.mx_model, 'export', results)
    if len(sys.argv) > 2:
        open(sys.argv[2], 'w').write(json.dumps(results, indent=1))


if __name__ == '__main__':
    main()
