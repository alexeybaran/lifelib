"""Compile the FW-1 framework model with modelx-cython: the core's recipe (``model.compile``:
its trace runs, declared ranges, designed sample, coverage and declared-range checks) plus the
framework's Space and Cells.

* ranges declared for the framework: ``Path.Trial`` as ``Path.Run`` (the same Cells), the Path
  Cells' ``b`` (a real, any value) and ``k`` (the configuration index);
* the trace sample: the core's sample (``model.compile.SAMPLE``: every core Cell on its trace
  runs; ``check_coverage`` fails on a core Cell not visited), then for each inner strategy a
  **trace configuration** (25 months) of the trial on one SBA path -- a feasible trial each,
  an infeasible one that sells the book out (decisions on an empty book), a 3-trial solve
  through ``Path.collect`` (the private item releases its trials) -- and every Cell of
  ``Trial`` the core sample visits on ``Run``.  Trial Cells left unvisited are listed
  (``trial_unvisited``).

usage: python -m frameworks.bermuda.compile DIR  (the W1 framework model; see bench/w1_fw1.py)
"""
from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path

from model import build as core_build, compile as cc, export as core_export

from . import model as FM
from .assumptions import TrialConfig

PKG = core_export.PKG            # the core's sample imports ``core_model``

FW_SAMPLE = """
# ---------------------------------------------------------------- FW-1 framework part
# (types do not depend on the book's size or the number of trials: one SBA path, the trace
# twins of the configurations (25 months: decisions at 11 and 23, cohorts merged above 2), a
# feasible trial each, a trial that sells the book out (decisions on an empty book), the core
# sample's Cell pass on one Trial, and a 3-trial solve through Path.collect (the private item
# releases its trials).  A W1-size trace of more trials held > 11 GB.)
import numpy as np
from frameworks.bermuda.solve import TrialSummary
NK = {n_keys}                      # production configurations 0..NK-1; trace ones after
TK = tuple(range(NK, 2 * NK))
m.Path.sba_solve_opts = (('max_trials', 3),)     # before the item is made (repro/)
P = m.Path[{first}]
P.sba_v0(); L0 = P.sba_b0()
for k in TK:
    P.sba_liab_end(k); P.sba_v0k(k)
    TrialSummary.from_tuple(P.sba_trial(L0 * 1.25, k))        # feasible
TrialSummary.from_tuple(P.sba_trial(L0 * 0.3, TK[0]))         # sells out: empty-book decisions
# the funding twins (opening cash -1.5 b; b = 1.2 x the opening premium, if any): the funding
# rule sells between decisions with assets left
TF = tuple(range(2 * NK, 3 * NK))
prem = -float(np.sum(P.liab_payment(0)))
bf = 1.2 * prem if prem > 0.1 * L0 else 0.5 * L0
for k in TF:
    P.sba_liab_end(k); P.sba_v0k(k)
    sf = TrialSummary.from_tuple(P.sba_trial(bf, k))
    assert sf.sale_months >= 3, ('the funding twin did not sell', k, sf)
RF = P.Trial[bf, TF[0]]            # kept: the coverage check reads the items that remain
for t in range(RF.v0() - 1, RF.last() + 1):
    RF.cash(t)
assert any(len(RF.plan(t).sell_units) for t in range(RF.v0(), RF.last() + 1)
           if not RF.is_decision(t))
R = P.Trial[L0 * 1.1, TK[0]]       # every Cell the core sample visits on Run
for t in range(R.v0() - 1, R.last() + 1):
    R.cash(t); R.coll(t); R.qty(t); R.value(t); R.enc(t)
for t in range(R.v0(), R.last() + 1):
    R.month_row(t); R.call_pre(t)
    if R.is_decision(t):
        R.buffer(t); R.buffer_after(t); R.reinvest_sold(t)
        D = R.Decision[t]
        D.plan(); D.gap_pre(); D.gap_post(); D.n_offered(); D.new_flow_cohort()
        D.new_cohort(); D.new_units(); D.new_flow_units(); D.pool_values()
R.position(R.last()); R.id_opening(); R.live_flows(R.last()); R.saa_drift(R.last())
for k in TK[1:]:                   # every strategy's twin kept (merging differs by strategy)
    Rk = P.Trial[L0 * 1.1, k]
    for t in range(Rk.v0() - 1, Rk.last() + 1):
        Rk.cash(t)
assert P.sba_solve(TK[0])['trials'] == 3          # direct (the coverage check sees it)
m.Path.path_ids = ({first},)
m.Path.sba_keys = (TK[0],)
res = m.Path.collect()                             # in a private item (released)
assert res.individual[{first}].sba[TK[0]]['trials'] == 3, res.individual[{first}].sba
m.Path.sba_solve_opts = ()
cov2 = cmp.check_coverage(m, calibrate=CAL)
json.dump({{'trial_unvisited': cov2['product_unvisited'].get('Trial', []),
           'trial_decision_unvisited': cov2['product_unvisited'].get('Decision', [])}},
          open('fw_trace_coverage.json', 'w'), indent=1)
"""


