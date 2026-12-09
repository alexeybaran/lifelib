"""Task E reference: EBS BEL with portfolio interaction, plain Python, no modelx.

Reads only the stored model folder (MYGA_US_SEC: Projection and Data formulas as text, the CSVs beside
it) and ebs-inputs/ (formulas/*.py, opening_portfolio.csv, zero_curves.csv, params.json). Every Cell is
exec'd from its source text and memoised per item (mxlite.py), so this evaluates exactly the formulas
the platforms receive:
- the stored Projection Cells, with credit_rate and scenario_rate replaced by formulas/Projection_changed.py;
- formulas/Scenario.py (one item per scenario) and formulas/Portfolio.py (one item per trial), with
  formulas/portfolio_kernels.py as the per-bond direct code.

Reference-only shortcut (NOT allowed to platforms): the book of book_size policies repeats the 14 shipped
points (policy n = point n mod 14), so the reference projects 14 Projection items per trial and weights
them by their counts. Only the three Portfolio Cells that sum over policies (liab_cf, total_av,
total_pols) are replaced, by REF_SUMS below; every other Cell is the published source.

Usage:
  python ebs_reference.py run [--workers N]   solve all scenarios, write ebs-inputs/expected_* and ref_out/
  python ebs_reference.py nofeedback          check: original credit_rate, base scenario = task M totals
  python ebs_reference.py fullbook            check: published Cells over book_size separate items = weighted reference
  python ebs_reference.py trial SCEN A        one coupled trial, print terminal value
"""
import csv
import json
import os
import sys
import time
import types

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
EIN = os.path.join(HERE, "ebs-inputs")
FORM = os.path.join(EIN, "formulas")
sys.path.insert(0, HERE)
sys.path.insert(0, FORM)
import mxlite                       # noqa: E402
import portfolio_kernels as kn      # noqa: E402

MODEL = os.environ.get("EBS_MODEL", "/home/user/modelx-benchmark-toolkit/pilot-package/models/"
                       "fixed_deferred_annuity/MYGA_US_SEC")
sys.setrecursionlimit(200000)

PARAMS = json.load(open(os.path.join(EIN, "params.json")))
T = PARAMS["T"]
NB = PARAMS["book_size"]
NPT = PARAMS["n_points"]
SCEN = PARAMS["scenarios"]
WEIGHT = [sum(1 for n in range(NB) if n % NPT == p) for p in range(NPT)]
SERIES = ["liab_cf", "mv", "cash", "earned_rate", "renewal_rate", "total_av", "total_pols"]
DEBUG = SERIES + ["receipts", "cash_pre", "mv_pre", "sell_frac", "reinvest", "value"]
TAIL_FRACTION = 1e-4      # base months at the BEL with |value(t)| below this x BEL: rates not checked (EBS-TASK-NOTES.md)

# ---------------------------------------------------------------- the stored model and the new formulas
D_CELLS, D_REFS, _ = mxlite.read_space(os.path.join(MODEL, "Data", "__init__.py"))
P_CELLS, P_REFS, _ = mxlite.read_space(os.path.join(MODEL, "Projection", "__init__.py"))
CH_CELLS, CH_REFS, _ = mxlite.read_space(os.path.join(FORM, "Projection_changed.py"))
S_CELLS, S_REFS, _ = mxlite.read_space(os.path.join(FORM, "Scenario.py"))
PF_CELLS, PF_REFS, _ = mxlite.read_space(os.path.join(FORM, "Portfolio.py"))
assert set(CH_CELLS) == {"credit_rate", "scenario_rate"} and set(CH_CELLS) <= set(P_CELLS)
DATA = mxlite.Space(D_CELLS, D_REFS, {"_model": types.SimpleNamespace(path=__import__("pathlib").Path(MODEL))})

PROJ_FEEDBACK = dict(P_CELLS); PROJ_FEEDBACK.update(CH_CELLS)
PROJ_NOFEEDBACK = dict(PROJ_FEEDBACK); PROJ_NOFEEDBACK["credit_rate"] = P_CELLS["credit_rate"]

