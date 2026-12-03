"""Compile the exported core model with modelx-cython (dv01_sec's recipe).

usage: python -m model.compile DIR T
Exports to DIR/core_model, writes spec.py and sample.py, runs the compiler (log:
DIR/compile.log); the compiled package is DIR/core_model_cy.  almcore is NOT compiled into the
model package: Cells call the separately built almcore copy (one distribution of the kernel
types, ARCHITECTURE 6)."""
import ast
import subprocess
import sys
import time
from pathlib import Path

from . import build, export

HERE = Path(__file__).resolve().parent

_ENTRY = """
import sys, threading
sys.setrecursionlimit(20_000)
threading.stack_size(268_435_455)
sys.path.insert(0, {root!r})
import almcore_path
from modelx_cython.cli import entry_point_main
sys.argv[0] = 'modelx_cython'
entry_point_main()
"""

TRACE_BASE = 900          # run ids of the trace runs registered in a compiled model
TRACE_H = 37              # their horizon: decisions at the closes of 11, 23 and 35
TRACE_POINTS = 6          # liability policies in the trace: one per stratum, up to this many

SAMPLE = """\"\"\"Trace sample of the core model (owner: small and representative; ranges are declared
in spec.py, never inferred from what the sample visited).

Coverage argument.  Types are what the trace is for: every Cell must be called at least once
with every type of argument and result it takes in a production run.  Those types depend on the
branch taken, not on the size of the book or the length of the horizon, so the sample visits
every branch once on small data:

* trace runs ``TRACE_BASE + k`` (registered in the compiled model, 37 months, small books):
  900 rule from an explicit Position (two currencies of cash, encumbered units, supplied
  FlowBook rows, haircuts on receipts and sales); 901 the mandate LP (same position); 902 the
  selection policy (LP at the first decision, the rule after it; exact reproducibility); 903
  cohorts merged at decisions, selective valuation; 904 merging
  above a threshold; 905-907 a hedged position (payer swap) on the stress path (a margin call)
  held with no buffer (funding sales), a stress buffer reserved for margin (net) and the
  linear buffer (gross, used as cash);
  908 a forward view from node 12 (FromRun of 900); 909 the Scaled opening (the shared opening
  book's unit economics on the path, one decision); 910 the LP with monthly reinvestment (the
  default source, 'hybrid': the decision's purchases, then the SAA); 911 pro-rata reinvestment with monthly cohorts merged; 912 two months, aggregated by
  Path.collect (a collect recomputes its path: kept short); 913 / 914 the LP and the rule
  buying the supplier's rows (flow candidates on and the supplier offering at 11 and 23
  for them, restored after);
* months: every month of those runs: the opening, non-decision months, decision months
  (11, 23, 35), maturities, new cohorts, merges, margin calls with and without a buffer,
  funding sales, a decision-month funding top-up;
* paths: 0, the stress path, the forward view; Path.collect over one path (aggregation);
* liabilities: every close and shock the runs read, on TRACE_POINTS representative policies
  (Compression.sample_points, one per stratum; the compression branch with ratio 2);
* the supplier: its opening rows (every as-of node, every shock of K).

Not visited on purpose: nothing of the core; the product model's Cells that no core output
calls (listed in trace_coverage.json, reported not failed: they are lifelib's).  A Cell or a
Space of the core that the sample did not visit fails the trace (``check_coverage``).
\"\"\"
import json
import sys
sys.setrecursionlimit(20_000)
_saved = list(sys.path)          # the compiler pops its own sys.path[0] after this sample
sys.path.append({root!r})
import almcore_path
sys.path[:] = _saved + [p for p in sys.path if p not in _saved]
from core_model import mx_model as m
from model import compile as cmp, views

TB, H = cmp.TRACE_BASE, cmp.TRACE_H
m.Compression.sample_points = cmp.trace_points(m.Compression.Data)
CAL = m.Compression.CalibValuation is not None       # the calibration pair is built
if CAL:
    m.Compression.ratio = 2.0                         # the compression branch
STRESS, FWD = {stress_id}, views.forward_id(0, 12)
# supplied rows bought at a decision (ABS-3): the candidates offered by the supplier, then
# bought -- Decision.new_flow_cohort / new_flow_units typed from a book, not from their 0
fc, sup = m.Universe.flow_candidates, m.Path.Supplier.supplier
m.Universe.flow_candidates = True
m.Path.Supplier.supplier = dict(sup, offer_months=(11, 23))
try:                                  # an existing item space keeps the old References
    del m.Path[0]
except (KeyError, ValueError):
    pass
P = m.Path[0]
for k in (13, 14):
    R = P.Run[TB + k]
    for t in range(R.v0() - 1, R.last() + 1):
        R.cash(t); R.coll(t); R.qty(t); R.value(t)
    for t in range(R.v0(), R.last() + 1):
        if R.is_decision(t):
            D = R.Decision[t]
            D.plan(); D.flow_pool(); D.new_flow_cohort(); D.new_flow_units(); D.new_cohort()
            D.new_units(); D.n_offered()
    R.position(R.last())
bought = [t for k in (13, 14) for t in range(H) if P.Run[TB + k].is_decision(t)
          and len(P.Run[TB + k].decision(t)['flow_units'])]
m.Universe.flow_candidates = fc
m.Path.Supplier.supplier = sup
del m.Path[0]                         # types are logged at the call; the sample below
                                      # recomputes path 0 with the References restored
if not bought:
    raise SystemExit('trace sample: no supplied row bought (Decision.new_flow_cohort untraced)')
plan = {{0: (0, 1, 2, 3, 4, 9, 10, 11), STRESS: (5, 6, 7), FWD: (8,)}}
for s, ks in plan.items():
    P = P_ = m.Path[s]
    for k in ks:
        R = P.Run[TB + k]
        for t in range(R.v0() - 1, R.last() + 1):
            R.cash(t); R.coll(t); R.qty(t); R.value(t); R.enc(t)
        for t in range(R.v0(), R.last() + 1):
            R.month_row(t); R.call_pre(t)
            if R.is_decision(t):              # where the model reads the buffer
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
P0.Supplier.candidates(11); P0.Supplier.flowbook(11)
P0.Liabilities.compression_error()
m.Runs.state(0, TB, 11)
m.Path.agg_runs, m.Path.agg_months, m.Path.agg_closes = (TB + 12,), (0, 1), (-1,)
m.Path.path_ids = (0,)
m.Path.collect()
m.Path[0].collect_outputs()           # (the collect's own items are released with it)
# the product model's items are released by its collects: one direct item of each, so that
# the coverage report lists the product Cells no core output calls
i0 = m.Compression.sample_points[0]
L0 = P0.Liabilities
L0.Actual[i0].collect_outputs()
L0.Valuation[11, i0, -1].collect_outputs()
if CAL:
    m.CalibActual[i0, 0].collect_outputs()
    m.CalibValuation[-1, i0, 0, -1].collect_outputs()
cov = cmp.check_coverage(m, calibrate=CAL)
import time
open('trace_done.txt', 'w').write(repr(time.time()))
json.dump(cov, open('trace_coverage.json', 'w'), indent=1)
if cov['core_unvisited']:
    raise SystemExit('trace sample: Cells of the core never visited: ' + repr(cov['core_unvisited']))
"""


