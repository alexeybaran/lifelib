"""Export and compile the core model with the ABS supplier (the core's recipe, ``model/compile``).

usage (from bench/ or tests/): ``compile_model(folder, T, **build_kwargs)``; package
``abs_model`` (exported) and ``abs_model_cy`` (compiled).

Trace sample (owner: small and representative; ranges declared, never inferred).  Types depend
on the branch taken, not on the size of the book or the length of the horizon, so the sample:

* runs the core's own trace runs (``model.compile.trace_specs``, 37 months: rule, LP,
  selection policy, merges, hedged positions on the stress path, forward view, Scaled opening,
  monthly reinvestment, aggregation), the position runs holding the ABS rows instead of the
  core's toy rows, with tranches offered as candidates;
* holds the ABS supplier's deals during the trace to a small set of the same kinds (two
  opening deals, new deals offered at the decisions of 11, 23 and 35; 12 loans each: the Cells,
  branches and argument types are those of any pool) -- a Reference changed in the sample
  only, the compiled package keeps the exported deals;
* visits each ABS Space directly once (a deal, a non-risk and a risk node, their views and
  the deal's waterfall on the path), since collect items are released after use, and the
  re-supply of rows on another path.

Every Cell of the ABS Spaces must be visited (``check_abs_coverage``); the core's coverage is
reported as the core reports it.
"""
import ast
import subprocess
import sys
import time
from pathlib import Path

from model import build as core_build, compile as core_cmp, universe as U
from abslib import params as AP
from . import build as B

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
PKG = 'abs_model'
ABS_SPACES = ('Supplier', 'Deal', 'Node', 'View', 'Wf')
LOCKED = ['ESG', 'CalibMarket', 'Data', 'Scenarios', 'CalibActual', 'CalibValuation',
          'Compression', 'Universe', 'Strategy', 'Runs', 'AbsTerms']

_ENTRY = core_cmp._ENTRY.replace('import almcore_path', 'import abs3_path')


def trace_deals(T):
    p = (1.0, 1.0, 0.99, 0.97)
    return B.make_deals(T, opening=((-1, 12, 11, p), (-2, 12, 12, p)), offers=(11, 23, 35), n_new=12)


def trace_specs(T, opening_book, opening_weights):
    """The core's trace runs, those holding supplied rows holding the trace deals' 8 rows."""
    import dataclasses
    import numpy as np
    sp = core_cmp.trace_specs(T, opening_book, opening_weights)
    out = {}
    for k, s in sp.items():
        o = s.opening
        if o is not None and hasattr(o, 'books') and any(isinstance(b, str) for _, b in o.books):
            units = tuple(np.full(8, 2.0e3) if isinstance(b, str) else u
                          for (_, b), u in zip(o.books, o.units))
            enc = tuple(np.zeros(8) if isinstance(b, str) else e
                        for (_, b), e in zip(o.books, o.encumbered)) if o.encumbered else ()
            s = dataclasses.replace(s, opening=dataclasses.replace(o, units=units, encumbered=enc))
        out[k] = s
    # runs that buy tranches (the core's trace never buys a supplied row: Decision.
    # new_flow_cohort would be typed from its 0 only): cash to invest, only tranches eligible
    from almcore.portfoliolib import RunSpec, StrategySpec
    pos = out[core_cmp.TRACE_BASE].opening
    rich = dataclasses.replace(pos, cash=(('USD', 3.0e6),))
    only = (('eligible', (('sector', ('SPV',)),)),)
    H = min(core_cmp.TRACE_H, T)
    out[core_cmp.TRACE_BASE + 13] = RunSpec(horizon=H, opening=rich, strategy=StrategySpec('mandate', only),
                                            label='trace: LP buys tranches')
    out[core_cmp.TRACE_BASE + 14] = RunSpec(horizon=H, opening=rich, strategy=StrategySpec('rule', only),
                                            label='trace: rule buys tranches')
    return out


