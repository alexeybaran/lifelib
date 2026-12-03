"""W1 with 10 % of the assets in ABS: the core's large benchmark (T = 600, the 5,000-unit book,
~1,000 candidates per annual decision, two currencies) with loan-level ABS deals held at the
opening and offered as candidates at the decisions.

usage:
  python bench/w1abs.py opening CORE_W1_DIR        the opening value from the core's W1 export
                                                   (1.05 x the liability value at node 0, the
                                                   core's Scaled default) -> results/w1abs_opening.json
  python bench/w1abs.py build DIR [compile]        export (and compile) W1-ABS
  python bench/w1abs.py run DIR PACKAGE RUN [--bind W1DIR]   one run, phased, one JSON line
                                                   (--bind: the compiled small model given W1's inputs)
  python bench/w1abs.py small-build DIR [compile [--jobs N]]  the small model W1 is compiled from (T = 48,
                                                   ranges declared for T <= 600)
  python bench/w1abs.py rows DIR PACKAGE RUN N [--bind W1DIR]   month rows (bit-equality checks)
  python bench/w1abs.py abs-only DIR PACKAGE on|off the ABS phase alone, risk at decision nodes or not
  python bench/w1abs.py par-build DIR              W1-ABS with annuity liabilities (workers)
  python bench/w1abs.py par-run DIR PACKAGE WORKERS N_PATHS

Book: the core's W1 book (units scaled to 90 % of the opening value, as Scaled scales it) and
``N_DEALS`` opening deals of ``N_LOANS`` loans each (10 % of the opening value, 1.25 % per deal:
under W1's 2 % issuer limit), cut-off at node 0; a new deal of ``N_NEW`` loans offered at
every decision of every ``OFFER_EVERY`` years.  Strategies: W1's rule (run 0) and LP (run 2).
"""
import json
import os
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
import abs3_path as AP_  # noqa: E402
sys.path.insert(0, str(AP_.CORE / 'bench'))
os.environ.setdefault('ALM_BUILD', str(AP_.BUILD / 'core_w1'))   # the core's book pickles

import numpy as np  # noqa: E402

from almcore.portfoliolib import RunSpec, StrategySpec, MergePolicy, Position  # noqa: E402
from model import prepare_books as pb, universe as U  # noqa: E402
from absmodel import build as B, compile as cmp  # noqa: E402
from abslib import params as AP  # noqa: E402

T = 600
N_DEALS, N_LOANS = 8, 1000
N_NEW, OFFER_EVERY = 500, 2
PRICES = (1.0, 1.0, 0.99, 0.97)
ABS_SHARE = 0.10
OPENING_JSON = ROOT / 'results' / 'w1abs_opening.json'


def w1():
    import w1_build
    return w1_build


def deals():
    opening = tuple((-(k + 1), N_LOANS, 101 + k, PRICES) for k in range(N_DEALS))
    offers = tuple(t for t in U.decision_months(T) if (t + 1) % (12 * OFFER_EVERY) == 0)
    return B.make_deals(T, opening=opening, offers=offers, n_new=N_NEW)


def position(V0=None):
    o = json.loads(OPENING_JSON.read_text())
    book = pb.get_book(w1().N_OPEN)
    V0 = o['opening_value'] if V0 is None else V0
    k = (1.0 - ABS_SHARE) * V0 / o['book_value_ones']
    share = np.array(AP.DEAL['tr_share'])
    per_face = float(share @ np.array(PRICES))           # value of 1 of deal face at node 0
    F = ABS_SHARE * V0 / N_DEALS / per_face
    units = np.tile(F * share, N_DEALS)
    return Position(books=((0, book), (-1, 'supplier')), units=(np.full(book.npkg, k), units)), book


def specs(V0=None):
    pos, _ = position(V0)
    off = MergePolicy()
    W1 = w1().W1
    return {0: RunSpec(horizon=T, opening=pos, strategy=StrategySpec('rule', W1), merge=off,
                       label='W1-ABS rule, all'),
            2: RunSpec(horizon=T, opening=pos, strategy=StrategySpec('mandate', W1), merge=off,
                       label='W1-ABS mandate')}


def kw(liabilities='product', V0=None):
    pos, book = position(V0)
    return dict(opening_book=book, opening_weights=np.ones(book.npkg),
                templates=pb.get_templates(T, w1().N_ISSUERS), specs=specs(V0),
                flow_candidates=True, deals=deals(), liabilities=liabilities)


def opening(core_dir):
    from model import export
    m = export.load(core_dir, 'core_model')
    P = m.Path[0]
    L = float(P.liab_value(-1))
    bv = float(np.ones(P.opening_book().npkg) @ P.opening_val(-1).pv)
    out = dict(liability_value=L, opening_value=1.05 * L, book_value_ones=bv,
               source=str(core_dir))
    OPENING_JSON.write_text(json.dumps(out, indent=1))
    print(json.dumps(out))


