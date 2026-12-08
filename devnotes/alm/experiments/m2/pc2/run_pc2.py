"""PC2 + PC3: the compiled liability block as a component, against the same block compiled inside
the whole model (J1). One mode per process; DIR holds the packages built by mx2cy.

  python run_pc2.py DIR whole            compiled whole model, inputs bound for 2,000 points
  python run_pc2.py DIR loop             a plain Python month loop steps the Component (J4 / A2s)
  python run_pc2.py DIR live             live modelx host, the Component held as a Reference
  python run_pc2.py DIR exported         the live host exported, then imported and run
  python run_pc2.py DIR blockonly        the bare compiled block driven with the rates of 'whole'
  python run_pc2.py DIR pc3              Reference changes in the exported host (PC3)
Results are written to DIR/pc2_<mode>.json; 'whole' must run first (the reference).
"""
import importlib
import json
import math
import pickle
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
D = Path(sys.argv[1]).resolve()
MODE = sys.argv[2]
sys.path.insert(0, str(D))
sys.setrecursionlimit(20000)
T = 600

import model  # noqa: E402
from modelx_cython.binding import bind_mapping  # noqa: E402
from modelx_cython.component import Component  # noqa: E402

LIAB_IN = model.make_inputs()
HOST_IN = model.host_inputs()


def component():
    return Component('LiabBlock_nomx_cy', 'Liab', LIAB_IN, {'rates': T + 1}, ('net_cf',))


def save(res):
    (D / f'pc2_{MODE}.json').write_text(json.dumps(res, indent=1))


def compare(asset, liab, cred):
    ref = json.loads((D / 'pc2_whole.json').read_text())
    out = {}
    for name, xs in (('asset', asset), ('liab_cf', liab), ('cred', cred)):
        rs = [float.fromhex(h) for h in ref[name]]
        out[name + '_bit_equal'] = all(a == b for a, b in zip(xs, rs))
        out[name + '_max_rel_diff'] = max(abs(a - b) / max(abs(b), 1e-300) for a, b in zip(xs, rs))
    return out


def hexes(xs):
    return [float(x).hex() for x in xs]


def run_forward(space_asset, liab_cf):
    t0 = time.perf_counter()
    for t in range(T + 1):
        space_asset.asset(t)
    el = time.perf_counter() - t0
    return el, [space_asset.asset(t) for t in range(T + 1)], [liab_cf(t) for t in range(T + 1)], \
        [space_asset.cred(t) for t in range(T + 1)]


if MODE == 'whole':
    m = importlib.import_module('Whole_nomx_cy').mx_model
    m = type(m)()
    bind_mapping(m, {'Liab': LIAB_IN, 'Asset': HOST_IN})
    el, a, l, c = run_forward(m.Asset, m.Liab.net_cf)
    res = dict(mode=MODE, seconds=el, asset=hexes(a), liab_cf=hexes(l), cred=hexes(c),
               reserve600=m.Liab.reserve(T).hex())
    save(res)
    print(json.dumps(dict(mode=MODE, seconds=el, asset600=a[-1])))

elif MODE == 'loop':
    # J4 under A2s: the host's month loop is plain Python, with the host formulas of model.py
    blk = component()
    a0, y, shock = HOST_IN['a0'], HOST_IN['y'], HOST_IN['shock']
    t0 = time.perf_counter()
    asset, liab, cred = [a0], [blk.step(0, rates=0.0)[0]], [0.0]
    for t in range(1, T + 1):
        x = 0.8 * (y + 0.02 * math.tanh(asset[t - 1] / a0 - 1.0)) / 12.0
        c = x if x > 0.0 else 0.0
        cf = blk.step(t, rates=c)[0]
        asset.append(asset[t - 1] * (1.0 + (y / 12.0 + shock[t])) + cf)
        liab.append(cf)
        cred.append(c)
    el = time.perf_counter() - t0
    res = dict(mode=MODE, seconds=el, **compare(asset, liab, cred),
               reserve600_equal=blk.space.reserve(T).hex() == json.loads(
                   (D / 'pc2_whole.json').read_text())['reserve600'])
    save(res)
    print(json.dumps(res))

elif MODE in ('live', 'exported'):
    import modelx as mx
    host = model.build_host(component(), name='HostLive')
    if MODE == 'exported':
        mx.export_model(host, D / 'Host_nomx')
        host.close()
        importlib.invalidate_caches()
        host = importlib.import_module('Host_nomx').mx_model
    a = host.Asset
    el, asset, liab, cred = run_forward(a, a.liab_cf)
    res = dict(mode=MODE, seconds=el, **compare(asset, liab, cred), resets=a.blk.resets)
    save(res)
    print(json.dumps(res))