TRACE_H = 25         # the trace twins' horizon (decisions at 11 and 23)


def small_position(opening_book, opening_weights, n_rows=3):
    """The trace twins' book: ``n_rows`` packages of each family of the opening book (the
    core's ``trace_specs`` does the same): the trace records every value, and the W1 book
    (5,000 units) traced over ~10 trials held > 12 GB (killed for memory twice)."""
    import numpy as np
    from almcore import assetlib
    fam = {}
    for p, f in enumerate(opening_book.pk_family):
        fam.setdefault(f, []).append(p)
    rows = np.array(sorted(p for ps in fam.values() for p in ps[:n_rows]))
    return assetlib.take(opening_book, rows), np.asarray(opening_weights, float)[rows]


FUND_CASH = (('USD', -1.5),)     # the funding twins' opening cash, multiples of b


def trace_configs(configs, H=TRACE_H, position=None):
    """The trace twin of each configuration: the same over ``H`` months, cohorts merged above
    2 (production runs merge above 12 over 600 months; the trace must reach ``merged``), on a
    small explicit book (``position``; the Scaled branch of the opening is traced by the
    core's run 909); then each configuration's *funding twin*: the same book opening with
    cash -1.5 b, so that the funding rule sells between decisions in months 0-10 with assets
    left (``Trial.books``, ``vals``, ``sale_haircuts`` and the funding branch of ``plan``
    typed: the trace trials of a small book never sold between decisions -- orchestrator,
    2026-12-03)."""
    kw = dict(control='position', position=position) if position is not None else {}
    twins = tuple(c.with_(name=c.name + '/trace', horizon=H, merge_threshold=2, **kw)
                  for c in configs)
    if position is None:
        return twins
    fund = tuple(c.with_(name=c.name + '/trace-fund', horizon=H, merge_threshold=2,
                         control='position', position=tuple(position[:2]) + (FUND_CASH,))
                 for c in configs)
    return twins + fund


def spec(T, n_shocks, n_configs, calibrate=False):
    s = cc.spec(T, n_shocks, calibrate)
    path = s['spaces']['Path']
    run = path['spaces']['Run']
    path['spaces']['Trial'] = {'cells_param_size': dict(run['cells_param_size']),
                               'spaces': {'Decision': dict(run['spaces']['Decision'])}}
    path['cells_param_size'].update({'b': 2147483647, 'k': (0, 3 * n_configs)})
    return s


def sample(n_keys, first=FM.FIRST_ID):
    core = cc.SAMPLE.format(root=str(Path(cc.__file__).resolve().parents[1]),
                            stress_id=core_build.STRESS_ID)
    head, tail = core.split('cov = cmp.check_coverage(m, calibrate=CAL)')
    # the core's collect runs our outputs: no solve on its path (0)
    # the core's collect (and its direct Path[0].collect_outputs()) runs our outputs: no
    # solve on its path 0 -- assigned before any Path item is made, because an exported
    # model's existing item does not see a Reference reassigned later (repro/
    # repro_export_stale_reference.py: Path[0] ran six W1 solves, 346 s, and the traced
    # compile was killed for memory)
    anchor = 'from core_model import mx_model as m\n'
    assert anchor in head, 'the core sample changed: update FW_SAMPLE'
    head = head.replace(anchor, anchor + 'm.Path.sba_keys = ()\n')
    return head + FW_SAMPLE.format(n_keys=n_keys, first=first) + \
        'cov = cmp.check_coverage(m, calibrate=CAL)' + tail


def _real_dict(pkg_dir, cell, arg):
    """A ``double`` argument of a Cell with a dictionary cache: there is no range to declare
    (and none is inferred from the trace -- the hazard ``check_declared`` guards against)."""
    d = json.loads((Path(pkg_dir) / '_mx_admission.json').read_text())
    for k, v in d.items():
        if k.split('._mx_classes.')[-1] == cell:
            return v['arguments'].get(arg) == 'double' and v['cache'] == 'dictionary'
    return False