REF_SUMS = {   # the reference's replacements of the three Portfolio Cells that sum over the book
    "liab_cf": '''def liab_cf(t):
    total = 0.0
    for p in range(n_points):
        if t < liab[p].proj_len():
            total += weight[p] * liab[p].net_cf(t)
    return total
''',
    "total_av": '''def total_av(t):
    total = 0.0
    for p in range(n_points):
        if t < liab[p].proj_len():
            total += weight[p] * liab[p].av_at(t, EOM)
    return total
''',
    "total_pols": '''def total_pols(t):
    total = 0.0
    for p in range(n_points):
        if t < liab[p].proj_len():
            total += weight[p] * liab[p].pols_if(t)
    return total
'''}
PF_REF_CELLS = dict(PF_CELLS); PF_REF_CELLS.update(REF_SUMS)


def read_inputs():
    rows = list(csv.DictReader(open(os.path.join(EIN, "opening_portfolio.csv"))))
    bonds = dict(open_coupon=[float(r["coupon_rate"]) for r in rows],
                 open_maturity=[int(r["maturity_month"]) for r in rows],
                 open_face_weight=[float(r["face_weight"]) for r in rows], n_open=len(rows))
    zc = np.zeros((len(SCEN), T + 1, 30)); sh = np.zeros((len(SCEN), T + 1))
    for r in csv.DictReader(open(os.path.join(EIN, "zero_curves.csv"))):
        s, tau = SCEN.index(r["scenario"]), int(r["tau"])
        sh[s, tau] = float(r["liab_rate_shift"])
        zc[s, tau] = [float(r[f"z{y}"]) for y in range(1, 31)]
    return bonds, zc, sh


BONDS, ZC, SH = read_inputs()
PORT_REFS = dict(PF_REFS)
PORT_REFS.update(BONDS, book_size=NB, T=T, buffer_ratio=PARAMS["portfolio"]["buffer_ratio"],
                 crediting_spread=PARAMS["liability"]["crediting_spread"],
                 reinv_term_years=tuple(PARAMS["portfolio"]["reinv_term_years"]),
                 reinv_weight=tuple(PARAMS["portfolio"]["reinv_weight"]), kn=kn,
                 n_points=NPT, weight=WEIGHT)


def scenario(s):
    refs = dict(S_REFS)
    refs.update(scen_id=s, zero_curve=ZC[s], liab_shift=SH[s],
                reinv_term_years=tuple(PARAMS["portfolio"]["reinv_term_years"]),
                max_term_months=PARAMS["curve"]["max_term_months"])
    return mxlite.Space(S_CELLS, refs)


def trial(sc, A, proj_cells=PROJ_FEEDBACK):
    """One coupled trial: a Portfolio item and its 14 (weighted) Projection items, run t = 0 .. T-1."""
    port = mxlite.Space(PF_REF_CELLS, dict(PORT_REFS, scen=sc, opening_amount=float(A)))
    refs = dict(P_REFS); refs["data"] = DATA
    pts = [mxlite.Space(proj_cells, refs, {"idx": p, "portfolio": port}) for p in range(NPT)]
    port.set_ref("liab", pts)
    for t in range(T):          # month by month: keeps every recursion one month deep
        port.value(t)
    return port, pts


def start_amount():
    """A0: sum over the book of av_pp_init() * pols_if_init() (data only)."""
    refs = dict(P_REFS); refs["data"] = DATA
    a = 0.0
    for p in range(NPT):
        P = mxlite.Space(P_CELLS, refs, {"idx": p})
        a += WEIGHT[p] * (P.av_pp_init() * P.pols_if_init())
    return a


def solve(s, keep_series=False):
    sp = PARAMS["solve"]
    sc = scenario(s)
    A = [start_amount()]
    V = []
    t0 = time.perf_counter(); walls = []
    port = None
    while True:
        k = len(V)
        w0 = time.perf_counter()
        port, pts = trial(sc, A[k])
        V.append(port.terminal_value())
        walls.append(time.perf_counter() - w0)
        if abs(V[k]) <= sp["tol"] * abs(A[k]):
            break
        if k == 0 and keep_series:
            first = series(port, DEBUG)
        if k + 1 >= sp["max_trials"]:
            raise RuntimeError(f"scenario {SCEN[s]}: no convergence in {sp['max_trials']} trials")
        if k == 0:
            A.append(0.9 * A[0])
        else:
            A.append(A[k] - V[k] * (A[k] - A[k - 1]) / (V[k] - V[k - 1]))
    out = dict(scenario=SCEN[s], bel=A[-1], trials=len(V), A=A, V=V, wall_s=time.perf_counter() - t0, trial_walls=walls)
    if keep_series:
        out["first"] = first if len(V) > 1 else series(port, DEBUG)
        out["last"] = series(port, DEBUG)
    return out