SAMPLE = '''"""Trace sample of the core model with the ABS supplier (absmodel/compile.py: coverage)."""
import json
import sys
sys.setrecursionlimit(100_000)
_saved = list(sys.path)
sys.path.append({root!r})
import abs3_path
sys.path[:] = _saved + [p for p in sys.path if p not in _saved]
from {pkg} import mx_model as m
from model import compile as cmp, views
from absmodel import compile as acmp

TB, H = cmp.TRACE_BASE, cmp.TRACE_H
T = int(m.Path.horizon)
deals = acmp.trace_deals(T)
S = m.Path.Supplier
for sp in (S, S.Deal, S.Deal.Node):
    sp.deals = deals
# aggregation over a short trace run (set before any path item exists: items copy References)
m.Path.agg_runs, m.Path.agg_months, m.Path.agg_closes = (TB + 12,), (0, 1), (-1,)
m.Path.path_ids = (0,)
PROD = hasattr(m.Path.Liabilities, 'actual_sums')
if PROD:
    m.Compression.sample_points = cmp.trace_points(m.Compression.Data)
CAL = m.Compression.CalibValuation is not None
if CAL:
    m.Compression.ratio = 2.0
STRESS, FWD = {stress_id}, views.forward_id(0, 12)
plan = {{0: (0, 1, 2, 3, 4, 9, 10, 11, 13, 14), STRESS: (5, 6, 7), FWD: (8,)}}
for s, ks in plan.items():
    P = m.Path[s]
    for k in ks:
        R = P.Run[TB + k]
        for t in range(R.v0() - 1, R.last() + 1):
            R.cash(t); R.coll(t); R.qty(t); R.value(t); R.enc(t)
        for t in range(R.v0(), R.last() + 1):
            R.month_row(t); R.call_pre(t)
            if R.is_decision(t):
                R.buffer(t); R.buffer_after(t); R.reinvest_sold(t)
        for t in range(R.v0(), R.last() + 1):
            if R.is_decision(t):
                D = R.Decision[t]
                D.plan(); D.gap_pre(); D.gap_post(); D.n_offered(); D.new_flow_cohort()
                D.new_cohort(); D.new_units(); D.new_flow_units(); D.pool_values()
        R.position(R.last()); R.id_opening(); R.live_flows(R.last()); R.saa_drift(R.last())
    L = P.Liabilities
    for c in m.Path.closes:
        if c < H:
            L.value(c, -1); L.sensitivities(c)
    L.expected_flows(-1)
P0 = m.Path[0]
P0.Supplier.candidates(11); P0.Supplier.candidates(5); P0.Supplier.flowbook(23)
P0.Supplier.resupply(((-1, 0), (-2, 3)))
D = P0.Supplier.Deal[-1]                     # each ABS Space directly once (collect releases)
D.tables(); D.R(); D.zs(); D.coupons(); D.dom()
for a in (0, 5):                               # a risk node (the cut-off) and one without risk
    N = D.Node[a]
    N.out(); N.dom()
    W = N.View[0]
    for w in range(a + 1, a + 61):           # every waterfall Cell, explicitly (branches)
        for j in range(4):
            W.cash(w, j)
        W.gbal(w, 0); W.loss_limit(w); W.release(w); W.cumloss(w); W.failed(w); W.res(w)
    N.collect_outputs()
D.collect_outputs()
for w in range(1, 30):
    for j in range(4):
        D.Wf.cash(w, j)
if PROD:
    P0.Liabilities.compression_error()
m.Runs.state(0, TB, 11)
m.Path.collect()
m.Path[0].collect_outputs()
if PROD:
    i0 = m.Compression.sample_points[0]
    P0.Liabilities.Actual[i0].collect_outputs()
    P0.Liabilities.Valuation[11, i0, -1].collect_outputs()
    if CAL:
        m.CalibActual[i0, 0].collect_outputs()
        m.CalibValuation[-1, i0, 0, -1].collect_outputs()
cov = cmp.check_coverage(m, calibrate=CAL)
cov['abs_unvisited'] = acmp.check_abs_coverage(m)
bought = [t for k in (13, 14) for t in (11, 23) if len(m.Path[0].Run[TB + k].decision(t)['flow_units'])]
if not bought:
    raise SystemExit('trace sample: no tranche bought (Decision.new_flow_cohort untraced)')
import time
open('trace_done.txt', 'w').write(repr(time.time()))
json.dump(cov, open('trace_coverage.json', 'w'), indent=1)
if cov['abs_unvisited']:
    raise SystemExit('trace sample: ABS Cells never visited: ' + repr(cov['abs_unvisited']))
'''