def compile_model(folder, T, python=None, ranges_T=None, **kw):
    """Export (with the core's trace runs and the trace configurations), trace, compile,
    check declared ranges.  ``kw``: ``frameworks.bermuda.model.build_model`` inputs.
    ``ranges_T``: the largest horizon the ranges are declared for (default T): a small model
    (owner, 2026-12-03: "compile on a much smaller model ... declared ranges") compiled with
    ``ranges_T=600`` runs W1 once W1's inputs are bound to it (``bind``)."""
    import resource
    folder = Path(folder).resolve()
    t0 = time.perf_counter()
    from model import universe as U
    ob = kw.get('opening_book') or U.opening_book()
    ow = kw.get('opening_weights')
    ow = U.opening_weights() if ow is None else ow
    specs = dict(kw.pop('specs', None) or {0: core_build.default_specs(T)[0]})
    specs.update(cc.trace_specs(T, ob, ow))
    configs = tuple(kw.pop('configs'))
    for c in configs:
        if not isinstance(c, TrialConfig):
            raise TypeError('configs are TrialConfig')
    cl = set(kw.pop('closes', None) or {12 * d - 1 for d in range(0, (T - 1) // 12 + 1)})
    cl |= {min(TRACE_H, T) - 1}
    ex = FM.export(folder, T, package=PKG, specs=specs,
                   configs=configs + trace_configs(configs, min(TRACE_H, T), small_position(ob, ow)),
                   closes=tuple(sorted(cl)), **kw)
    n_shocks = core_build.N_RISK + 2
    (folder / 'spec.py').write_text(repr(spec(ranges_T or T, n_shocks, len(configs),
                                              float(kw.get('compression', 0)) > 1)) + '\n')
    (folder / 'sample.py').write_text(sample(len(configs)))
    root = str(Path(cc.__file__).resolve().parents[1])
    t1 = time.perf_counter()
    start = time.time()
    (folder / 'trace_done.txt').unlink(missing_ok=True)
    with open(folder / 'compile.log', 'w') as stream:
        done = subprocess.run([python or sys.executable, '-c', cc._ENTRY.format(root=root), PKG,
                               '--sample', 'sample.py', '--spec', 'spec.py',
                               '--log-level', 'INFO'],
                              cwd=folder, stdout=stream, stderr=subprocess.STDOUT)
    t2 = time.perf_counter()
    rss = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss / 1024.0
    trace_s = cc._trace_seconds(folder, start)
    bad = cc.check_declared(folder / (PKG + '_cy')) if done.returncode == 0 else None
    if bad:      # a real-valued argument (sba_trial's b) has a dictionary cache: no range
        bad = [x for x in bad if not _real_dict(folder / (PKG + '_cy'), *x)] or None
    cov = folder / 'fw_trace_coverage.json'
    out = dict(export_s=ex, trace_compile_s=t2 - t1, trace_s=trace_s, total_s=t2 - t0,
               peak_rss_mb=rss, exit=done.returncode, undeclared=bad, T=T, ranges_T=ranges_T or T,
               fw_coverage=json.loads(cov.read_text()) if cov.exists() else None)
    (folder / 'compile_stats.json').write_text(json.dumps(out, indent=1))
    print(json.dumps(out))
    return done.returncode if not bad else 3


def dry_run(folder, T, **kw):
    """Export as ``compile_model`` does and run the sample without the tracer."""
    folder = Path(folder).resolve()
    from model import universe as U
    ob = kw.get('opening_book') or U.opening_book()
    ow = kw.get('opening_weights')
    ow = U.opening_weights() if ow is None else ow
    specs = dict(kw.pop('specs', None) or {0: core_build.default_specs(T)[0]})
    specs.update(cc.trace_specs(T, ob, ow))
    configs = tuple(kw.pop('configs'))
    cl = set(kw.pop('closes', None) or {12 * d - 1 for d in range(0, (T - 1) // 12 + 1)})
    cl |= {min(TRACE_H, T) - 1}
    FM.export(folder, T, package=PKG, specs=specs,
              configs=configs + trace_configs(configs, min(TRACE_H, T), small_position(ob, ow)),
              closes=tuple(sorted(cl)), **kw)
    (folder / 'sample.py').write_text(sample(len(configs)))
    t = time.perf_counter()
    done = subprocess.run([sys.executable, 'sample.py'], cwd=folder)
    return done.returncode, time.perf_counter() - t


# ------------------------------------------------------------------ binding a large case
# ABS-3's approach (origin/claude/alm-abs3-s3l80l, absmodel/compile.py), used here until the
# generic part lands in the core's model/compile.py (asked of the CORE-1 session).

def bind(target, source):
    """Give the compiled model ``target`` (compiled from a small build) the inputs of
    ``source`` (an exported model of the large build, e.g. W1): every Reference holding data
    -- horizon, books, templates, run specs, trial configurations, closes, path ids -- is set on
    each static Space of ``target`` from the same Space of ``source``, before any item is
    made (items copy their References when created; an existing item would not see the new
    value: repro/repro_export_stale_reference.py).  References to Spaces, modules and
    functions are left as they are.  Returns the number of References set."""
    import types
    n = 0

    def data(v):
        if isinstance(v, (types.ModuleType, type, types.FunctionType, types.BuiltinFunctionType,
                          types.MethodType)):
            return False
        return not hasattr(v, '_space') and not hasattr(v, '_mx_spaces')

    def walk(t, s):
        nonlocal n
        names = [k for k in getattr(type(s), '__slots__', ()) if not k.startswith('_')]
        kids = set(getattr(s, '_mx_spaces', {}) or {})
        for k in names:
            if k in kids or not hasattr(s, k):
                continue
            v = getattr(s, k)
            if data(v) and hasattr(t, k):
                setattr(t, k, v)
                n += 1
        for k in kids:
            walk(getattr(t, k), getattr(s, k))

    for k in source._mx_spaces:
        walk(getattr(target, k), getattr(source, k))
    return n


def load_bound(cfolder, cpackage, sfolder, spackage):
    """The compiled package of ``cfolder`` with the inputs of the exported ``sfolder``."""
    from model import export
    target = export.load(cfolder, cpackage)
    source = export.load(sfolder, spackage)
    n = bind(target, source)
    return target, n