def series(port, names):
    return np.array([[float(getattr(port, q)(t)) for t in range(T)] for q in names])


def _solve_worker(s):
    return solve(s, keep_series=(s == 0))


def run(workers=1):
    t0 = time.perf_counter()
    if workers > 1:
        import multiprocessing as mp
        with mp.get_context("fork").Pool(workers) as pool:
            res = pool.map(_solve_worker, range(len(SCEN)))
    else:
        res = [_solve_worker(s) for s in range(len(SCEN))]
    wall = time.perf_counter() - t0
    bel = [r["bel"] for r in res]
    imax = int(np.argmax(bel))
    first, last = res[0]["first"], res[0]["last"]          # [DEBUG quantities, T], base scenario
    nser = len(SERIES)
    value_last = last[DEBUG.index("value")]
    tail = [t for t in range(T) if abs(value_last[t]) < TAIL_FRACTION * bel[0]]
    exp = dict(scenarios=SCEN, bel=bel, bel_hex=[float(b).hex() for b in bel], trials=[r["trials"] for r in res],
               max_bel=bel[imax], max_bel_scenario=SCEN[imax],
               trial_history=[[[a, v] for a, v in zip(r["A"], r["V"])] for r in res],
               margins=[dict(last=abs(r["V"][-1]) / abs(r["A"][-1]) / PARAMS["solve"]["tol"],
                             previous=(abs(r["V"][-2]) / abs(r["A"][-2]) / PARAMS["solve"]["tol"]) if len(r["V"]) > 1 else None)
                        for r in res],
               start_amount=res[0]["A"][0], start_amount_hex=float(res[0]["A"][0]).hex(), series=SERIES, debug_series=DEBUG,
               tail_fraction=TAIL_FRACTION, base_tail_months=tail,
               reference_wall_s=dict(total=wall, workers=workers, per_scenario=[r["wall_s"] for r in res],
                                     per_trial=[r["trial_walls"] for r in res]))
    first[:nser].astype("<f8").tofile(os.path.join(EIN, "expected_base_trial0.bin"))
    last[:nser].astype("<f8").tofile(os.path.join(EIN, "expected_base_series.bin"))
    first.astype("<f8").tofile(os.path.join(EIN, "debug_base_trial0.bin"))
    json.dump(exp, open(os.path.join(EIN, "expected_bel.json"), "w"), indent=1)
    # the reference's own outputs in the platform layout (for check_ebs.py)
    ro = os.path.join(HERE, "ref_out"); os.makedirs(ro, exist_ok=True)
    json.dump(dict(scenarios=SCEN, bel=bel, bel_hex=exp["bel_hex"], trials=exp["trials"], max_bel=bel[imax],
                   max_bel_scenario=SCEN[imax], trial_history=exp["trial_history"]),
              open(os.path.join(ro, "ebs_bel.json"), "w"), indent=1)
    first[:nser].astype("<f8").tofile(os.path.join(ro, "ebs_base_trial0.bin"))
    last[:nser].astype("<f8").tofile(os.path.join(ro, "ebs_base_series.bin"))
    for s, r in enumerate(res):
        m = exp["margins"][s]
        print(f"{SCEN[s]:>13}: BEL {r['bel']:.6f}  trials {r['trials']}  |V|/(tol A) last {m['last']:.2e} previous "
              f"{m['previous']:.2e}  {r['wall_s']:.1f} s")
    print(f"max BEL {bel[imax]:.6f} ({SCEN[imax]}); start A0 {res[0]['A'][0]:.6f}; wall {wall:.1f} s on {workers} worker(s)")