def trace_points(data, n=TRACE_POINTS):
    """Representative policies for the trace: the first of each stratum (renewal architecture
    x guarantee period x issued / not), up to ``n``."""
    import numpy as np
    arch = np.asarray(data.is_rollover()).astype(int) * 2 + np.asarray(data.is_annual_redeclare()).astype(int)
    key = [f'{a}/{g}/{d < 0}' for a, g, d in zip(arch, data.guar_period(), data.duration_mth())]
    out, seen = [], set()
    for i, k in enumerate(key):
        if k not in seen:
            seen.add(k)
            out.append(i)
    return tuple(out[:n])


def trace_specs(T, opening_book, opening_weights, n_rows=3):
    """The trace runs (``TRACE_BASE + k``): small books built from the opening book (``n_rows``
    packages of each family), horizon ``TRACE_H``; see SAMPLE's coverage argument."""
    import numpy as np
    from almcore import assetlib
    from almcore.assetlib import books
    from almcore.portfoliolib import (RunSpec, StrategySpec, MergePolicy, Position, Scaled, FromRun,
                                      Haircuts, HaircutRule)
    from . import universe as U
    H = min(TRACE_H, T)
    fam = {}
    for p, f in enumerate(opening_book.pk_family):
        fam.setdefault(f, []).append(p)
    rows = np.array(sorted(p for ps in fam.values() for p in ps[:n_rows]))
    small = assetlib.take(opening_book, rows)
    w = np.asarray(opening_weights, float)[rows] * 200.0
    enc = np.zeros(len(rows))
    enc[:2] = 0.3 * w[:2]
    hc = Haircuts((HaircutRule('receipts', 'rating', 'BBB', 0.10),
                   HaircutRule('sales', '*', '*', 0.02, max_months_held=12)))
    pos = Position(books=((0, small), (-2, 'supplier')), units=(w, np.array([1.0e4, 4.0e3])),
                   encumbered=(enc, np.zeros(2)), cash=(('USD', 1.0e5), ('EUR', 2.0e4)))
    sw = books.prepare([U.irs('USD', U.serial(2024, 11, 15), 20, 0.040, True, 'CPTY2')],
                       U.conventions())
    hedged = Position(books=((0, small), (-3, sw)), units=(w, np.array([4.0e5])))
    # monthly reinvestment reads the buffer every month: supplied rows would need the supplier's
    # expectations at monthly nodes (W1 builds it with yearly ones), so these runs hold none
    plain = Position(books=((0, small),), units=(w,), cash=(('USD', 1.0e5), ('EUR', 2.0e4)))
    lp = StrategySpec('mandate')
    nb = (('buffer_method', 'none'),)
    rich = Position(books=((0, small),), units=(w,), cash=(('USD', 3.0e6),))
    spv = (('eligible', (('sector', ('SPV',)),)),)
    k = TRACE_BASE
    return {
        k + 0: RunSpec(horizon=H, opening=pos, haircuts=hc, label='trace: rule, position'),
        k + 1: RunSpec(horizon=H, opening=pos, strategy=lp, label='trace: LP'),
        k + 2: RunSpec(horizon=H, opening=pos, label='trace: selection policy',
                       strategy=StrategySpec('rule', (('use_optimiser', 'first_of_trial'),
                                                      ('reproducibility', 'exact')))),
        k + 3: RunSpec(horizon=H, opening=hedged, valuation='selective',
                       merge=MergePolicy(at_decisions=True), label='trace: merge at decisions'),
        k + 4: RunSpec(horizon=H, opening=hedged, merge=MergePolicy(threshold=2),
                       label='trace: merge above 2'),
        k + 5: RunSpec(horizon=H, opening=hedged, strategy=StrategySpec('none', nb),
                       label='trace: hedged, no buffer'),
        k + 6: RunSpec(horizon=H, opening=hedged,
                       strategy=StrategySpec('none', (('buffer_use', 'margin'),
                                                      ('buffer_method', 'stress'))),
                       label='trace: hedged, stress buffer reserved for margin'),
        k + 7: RunSpec(horizon=H, opening=hedged, label='trace: hedged, linear gross',
                       strategy=StrategySpec('none', (('buffer_method', 'linear'),
                                                      ('buffer_mode', 'gross')))),
        k + 8: RunSpec(horizon=min(25, T), v0=12, opening=FromRun(0, k, 11),
                       label='trace: forward view (one decision, at 23)'),
        k + 9: RunSpec(horizon=min(13, T), opening=Scaled(), valuation='selective',
                       label='trace: Scaled opening, selective valuation'),
        k + 10: RunSpec(horizon=H, opening=plain, label='trace: LP, monthly reinvestment',
                        strategy=StrategySpec('mandate', (('between', 'reinvest'),))),
        k + 11: RunSpec(horizon=H, opening=plain, merge=MergePolicy(threshold=2),
                        label='trace: rule, reinvestment over 2 issuers, merged',
                        strategy=StrategySpec('rule', (('between', 'reinvest'),
                                                       ('reinvest_issuers', 2)))),
        k + 12: RunSpec(horizon=min(2, T), opening=Scaled(), label='trace: aggregation (collect)'),
        # supplied rows bought at a decision (ABS-3: no trace run bought one, so the compiled
        # Decision.new_flow_cohort was typed from its int 0 and raised when a decision bought a
        # row): cash to invest, only the supplier's rows eligible; the sample evaluates them
        # with Universe.flow_candidates on
        k + 13: RunSpec(horizon=H, opening=rich, strategy=StrategySpec('mandate', spv),
                        label='trace: LP buys supplied rows'),
        k + 14: RunSpec(horizon=H, opening=rich, strategy=StrategySpec('rule', spv),
                        label='trace: rule buys supplied rows'),
    }