elif MODE == 'blockonly':
    ref = json.loads((D / 'pc2_whole.json').read_text())
    cred = [float.fromhex(h) for h in ref['cred']]
    m = importlib.import_module('LiabBlock_nomx_cy').mx_model
    m = type(m)()
    rates = np.full(T + 1, np.nan)
    bind_mapping(m, {'Liab': dict(LIAB_IN, rates=rates)})
    s = m.Liab
    t0 = time.perf_counter()
    out = []
    for t in range(T + 1):
        rates[t] = cred[t]
        out.append(s.net_cf(t))
    el = time.perf_counter() - t0
    res = dict(mode=MODE, seconds=el,
               liab_cf_bit_equal=all(x == float.fromhex(h) for x, h in zip(out, ref['liab_cf'])))
    save(res)
    print(json.dumps(res))

elif MODE == 'pc3':
    # Exported host: does a Reference change reach cached values? Run with the a0 of the
    # reference, change a0, read again; compare with a fresh instance given the new a0 first.
    import modelx as mx
    host = model.build_host(component(), name='HostPC3')
    mx.export_model(host, D / 'HostPC3_nomx')
    host.close()
    e = importlib.import_module('HostPC3_nomx').mx_model
    before = e.Asset.asset(T)
    res = dict(mode=MODE)
    try:
        e.Asset.a0 = 4.0e8
        res['set_error'] = None
    except Exception as exc:    # noqa: BLE001
        res['set_error'] = f'{type(exc).__name__}: {exc}'
    after = e.Asset.asset(T)
    fresh = type(e)()
    fresh.Asset.a0 = 4.0e8      # before anything is calculated: no stale value possible
    expect = fresh.Asset.asset(T)
    res.update(before=float(before), after_change=float(after), fresh_with_new_a0=float(expect),
               stale=bool(after == before), fresh_equal=bool(after == expect),
               component_resets=e.Asset.blk.resets)
    # a block input changed: a new Component with another lapse, assigned to the Reference
    blk2 = Component('LiabBlock_nomx_cy', 'Liab', dict(LIAB_IN, lapse=0.006), {'rates': T + 1},
                     ('net_cf',))
    e.Asset.blk = blk2
    after2 = e.Asset.asset(T)
    fresh2 = type(e)()
    fresh2.Asset.a0 = 4.0e8
    fresh2.Asset.blk = pickle.loads(pickle.dumps(blk2))
    res.update(after_block_change=float(after2),
               block_change_fresh=bool(after2 == fresh2.Asset.asset(T)),
               block_change_stale=bool(after2 == after))
    save(res)
    print(json.dumps(res))

elif MODE == 'pc3live':
    # the same changes in live modelx, whose graph clears dependents of a Reference
    host = model.build_host(component(), name='HostPC3Live')
    a = host.Asset
    before = a.asset(T)
    a.a0 = 4.0e8
    after = a.asset(T)
    fresh = model.build_host(component(), name='HostPC3LiveFresh')
    fresh.Asset.a0 = 4.0e8
    expect = fresh.Asset.asset(T)
    res = dict(mode=MODE, before=float(before), after_change=float(after),
               fresh_equal=bool(after == expect), stale=bool(after == before),
               component_resets=a.blk.resets)
    a.blk = Component('LiabBlock_nomx_cy', 'Liab', dict(LIAB_IN, lapse=0.006), {'rates': T + 1},
                      ('net_cf',))
    after2 = a.asset(T)
    fresh.Asset.blk = Component('LiabBlock_nomx_cy', 'Liab', dict(LIAB_IN, lapse=0.006),
                                {'rates': T + 1}, ('net_cf',))
    res.update(after_block_change=float(after2),
               block_change_fresh=bool(after2 == fresh.Asset.asset(T)),
               block_change_stale=bool(after2 == after))
    save(res)
    print(json.dumps(res))

elif MODE == 'stepcost':
    # the Component's own cost per call: step() on months already computed (cache hits), and
    # the bare compiled call net_cf(t) on the same instance, minimum of 20 passes of 600 months
    blk = component()
    a0, y, shock = HOST_IN['a0'], HOST_IN['y'], HOST_IN['shock']
    rates = []
    asset = a0
    for t in range(1, T + 1):
        x = 0.8 * (y + 0.02 * math.tanh(asset / a0 - 1.0)) / 12.0
        c = x if x > 0.0 else 0.0
        rates.append(c)
        asset = asset * (1.0 + (y / 12.0 + shock[t])) + blk.step(t, rates=c)[0]
    f = blk.space.net_cf
    best_step, best_bare = [], []
    for _ in range(20):
        t0 = time.perf_counter()
        for t in range(1, T + 1):
            blk.step(t, rates=rates[t - 1])
        best_step.append(time.perf_counter() - t0)
        t0 = time.perf_counter()
        for t in range(1, T + 1):
            f(t)
        best_bare.append(time.perf_counter() - t0)
    res = dict(mode=MODE, step_us=min(best_step) / T * 1e6, bare_us=min(best_bare) / T * 1e6,
               resets=blk.resets)
    save(res)
    print(json.dumps(res))