def nofeedback():
    """Feedback off: the stored credit_rate, base scenario (rate shift 0.0). The 16 task-M quantities, summed
    over the book, must equal myga-inputs/expected_timing.bin x book_size / 11200 within 1e-12 relative."""
    MIN = os.environ.get("MYGA_INPUTS", "/home/user/modelx-benchmark-toolkit/pilot-package/myga-inputs")
    res = json.load(open(os.path.join(MIN, "results.json")))
    exp = np.fromfile(os.path.join(MIN, "expected_timing.bin")).reshape(16, res["T"]) * (NB / res["timing_policies"])
    port, pts = trial(scenario(0), start_amount(), PROJ_NOFEEDBACK)
    refs = {k: v for k, v in P_REFS.items() if isinstance(v, int)}
    mine = np.zeros_like(exp)
    for q, name in enumerate(res["quantities"]):
        c = res["calls"][name]
        for p in range(NPT):
            P = pts[p]
            for t in range(P.proj_len()):
                mine[q, t] += WEIGHT[p] * float(getattr(P, c[0])(t, *[refs[a] for a in c[1:]]))
    rel = np.abs(mine - exp) / np.maximum(np.abs(exp), 1e-300)
    ok = (np.abs(mine - exp) <= 1e-12 * np.abs(exp)) | (mine == exp)
    print(f"feedback off, base scenario: {int(ok.sum())} of {ok.size} totals within 1e-12 relative of task M x {NB}/11200; "
          f"max relative difference {float(rel[exp != 0].max()):.3e}; bit-equal {int((mine == exp).sum())}")
    # and the same with the published liab_cf Cell vs the weighted sums
    lc = np.array([port.liab_cf(t) for t in range(res["T"])])
    print(f"  liab_cf vs net_cf totals: max abs difference {float(np.abs(lc - exp[res['quantities'].index('net_cf')]).max()):.3e}")
    return bool(ok.all())


def fullbook():
    """The published Portfolio Cells verbatim (no REF_SUMS), book_size separate Projection items (policy n =
    point n mod 14, as a platform must do it), base scenario, first trial A0: compare with expected_base_trial0.bin
    by check_ebs.py's trial-0 rule. Slow (about 80 x one weighted trial)."""
    sc = scenario(0)
    A0 = start_amount()
    t0 = time.perf_counter()
    port = mxlite.Space(PF_CELLS, dict(PORT_REFS, scen=sc, opening_amount=A0))
    refs = dict(P_REFS); refs["data"] = DATA
    items = [mxlite.Space(PROJ_FEEDBACK, refs, {"idx": n % NPT, "portfolio": port}) for n in range(NB)]
    port.set_ref("liab", items)
    for t in range(T):
        port.value(t)
    wall = time.perf_counter() - t0
    got = series(port, SERIES)
    ref = np.fromfile(os.path.join(EIN, "expected_base_trial0.bin")).reshape(len(SERIES), T)
    ok = True
    for q, name in enumerate(SERIES):
        scale = np.abs(ref[q]).max(); e = np.abs(got[q] - ref[q]).max()
        ok &= bool(e <= 1e-9 * scale)
        print(f"  {name}: max |full book - weighted| = {e:.3e} ({e / scale:.1e} of the series scale)")
    nval = sum(P.n_values() for P in items)
    print(f"full book of {NB} items, base trial 0: {'PASS' if ok else 'FAIL'}; terminal value {port.terminal_value()!r}; "
          f"{nval} cached Projection values ({nval / NB:.0f} per policy); {wall:.1f} s")
    return ok


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "run"
    if cmd == "run":
        w = int(sys.argv[sys.argv.index("--workers") + 1]) if "--workers" in sys.argv else 1
        run(w)
    elif cmd == "nofeedback":
        sys.exit(0 if nofeedback() else 1)
    elif cmd == "fullbook":
        sys.exit(0 if fullbook() else 1)
    elif cmd == "trial":
        s, A = SCEN.index(sys.argv[2]), float(sys.argv[3])
        t0 = time.perf_counter(); port, _ = trial(scenario(s), A)
        print(f"V = {port.terminal_value()!r} ({time.perf_counter() - t0:.2f} s)")
    else:
        sys.exit(__doc__)