CORE_SPACES = ('Scenarios', 'Universe', 'Strategy', 'Runs', 'Compression', 'Path', 'Run',
               'Decision', 'Market', 'Liabilities', 'Supplier')


CALIB_ONLY = ('Compression.calib_flows', 'Compression.weights')   # unreachable without compression


def check_coverage(model, calibrate=True):
    """Cells visited by the sample, by Space class: every Cell of a core Space must have a
    value in some item (scalar flag or a non-empty cache); the product model's unvisited Cells
    are listed.  Returns {'core_unvisited': [...], 'product_unvisited': {...}, 'spaces': n}."""
    seen, cells, classes = {}, {}, set()

    def walk(sp):
        cls = type(sp).__name__[3:] if type(sp).__name__.startswith('_c_') else type(sp).__name__
        classes.add(cls)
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
    core, prod = [], {}
    for cls, names in sorted(cells.items()):
        un = sorted(names - seen.get(cls, set()))
        if cls in CORE_SPACES:
            core += [f'{cls}.{n}' for n in un]
        elif un:
            prod[cls] = un
    if not calibrate:            # by design: the compression branch needs the calibration pair
        core = [c for c in core if c not in CALIB_ONLY]
    return {'core_unvisited': core, 'product_unvisited': prod, 'spaces': sorted(classes)}


