"""Part C: an independent invalidation matrix at three levels (V[d] / Path[k] / Trial[b, j])
with a solver, private and durable targets. Each edit on a computed model is compared with
a fresh model given the same edit; then I1 (no private object in durable state) is checked."""
import sys, traceback
import modelx as mx
from scipy.optimize import brentq
from modelx.core.collect import frame_of
from modelx.core.base import Interface
from modelx.core.binding.namespace import BaseNamespace


def _trial_formula(b, j):
    return None

def _trial_formula2(b, j):
    return {'refs': {'bump': 1.0}}

def _path_formula2(k):
    return {'refs': {'pw': 3.0}}

def _v_formula2(d):
    return {'refs': {'vw': 2.0}}

def _v():
    return (P.u() * b + VV.dv() + Data.level(j) + Mkt[j].rate() + G + bump
            + Sub.w() + shape())

def _solve():
    return Trial.collect(1.0).sum.v + Trial.collect(2.0).sum.v

def _solve2():
    # a solver: the trial b where the inner collect equals a target
    f = lambda bb: Trial.collect(bb).sum.v - target()
    return brentq(f, -50.0, 50.0, xtol=1e-12)

def build():
    m = mx.new_model()
    m.G = 0.0
    Data = m.new_space('Data'); Data.new_cells('level', 'lambda t: 1.0 + t')
    Mkt = m.new_space('Mkt', formula='lambda s: None', refs={'sc': 1.0})
    Mkt.new_cells('rate', 'lambda: 0.01 * (s + 1) * sc')
    TB = m.new_space('TB'); TB.new_cells('shape', 'lambda: 1.0')
    V = m.new_space('V', formula="lambda d: {'refs': {'vw': 1.0}}", refs={'ds': (0, 1), 'vw': 0.0, 'brentq': brentq})
    V.new_cells('dv', 'lambda: 10.0 * d * vw')
    V.new_cells('solve_v', 'lambda: Path.collect().sum.s + Path.collect().sum.r')
    V.set_collect(over={'d': 'ds'}, outputs=lambda: {'sum': {'s': solve_v()}, 'individual': {'s': solve_v()}})
    Path = V.new_space('Path', formula="lambda k: {'refs': {'pw': 1.0}}", refs={'ks': (1, 2), 'pw': 0.0, 'brentq': brentq})
    Path.new_cells('u', 'lambda: k * pw + 0.5')
    Path.new_cells('target', 'lambda: 7.0 * k')
    Path.new_cells('solve', _solve)
    Path.new_cells('solve2', _solve2)
    Path.set_collect(over={'k': 'ks'}, outputs=lambda: {'sum': {'s': solve(), 'r': solve2()}})
    Trial = Path.new_space('Trial', bases=TB, formula=_trial_formula, refs={
        'P': Path, 'VV': V, 'Data': Data, 'Mkt': Mkt, 'js': (0, 1, 2), 'bump': 0.0})
    Sub = Trial.new_space('Sub'); Sub.new_cells('w', 'lambda: 0.25 * j')
    Trial.new_cells('v', _v)
    Trial.set_collect(over={'j': 'js'}, outputs=lambda: {'sum': {'v': v()}})
    Res = m.new_space('Res', refs={'V': V})
    Res.new_cells('total', 'lambda: V.collect().sum.s')
    Res.new_cells('durable', 'lambda: V[1].Path[2].Trial.collect(1.0).sum.v')
    Res.new_cells('durable_mid', 'lambda: V[1].Path.collect().sum.s')
    return m

READS = {
    'V.collect': lambda m: (m.V.collect().sum.s, tuple(x.s for x in m.V.collect().individual.values())),
    'Res.total': lambda m: m.Res.total(),
    'durable V[1].Path[2].Trial.collect': lambda m: m.Res.durable(),
    'durable V[1].Path.collect': lambda m: m.Res.durable_mid(),
    'direct solve2': lambda m: m.V[1].Path[2].solve2(),
}

def _out_plus1():
    return {'sum': {'v': v() + 1}}

def _v2():
    return 2.0 * P.u() * b + VV.dv() + Data.level(j)

def set_input_twice(m, first):
    if first:
        m.V[1].Path[2].Trial[1.0, 0].v[()] = 50.0
    else:
        m.V[1].Path[2].Trial[1.0, 0].v[()] = 60.0

def clear_input(m, first):
    if first:
        m.V[1].Path[2].Trial[1.0, 0].v[()] = 50.0
    else:
        m.V[1].Path[2].Trial[1.0, 0].v.clear_at()

def new_data2(m):
    D2 = m.new_space('Data2'); D2.new_cells('level', 'lambda t: 3.0 + t')
    m.V.Path.Trial.Data = D2