def check_abs_coverage(model):
    """ABS Cells (Spaces ``ABS_SPACES``) without a value in any item of the sample."""
    cov = core_cmp.check_coverage(model, calibrate=True)
    seen, cells = {}, {}

    def walk(sp):
        cls = type(sp).__name__[3:] if type(sp).__name__.startswith('_c_') else type(sp).__name__
        for slot in getattr(type(sp), '__slots__', ()):
            if slot.startswith('_v_'):
                name = slot[3:]
                cells.setdefault(cls, set()).add(name)
                v = getattr(sp, slot, None)
                hit = getattr(sp, '_has_' + name, None) if hasattr(sp, '_has_' + name) else None
                if hit or (hit is None and v):
                    seen.setdefault(cls, set()).add(name)
        for child in list(getattr(sp, '_mx_spaces', {}).values()):
            walk(child)
        for item in list(getattr(sp, '_mx_itemspaces', {}).values()):
            walk(item)

    for sp in model._mx_spaces.values():
        walk(sp)
    out = []
    for cls in ABS_SPACES:
        out += [f'{cls}.{n}' for n in sorted(cells.get(cls, set()) - seen.get(cls, set()))]
    del cov
    return out


def spec(T, n_shocks):
    s = core_cmp.spec(T, n_shocks, False)
    nw, lag = AP.NW, AP.LAG
    wf = {'cells_param_size': {'w': (-1, nw + lag + 1), 'j': (0, 8), 'k': (0, 6), 'g': (0, 8)}}
    s['spaces']['AbsWaterfall'] = wf
    s['spaces']['Path']['spaces']['Supplier'] = {
        'cells_param_size': {'m': (0, T + nw + 1), 'i': (-64, T + 1), 'dm': (-1, T + 1)},
        'spaces': {'Deal': {'cells_param_size': {'a': (0, nw), 'j': (0, 8)},
                            'spaces': {'Wf': wf,
                                       'Node': {'cells_param_size': {'x': (0, 8)},
                                                'spaces': {'View': wf}}}}}}
    return s


def export(folder, T, package=PKG, **kw):
    import shutil
    folder = Path(folder).resolve()
    folder.mkdir(parents=True, exist_ok=True)
    for table in core_build.PRODUCT.glob('*.csv'):
        shutil.copyfile(table, folder / table.name)
    m = B.build_model(horizon=T, **kw)
    t0 = time.perf_counter()
    try:
        if (folder / package).exists():
            shutil.rmtree(folder / package)
        m.export(folder / package, locked_spaces=[n for n in LOCKED if n in m.spaces])
    finally:
        m.close()
    return time.perf_counter() - t0


def load(folder, package=PKG):
    import importlib
    folder = str(Path(folder).resolve())
    if folder not in sys.path:
        sys.path.insert(0, folder)
    return importlib.import_module(package).mx_model