def check_declared(pkg_dir):
    """Every numeric argument of a cached Cell has its range declared in the spec (never
    inferred from the trace).  Returns the offending (Cell, argument) pairs."""
    import json
    d = json.loads((Path(pkg_dir) / '_mx_admission.json').read_text())
    bad = []
    for k, v in d.items():
        if v['cache'] == 'scalar':
            continue
        for a, ty in v['arguments'].items():
            if ty in ('long long', 'long', 'int', 'double') and a not in v['declared_sizes']:
                bad.append((k.split('._mx_classes.')[-1], a))
    return bad


def spec(T, n_shocks, calibrate=False):
    sec = ast.literal_eval((build.PRODUCT / 'spec_sec.py').read_text())
    sizes = sec['spaces']['Projection']['cells_param_size']
    big = 2147483647
    prod_a = {'cells_param_size': dict(sizes)}
    prod_v = {'cells_param_size': {**sizes, 'k': (-1, sizes['t']), 'month': (-1, 601)}}
    market = {'cells_param_size': {'v': (0, T + 2), 'shock': (-1, n_shocks), 'maturity_month': 1801,
                                   'tenor_month': 1801, 'forward_month': 1801},
              'cells': {'rate': {'max_dense_entries': 1}}}
    return {'spaces': {
        'ESG': {'cells_param_size': {**dict.fromkeys(('i', 'j', 'm', 'k'), 1801)}},
        # (the calibration pair is declared only when it is built: a spec entry for a Space
        # that does not exist is ignored silently by the compiler, see repro/)
        **({'CalibMarket': market, 'CalibActual': prod_a, 'CalibValuation': prod_v}
           if calibrate else {}),
        'Scenarios': {'cells_param_size': {'s': big, 'shock': (-1, n_shocks), 'v': (0, T + 2),
                                           'm': (0, T + 2)}},
        # nested Spaces are declared inside their parent's 'spaces': everything per path is
        # a child of Path (released with the path item)
        'Path': {'cells_param_size': {'t': (-1, T + 1), 'j': (-1, n_shocks), 'v': (-1, T + 1),
                                      'c': (-1, T + 1), 'dm': (-1, T + 1),
                                      'key': (0, 4096)},    # mh.pool_key: strike-cost sets
                 'spaces': {
                     'Run': {'cells_param_size': {'t': (-1, T + 1), 'd': big, 'sign': (-1, 2),
                                                  'dm': (-1, T + 1), 'j': (-1, n_shocks),
                                                  'n': (0, 241)},
                             # per-unit stress columns by cohort id (10**9: the pool)
                             'spaces': {'Decision': {'cells_param_size': {'d': big}}}},
                     'Market': market,
                     'Liabilities': {'cells_param_size': {'t': (-1, T + 1), 'c': (-1, T + 1),
                                                          'shock': (-1, n_shocks),
                                                          'j': (0, n_shocks)},
                                     'spaces': {'Actual': prod_a, 'Valuation': prod_v}},
                     'Supplier': {'cells_param_size': {'i': (-1, T + 1), 'm': (-1, T + 2),
                                                       'j': (0, 2), 'node': (0, T + 2),
                                                       'n': (0, T + 3),     # as-of node; REAL
                                                       'shock': (-1, n_shocks), 'dm': (0, T + 1)}}}},
        'Universe': {'cells_param_size': {'t': (-1, T + 1)}},
        'Runs': {'cells_param_size': {'s': big, 'r': big, 't': (-1, T + 1)}},
        'Compression': {'cells_param_size': {'idx': 100001}},     # policies: any book size
    }}