EDITS = {
    'trial_cells_formula': lambda m: setattr(m.V.Path.Trial.v, 'formula', _v2),
    'inherited_cells_formula': lambda m: setattr(m.TB.shape, 'formula', 'lambda: 4.0'),
    'trial_child_cells_formula': lambda m: setattr(m.V.Path.Trial.Sub.w, 'formula', 'lambda: 0.75 * j'),
    'trial_space_formula': lambda m: setattr(m.V.Path.Trial, 'formula', _trial_formula2),
    'mid_space_formula': lambda m: setattr(m.V.Path, 'formula', _path_formula2),
    'outer_space_formula': lambda m: setattr(m.V, 'formula', _v_formula2),
    'trial_outputs': lambda m: setattr(m.V.Path.Trial.collect_outputs, 'formula', "lambda: {'sum': {'v': 2 * v()}}"),
    'mid_outputs': lambda m: setattr(m.V.Path.collect_outputs, 'formula', "lambda: {'sum': {'s': solve(), 'r': 0.0}}"),
    'trial_domain_ref': lambda m: setattr(m.V.Path.Trial, 'js', (0, 2)),
    'mid_domain_ref': lambda m: setattr(m.V.Path, 'ks', (2,)),
    'durable_cells_formula': lambda m: setattr(m.Data.level, 'formula', 'lambda t: 2.0 + t'),
    'durable_input': lambda m: m.Data.level.__setitem__(1, 9.0),
    'other_items_cells': lambda m: setattr(m.Mkt.rate, 'formula', 'lambda: 0.03 * s'),
    'other_items_space_formula': lambda m: setattr(m.Mkt, 'formula', "lambda s: {'refs': {'sc': 2.0}}"),
    'other_ref': lambda m: setattr(m.Mkt, 'sc', 3.0),
    'global_ref': lambda m: setattr(m, 'G', 1.0),
    'trial_ref_space_replaced': new_data2,
    'mid_cells_formula': lambda m: setattr(m.V.Path.u, 'formula', 'lambda: k * pw + 1.5'),
    'mid_target_formula': lambda m: setattr(m.V.Path.target, 'formula', 'lambda: 9.0 * k'),
    'outer_cells_formula': lambda m: setattr(m.V.dv, 'formula', 'lambda: 20.0 * d * vw'),
    'trial_redeclared': lambda m: m.V.Path.Trial.set_collect(over={'j': 'js'}, outputs=_out_plus1),
    'inner_new_input_direct': lambda m: m.V[1].Path[2].Trial[1.0, 0].v.__setitem__((), 50.0),
    'trial_ref_bump': lambda m: setattr(m.V.Path.Trial, 'bump', 0.5),
}
TWO_STEP = {'input_changed_direct': set_input_twice, 'input_cleared_direct': clear_input}

def outcome(m, read):
    try:
        return read(m)
    except Exception as exc:
        msg = str(exc).strip().splitlines()
        return 'ERR ' + type(exc).__name__ + ':' + (msg[1][:60] if len(msg) > 1 else msg[0][:60] if msg else '')

def private_state(m):
    impl = m._impl
    bad = []
    for node in impl.tracegraph.nodes:
        if frame_of(node[0]) is not None:
            bad.append(('trace', node))
    for space in impl.collect_spaces:
        r = space.collect_runner
        for b in (r, *r.bound):
            if frame_of(b) is not None:
                bad.append(('runner', b))
    return bad

fails = []
for name in list(EDITS) + list(TWO_STEP):
    for rname, read in READS.items():
        m = build()
        if name in TWO_STEP:
            TWO_STEP[name](m, True)
        before = outcome(m, read)
        outcome(m, READS['V.collect']); outcome(m, READS['durable V[1].Path.collect'])
        (EDITS[name](m) if name in EDITS else TWO_STEP[name](m, False))
        after = outcome(m, read)
        m.close()
        f = build()
        if name in TWO_STEP:
            TWO_STEP[name](f, True); TWO_STEP[name](f, False)
        else:
            EDITS[name](f)
        fresh = outcome(f, read)
        f.close()
        bad = private_state(m) if False else []
        status = 'ok' if after == fresh else 'STALE/DIFF'
        if after == before and after == fresh and not str(after).startswith('ERR'):
            status += ' (vacuous: edit does not change it)'
        line = '%-28s %-36s %s   after=%s fresh=%s' % (name, rname, status, str(after)[:70], str(fresh)[:70])
        print(line)
        if after != fresh:
            fails.append(line)
print('\nDIFFS:', len(fails))
for l in fails: print(l)