def compile_model(folder, T, python=None, ranges_T=None, jobs=1, **kw):
    """Export with the core's trace runs registered (ABS rows in place of the toy's), trace
    the sample, compile with the declared ranges and check none was inferred (as the core).
    ``ranges_T``: the largest horizon the ranges are declared for (default T): a small model
    (T = 48, a small book) compiled with ``ranges_T=600`` runs W1 once W1's inputs are bound
    to it (``bind``).  ``jobs`` > 1: modelx-cython translates only (``--translate-only``)
    and the generated ``setup.py`` is built with ``build_ext --inplace --parallel jobs`` (gcc
    on the extension modules in parallel; modelx-cython builds them one after another)."""
    import json
    import resource
    folder = Path(folder).resolve()
    t0 = time.perf_counter()
    ob = kw.get('opening_book') or U.opening_book()
    ow = kw.get('opening_weights')
    ow = U.opening_weights() if ow is None else ow
    specs = dict(kw.pop('specs', None) or core_build.default_specs(T))
    specs.update(trace_specs(T, ob, ow))
    ex = export(folder, T, specs=specs, **kw)
    (folder / 'spec.py').write_text(repr(spec(ranges_T or T, core_build.N_RISK + 2)) + '\n')
    (folder / 'sample.py').write_text(SAMPLE.format(root=str(ROOT), pkg=PKG,
                                                    stress_id=core_build.STRESS_ID))
    t1 = time.perf_counter()
    start = time.time()
    (folder / 'trace_done.txt').unlink(missing_ok=True)
    extra = ['--translate-only'] if jobs > 1 else []
    with open(folder / 'compile.log', 'w') as stream:
        done = subprocess.run([python or sys.executable, '-c', _ENTRY.format(root=str(ROOT)), PKG,
                               '--sample', 'sample.py', '--spec', 'spec.py', '--log-level', 'INFO']
                              + extra, cwd=folder, stdout=stream, stderr=subprocess.STDOUT)
    t_tr = time.perf_counter()
    if jobs > 1 and done.returncode == 0:
        with open(folder / 'compile.log', 'a') as stream:
            done = subprocess.run([python or sys.executable, 'setup.py', 'build_ext', '--inplace',
                                   '--parallel', str(int(jobs))],
                                  cwd=folder, stdout=stream, stderr=subprocess.STDOUT)
    t2 = time.perf_counter()
    rss = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss / 1024.0
    trace_s = core_cmp._trace_seconds(folder, start)
    bad = core_cmp.check_declared(folder / (PKG + '_cy')) if done.returncode == 0 else None
    out = dict(export_s=ex, trace_compile_s=t2 - t1, trace_s=trace_s, total_s=t2 - t0,
               translate_s=t_tr - t1, build_s=t2 - t_tr, jobs=jobs, ranges_T=ranges_T or T,
               peak_rss_mb=rss, exit=done.returncode, undeclared=bad)
    (folder / 'compile_stats.json').write_text(json.dumps(out, indent=1))
    print(json.dumps(out))
    return done.returncode if not bad else 3


def _is_data(v):
    """A Reference value that is input data (not a modelx Space, a module or a class)."""
    import types
    if isinstance(v, (types.ModuleType, type)):
        return False
    return not hasattr(v, '_space') and not hasattr(v, '_mx_spaces')


def bind(target, source):
    """Give the compiled model ``target`` the inputs of ``source`` (an exported model of the
    same build, e.g. W1): every Reference holding data -- horizon, books, templates, deals,
    run specs, ranges of closes and months -- is set on each static Space of ``target`` from
    the same Space of ``source``, before anything is calculated (items copy their References
    from these Spaces when created).  References to Spaces and modules are left as they are.
    Returns the number of References set."""
    n = 0

    def walk(t, s):
        nonlocal n
        names = [k for k in getattr(type(s), '__slots__', ()) if not k.startswith('_')]
        kids = set(getattr(s, '_mx_spaces', {}) or {})
        for k in names:
            if k in kids or not hasattr(s, k):
                continue
            v = getattr(s, k)
            if _is_data(v) and hasattr(t, k):
                setattr(t, k, v)
                n += 1
        for k in kids:
            walk(getattr(t, k), getattr(s, k))

    for k in source._mx_spaces:
        walk(getattr(target, k), getattr(source, k))
    return n