def _import_root(cls):
    """The directory from which ``cls``'s module imports by its dotted name (ninth check m4: a
    strategy in a package, ``mypkg.strat``, needs the directory above ``mypkg``)."""
    check_importable({getattr(cls, 'kind', cls.__name__): cls})
    mod = sys.modules[cls.__module__]
    f = Path(mod.__file__).resolve()
    depth = cls.__module__.count('.') + (1 if f.name == '__init__.py' else 0)
    return str(f.parents[depth])


def check_importable(strategies):
    """A registered strategy class is pickled by reference into the exported package: one
    defined in ``__main__`` (a script) cannot be imported where the model is loaded or
    compiled (tenth check: it failed late, in the compiler's subprocess)."""
    for kind, cls in (strategies or {}).items():
        if getattr(cls, '__module__', None) == '__main__':
            raise ValueError(f'strategy {kind!r} ({cls.__name__}) is defined in __main__: a '
                             'registered strategy must be importable by its module name -- '
                             'move it to a module')


def strategy_env(strategies):
    """The environment of the trace / compile subprocess: the directories of the modules that
    define the registered strategies (``build_model(strategies=)``) on its path -- a strategy
    written outside the core tree is pickled by reference into the exported model (eighth
    check: the example strategy under tests/ could not be imported by the compiler)."""
    import os
    env = dict(os.environ)
    extra = sorted({_import_root(c) for c in (strategies or {}).values()})
    if extra:
        env['PYTHONPATH'] = os.pathsep.join(extra + [p for p in env.get('PYTHONPATH', '').split(
            os.pathsep) if p])
    return env


def compile_model(folder, T, python=None, ranges_T=None, **kw):
    """Export the model with the trace runs registered (``trace_specs``), trace it on the
    designed sample (SAMPLE), compile with the declared ranges (``spec``) and check that no
    numeric range was inferred from the trace (``check_declared``).  Prints and returns the
    timings and the peak memory of the trace + compile process.

    ``ranges_T``: the largest horizon the ranges are declared for (default ``T``).  A small
    model (the parity model: T = 36, a toy book) compiled with ``ranges_T=600`` runs any model
    of the same structure up to 600 months once that model's inputs are bound to it
    (``bind`` / ``load_bound``): one compiled package per model structure (owner, 2026-12-03;
    after ABS-3's ``absmodel/compile.py``)."""
    import resource
    folder = Path(folder).resolve()
    t0 = time.perf_counter()
    from . import universe as U
    ob = kw.get('opening_book') or U.opening_book()
    ow = kw.get('opening_weights')
    ow = U.opening_weights() if ow is None else ow
    specs = dict(kw.pop('specs', None) or build.default_specs(T))
    specs.update(trace_specs(T, ob, ow))
    ex = export.export(folder, T, specs=specs, **kw)
    root = str(HERE.parent)
    n_shocks = build.N_RISK + 2
    RT = int(ranges_T or T)
    (folder / 'spec.py').write_text(repr(spec(RT, n_shocks, float(kw.get('compression', 0)) > 1))
                                    + '\n')
    (folder / 'sample.py').write_text(SAMPLE.format(root=root, stress_id=build.STRESS_ID))
    t1 = time.perf_counter()
    start = time.time()
    (folder / 'trace_done.txt').unlink(missing_ok=True)
    with open(folder / 'compile.log', 'w') as stream:
        done = subprocess.run([python or sys.executable, '-c', _ENTRY.format(root=root), export.PKG,
                               '--sample', 'sample.py', '--spec', 'spec.py',
                               '--log-level', 'INFO'],
                              cwd=folder, stdout=stream, stderr=subprocess.STDOUT,
                              env=strategy_env(kw.get('strategies')))
    t2 = time.perf_counter()
    rss = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss / 1024.0
    trace_s = _trace_seconds(folder, start)
    bad = check_declared(folder / (export.PKG + '_cy')) if done.returncode == 0 else None
    out = dict(export_s=ex, trace_compile_s=t2 - t1, trace_s=trace_s, total_s=t2 - t0,
               peak_rss_mb=rss, exit=done.returncode, undeclared=bad, T=T, ranges_T=RT,
               # the modules of the registered strategies are pickled by reference into the
               # package: a process loading it imports them from these directories
               strategy_paths=sorted({_import_root(c) for c in (kw.get('strategies') or {}).values()}),
               generated_lines=_generated_lines(folder / (export.PKG + '_cy')))
    (folder / 'compile_stats.json').write_text(__import__('json').dumps(out, indent=1))
    print(f'export {ex:.0f} s, trace+compile {t2 - t1:.0f} s (trace {trace_s}), peak RSS '
          f'{rss:.0f} MB, exit {done.returncode}, undeclared ranges {bad}')
    return done.returncode if not bad else 3