def instrument():
    """Time the ABS's kernels as the core's runlib times its packages."""
    import runlib as RL
    from loanlib import api
    from abslib import tranches as atr
    RL.instrument()
    RL._wrap(api, 'project_fused', 'abs.loans')
    for n in ('value', 'calibrate'):
        RL._wrap(atr, n, 'abs.legkernel.' + n)
    RL._wrap(atr, 'book', 'abs.legbook')
    return RL


T_SMALL = 48


def small_kw():
    """The model compiled for W1: the same build (product liabilities, the ABS supplier, flow
    candidates, W1's strategy parameters) at T = 48 with the core's 18-unit opening book, the
    candidate templates of 48 months (3 issuers per rating) and two 12-loan opening deals --
    ranges declared for T <= 600 (``compile_model(ranges_T=600)``); W1's inputs are bound to it
    at load (``absmodel.compile.bind``)."""
    ob = U.opening_book()
    p = (1.0, 1.0, 0.99, 0.97)
    pos = Position(books=((0, ob), (-1, 'supplier')),
                   units=(U.opening_weights() * 25e3, np.full(8, 2.0e3)))
    W1 = w1().W1
    sp = {0: RunSpec(horizon=T_SMALL, opening=pos, strategy=StrategySpec('rule', W1),
                     merge=MergePolicy(), label='small: rule'),
          2: RunSpec(horizon=T_SMALL, opening=pos, strategy=StrategySpec('mandate', W1),
                     merge=MergePolicy(), label='small: LP')}
    return dict(opening_book=ob, opening_weights=U.opening_weights(),
                templates=U.template_books(T_SMALL, n_issuers=3), specs=sp,
                flow_candidates=True, liabilities='product',
                deals=B.make_deals(T_SMALL, opening=((-1, 12, 11, p), (-2, 12, 12, p)),
                                   offers=(11, 23, 35), n_new=12))


def load_model(folder, pkg, bind_from=None):
    """The model to run: ``pkg`` of ``folder``; with ``bind_from`` (a W1 export directory) the
    compiled small model given W1's inputs."""
    if bind_from is None:
        return cmp.load(folder, pkg)
    src = cmp.load(bind_from, 'abs_model')                 # W1's inputs (exported, not run)
    sys.path.insert(0, str(Path(folder).resolve()))
    import importlib
    m = importlib.import_module(pkg).mx_model
    n = cmp.bind(m, src)
    print(json.dumps(dict(bound_references=n)), file=sys.stderr)
    return m


def run(folder, pkg, r, bind_from=None):
    RL = instrument()
    t0 = time.perf_counter()
    m = load_model(folder, pkg, bind_from)
    load_s = time.perf_counter() - t0
    P = m.Path[0]
    ph, mem = {}, {'start': RL.rss_mb()}
    t0 = time.perf_counter()
    P.scen_path(); P.fixings()
    for a in range(T + 1):
        P.Market[a, -1].context()
    ph['market'] = time.perf_counter() - t0
    t0 = time.perf_counter()
    L = P.Liabilities
    if hasattr(L, 'actual_sums'):
        L.actual_sums()
    for v in [t for t in range(-1, T - 1) if (t + 1) % 12 == 0]:
        L.value(v, -1); L.sensitivities(v); L.expected_flows(v)
    ph['liabilities'] = time.perf_counter() - t0
    mem['liabilities'] = RL.rss_mb()
    pk = dict(RL.TIMED)
    t0 = time.perf_counter()
    tabs = P.Supplier.tables()                 # every deal of the path (collect, released)
    ph['abs'] = time.perf_counter() - t0
    ph['abs_kernels'] = {k: RL.TIMED[k] - pk.get(k, 0.0) for k in RL.TIMED
                         if RL.TIMED[k] - pk.get(k, 0.0) > 0}
    ph['abs_calls'] = {k: RL.COUNTS[k] for k in RL.COUNTS if k.startswith('abs.')}
    mem['abs'] = RL.rss_mb()
    pk = dict(RL.TIMED)
    R = P.Run[r]
    t0 = time.perf_counter()
    for t in range(R.v0(), R.last() + 1):
        R.cash(t); R.coll(t)
    ph['run'] = time.perf_counter() - t0
    ph['run_packages'] = {k: RL.TIMED[k] - pk.get(k, 0.0) for k in RL.TIMED
                          if RL.TIMED[k] - pk.get(k, 0.0) > 0}
    mem['run'] = RL.rss_mb()
    t0 = time.perf_counter()
    rows = [R.month_row(t) for t in range(R.v0(), R.last() + 1)]
    ph['report'] = time.perf_counter() - t0
    ph['total'] = sum(v for v in ph.values() if isinstance(v, float))
    dec = [t for t in range(R.v0(), R.last() + 1) if R.is_decision(t)]
    flows_bought = [float(np.sum(R.decision(t)['flow_units'])) for t in dec]
    abs_val = [sum(float(R.qty(t)[c] @ R.val(c, t).pv) for c in R.qty(t)
                   if c < 0 or c >= 500_000) for t in (0, 119, 299)]
    n_loans = sum(d['n'] for d in deals().values())
    res = dict(pkg=pkg, run=r, T=T, load_s=load_s, bound_from=bind_from, phases=ph, mem=mem,
               peak_rss_mb=RL.peak_rss_mb(), summary=RL.summary(rows), decisions=len(dec),
               deals=len(tabs), loans_total=n_loans, opening_loans=N_DEALS * N_LOANS,
               abs_value_share_t0=abs_val[0] / rows[0]['value'] if rows[0]['value'] else None,
               abs_value=abs_val, flow_units_bought=flows_bought, calls=dict(RL.COUNTS))
    print(json.dumps(res, default=float))