def _generated_lines(pkg_dir):
    """Lines of the generated sources (``.pyx`` / ``.py`` the compiler wrote, and the C files
    Cython generated from them)."""
    pkg_dir = Path(pkg_dir)
    if not pkg_dir.is_dir():
        return None
    out = {}
    for ext in ('pyx', 'py', 'c'):
        n = 0
        for f in pkg_dir.rglob(f'*.{ext}'):
            with open(f, 'rb') as fh:
                n += sum(1 for _ in fh)
        out[ext] = n
    return out


def _is_data(v):
    """A Reference value that is input data (not a modelx Space, a module or a class)."""
    import types
    if isinstance(v, (types.ModuleType, type)):
        return False
    return not hasattr(v, '_space') and not hasattr(v, '_mx_spaces')


def bind(target, source):
    """Give the compiled model ``target`` the inputs of ``source``, an exported model of the
    same structure (``build.build_model``, e.g. W1): every Reference holding data -- horizon,
    books, templates, run specs, closes, strategies, settings -- is set on each static Space of
    ``target`` from the same Space of ``source``, before anything is calculated (items copy
    their References from these Spaces when they are created).  References to Spaces, modules
    and classes are left as they are.  Returns the number of References set.  (ABS-3's
    ``absmodel.compile.bind``, made the core's.)"""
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


def load_bound(compiled_folder, source_folder, compiled_package=None, source_package=None):
    """The compiled model of ``compiled_folder`` (compiled from a small model with ranges to
    the largest horizon) with the inputs of the exported model in ``source_folder`` bound to
    it.  The two packages must have different names (both are imported):
    by default the compiled ``core_model_cy`` and the exported ``core_model``."""
    cpkg = compiled_package or export.PKG + '_cy'
    if not (Path(compiled_folder) / cpkg).is_dir():
        raise FileNotFoundError(f'no compiled model {cpkg} in {compiled_folder}: build it with '
                                f'python bench/parity.py build {compiled_folder}')
    stats = _stats(compiled_folder)
    for p in stats.get('strategy_paths', ()):
        if p not in sys.path:
            sys.path.append(p)
    src = export.load(source_folder, source_package or export.PKG)
    tgt = export.load(compiled_folder, cpkg)
    T = int(src.Path.horizon)
    declared = _declared_T(compiled_folder)
    if declared is not None and T > declared:
        raise ValueError(f'{source_folder}: horizon {T} > the {declared} months the compiled '
                         f'model in {compiled_folder} declares its ranges for')
    bind(tgt, src)
    return tgt


def _stats(folder):
    import json
    f = Path(folder) / 'compile_stats.json'
    return json.loads(f.read_text()) if f.exists() else {}


def _declared_T(folder):
    """The horizon a compiled folder's ranges are declared for (``compile_stats.json``)."""
    d = _stats(folder)
    return d.get('ranges_T', d.get('T'))


def _trace_seconds(folder, start):
    """Seconds of the traced sample: from the start of the compile process to the sample's
    own end stamp (``trace_done.txt``)."""
    f = Path(folder) / 'trace_done.txt'
    return round(float(f.read_text()) - start, 1) if f.exists() else None


def dry_run(folder, T, **kw):
    """Export with the trace runs and run the sample without the tracer (seconds, coverage)."""
    folder = Path(folder).resolve()
    from . import universe as U
    ob = kw.get('opening_book') or U.opening_book()
    ow = kw.get('opening_weights')
    ow = U.opening_weights() if ow is None else ow
    specs = dict(kw.pop('specs', None) or build.default_specs(T))
    specs.update(trace_specs(T, ob, ow))
    export.export(folder, T, specs=specs, **kw)
    (folder / 'sample.py').write_text(SAMPLE.format(root=str(HERE.parent), stress_id=build.STRESS_ID))
    t = time.perf_counter()
    done = subprocess.run([sys.executable, 'sample.py'], cwd=folder,
                          env=strategy_env(kw.get('strategies')))
    return done.returncode, time.perf_counter() - t


if __name__ == '__main__':
    sys.exit(compile_model(sys.argv[1], int(sys.argv[2])))