def abs_only(folder, pkg, risk, bind_from=None):
    """The ABS phase alone (every deal of path 0), with the risk nodes of the build ('on') or
    risk only at each deal's cut-off ('off': the K of the decision nodes is not computed) --
    the difference is the cost of the prepayment-adjusted risk.  One JSON line."""
    RL = instrument()
    m = load_model(folder, pkg, bind_from)
    P = m.Path[0]
    if risk == 'off':
        absp = m.Path.Supplier.absp
        absp['risk_nodes'] = ()                   # one dict shared by the Supplier's Spaces
        assert m.Path.Supplier.Deal.Node.absp['risk_nodes'] == ()
    for a in range(T + 1):
        P.Market[a, -1].context()
    t0 = time.perf_counter()
    tabs = P.Supplier.tables()
    dt = time.perf_counter() - t0
    nk = sum(int(np.isfinite(tabs[i].K[0, :, 0]).sum()) for i in tabs)
    print(json.dumps(dict(pkg=pkg, risk=risk, abs_s=dt, risk_nodes_valued=nk,
                          kernels={k: v for k, v in RL.TIMED.items() if k.startswith('abs.')},
                          calls={k: v for k, v in RL.COUNTS.items() if k.startswith('abs.')},
                          peak_rss_mb=RL.peak_rss_mb())))


def par_run(folder, pkg, workers, n_paths):
    import runlib as RL
    m = cmp.load(folder, pkg)
    m.Path.path_ids = tuple(range(1, n_paths + 1))
    if workers > 1:
        m._mx_collect_workers = workers
    t0 = time.perf_counter()
    res = m.Path.collect()
    dt = time.perf_counter() - t0
    tot = sum(sum(res.individual[s].runs[0]['cash'].values()) for s in m.Path.path_ids)
    print(json.dumps(dict(pkg=pkg, workers=workers, paths=n_paths, seconds=dt,
                          gil=getattr(sys, '_is_gil_enabled', lambda: True)(),
                          peak_rss_mb=RL.peak_rss_mb(), checksum=tot)))


if __name__ == '__main__':
    sys.setrecursionlimit(100_000)
    a = sys.argv
    if a[1] == 'opening':
        opening(a[2])
    elif a[1] == 'build':
        if len(a) > 3 and a[3] == 'compile':
            sys.exit(cmp.compile_model(a[2], T, **kw()))
        print('export s', cmp.export(a[2], T, **kw()))
    elif a[1] == 'run':
        run(a[2], a[3], int(a[4]), a[a.index('--bind') + 1] if '--bind' in a else None)
    elif a[1] == 'small-build':
        if len(a) > 3 and a[3] == 'compile':
            jobs = int(a[a.index('--jobs') + 1]) if '--jobs' in a else 1
            sys.exit(cmp.compile_model(a[2], T_SMALL, ranges_T=T, jobs=jobs, **small_kw()))
        print('export s', cmp.export(a[2], T_SMALL, **small_kw()))
    elif a[1] == 'rows':                       # month rows of a run, for bit-equality checks
        m = load_model(a[2], a[3], a[a.index('--bind') + 1] if '--bind' in a else None)
        R = m.Path[0].Run[int(a[4])]
        n = int(a[5])
        out = []
        for t in range(n):
            x = R.month_row(t)
            out.append(dict(t=t, cash=[float(c) for c in R.cash(t)], value=float(x['value']),
                            units=float(sum(float(u.sum()) for u in R.qty(t).values()))))
        print(json.dumps(out))
    elif a[1] == 'abs-only':
        abs_only(a[2], a[3], a[4], a[a.index('--bind') + 1] if '--bind' in a else None)
    elif a[1] == 'par-build':
        # the annuity liabilities' value at node 0 (the same on every path): open at 1.05 x it,
        # as the core's parallel benchmark (Scaled) does
        from model import build as core_build
        cm = core_build.build_model(horizon=T, liabilities='annuity', specs={})
        V0 = 1.05 * float(cm.Path[0].liab_value(-1))
        cm.close()
        print('annuity opening value', V0)
        k = kw('annuity', V0)
        k['specs'] = {0: k['specs'][0]}
        print('export s', cmp.export(a[2], T, agg_runs=(0,), agg_months=tuple(range(11, T, 12)), **k))
    elif a[1] == 'par-run':
        par_run(a[2], a[3], int(a[4]), int(a[5]))
