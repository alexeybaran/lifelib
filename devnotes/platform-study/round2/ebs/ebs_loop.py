"""Task E, independent second calculation (verification only): a plain month loop over the 14 weighted
points with array (NumPy) asset arithmetic, written apart from the Cell-style evaluator.

Independent of ebs_reference.py in: input reading, curve interpolation and discounting (np.interp,
np.power), par coupons, bond cash flows and values (vectorised over bonds, NumPy sums), the monthly
step and solve driver (explicit loop, liability first then assets each month), and the two changed
liability Cells (credit_rate and scenario_rate written here as Python closures from the stored model's
logic, not read from formulas/Projection_changed.py). Shared with it: the 125 unchanged stored Projection
Cells, exec'd from the stored model (they are checked bit for bit against task M by
`ebs_reference.py nofeedback` and by the task M verification), and mxlite.py.

Usage: python ebs_loop.py compare [SCEN ...]   coupled run at A0 and at the reference BEL vs the reference
       python ebs_loop.py solve SCEN            the solve with this loop, vs expected_bel.json
       python ebs_loop.py write OUT             solve every scenario with this loop, write the platform outputs into OUT
"""
import csv
import json
import os
import sys
import time
import types
from pathlib import Path

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
EIN = os.path.join(HERE, "ebs-inputs")
sys.path.insert(0, HERE)
import mxlite  # noqa: E402

MODEL = os.environ.get("EBS_MODEL", "/home/user/modelx-benchmark-toolkit/pilot-package/models/"
                       "fixed_deferred_annuity/MYGA_US_SEC")
sys.setrecursionlimit(200000)
P = json.load(open(os.path.join(EIN, "params.json")))
T, NB, NPT, SC = P["T"], P["book_size"], P["n_points"], P["scenarios"]
W = np.bincount(np.arange(NB) % NPT, minlength=NPT).astype(float)
BUF = P["portfolio"]["buffer_ratio"]; SPREAD = P["liability"]["crediting_spread"]
TERMS = np.array(P["portfolio"]["reinv_term_years"]) * 12; RW = np.array(P["portfolio"]["reinv_weight"]); G = len(TERMS)
KMAX = P["curve"]["max_term_months"]

# ---- inputs
ob = np.genfromtxt(os.path.join(EIN, "opening_portfolio.csv"), delimiter=",", names=True, dtype=None, encoding=None)
OC, OM, OW = ob["coupon_rate"].astype(float), ob["maturity_month"].astype(np.int64), ob["face_weight"].astype(float)
NO = len(OC)
CURVE = {}
with open(os.path.join(EIN, "zero_curves.csv")) as f:
    rd = csv.reader(f); hdr = next(rd)
    for r in rd:
        CURVE.setdefault(r[0], []).append([float(x) for x in r[2:]])
CURVE = {k: np.array(v) for k, v in CURVE.items()}       # [T+1, 1 + 30]: liab shift, z1..z30


class Curves:
    def __init__(self, name):
        c = CURVE[name]
        self.shift = c[:, 0]
        knots = np.arange(1, 31, dtype=float)
        y = np.arange(KMAX + 1) / 12.0
        z = np.array([np.interp(y, knots, c[tau, 1:]) for tau in range(T + 1)])   # flat outside 1..30
        self.df = np.power(1.0 + z, -y[None, :])                                  # [T+1, KMAX+1]
        n6 = [np.arange(6, n + 1, 6) for n in TERMS]
        self.par = np.array([[2.0 * (1.0 - self.df[tau, n]) / self.df[tau, k6].sum() for n, k6 in zip(TERMS, n6)]
                             for tau in range(T + 1)])                            # [T+1, G]


def values(cpn, mat, tau, df_row):
    """per-unit value at time tau of bonds (arrays), vectorised over bonds and coupon dates"""
    rem = mat - tau
    j = np.arange(0, 61)[None, :]
    k = rem[:, None] - 6 * j                                      # times to the payments still due
    live = k > 0
    cf = np.where(live, 0.5 * cpn[:, None], 0.0)
    v = (cf * df_row[np.where(live, k, 0)]).sum(axis=1)
    return np.where(rem > 0, v + df_row[np.maximum(rem, 0)], 0.0)


def flows(cpn, mat, tau):
    due = (mat >= tau) & ((mat - tau) % 6 == 0)
    return np.where(due, 0.5 * cpn + np.where(mat == tau, 1.0, 0.0), 0.0)


# ---- liability: stored cells, the two changed ones written here
D_CELLS, D_REFS, _ = mxlite.read_space(os.path.join(MODEL, "Data", "__init__.py"))
P_CELLS, P_REFS, _ = mxlite.read_space(os.path.join(MODEL, "Projection", "__init__.py"))
DATA = mxlite.Space(D_CELLS, D_REFS, {"_model": types.SimpleNamespace(path=Path(MODEL))})


def make_points(state, cur, feedback=True):
    pts = []
    refs = dict(P_REFS); refs["data"] = DATA
    for p in range(NPT):
        sp = mxlite.Space(P_CELLS, refs, {"idx": p})
        ns = sp._ns

        def scenario_rate(t, name, ns=ns):
            s = ns["scenario_number"]()
            m = min(t, DATA.scenario_last_mth())
            arr = DATA.mva_ref_yield_array() if name == ns["MVA_REF_YIELD"] else DATA.market_rate_array()
            return float(arr[s, m]) + float(cur.shift[t])

        def credit_rate(t, ns=ns):
            if not ns["is_active"](t):
                return 0.0
            if ns["duration_mth"](t) < 12 * ns["guar_period"]():
                return ns["declared_rate_initial"]()
            m = ns["redeclare_month"](t) - ns["duration_mth_init"]()
            if m < ns["t_entry"]():
                return ns["credit_rate_init"]()
            if feedback:
                return max(ns["gmir"](), state["earned"][m - 1 + 1] - SPREAD)   # earned[0] is the opening (t = -1)
            return max(ns["gmir"](), ns["market_rate"](m) - ns["renewal_spread"])
        ns["scenario_rate"] = scenario_rate
        ns["credit_rate"] = credit_rate
        pts.append(sp)
    return pts


def run(name, A, feedback=True, record=False):
    cur = Curves(name)
    n_slots = NO + G * T
    cpn = np.zeros(n_slots); mat = np.zeros(n_slots, dtype=np.int64); u = np.zeros(n_slots)
    cpn[:NO], mat[:NO] = OC, OM
    v0 = (OW * values(OC, OM, 0, cur.df[0])).sum()
    u[:NO] = OW * ((1.0 - BUF) * A / v0)
    cash = BUF * A
    held = u != 0
    state = {"earned": [float((u[held] * cpn[held]).sum() / u[held].sum())]}
    pts = make_points(state, cur, feedback)
    L = [pt.proj_len() for pt in pts]
    out = {k: np.zeros(T) for k in ("liab_cf", "mv", "cash", "earned_rate", "renewal_rate", "total_av", "total_pols",
                                    "receipts", "cash_pre", "mv_pre", "sell_frac", "reinvest", "value")}
    for t in range(T):
        tau = t + 1
        # liability of month t (reads earned[.. t-1] only)
        live = [p for p in range(NPT) if t < L[p]]
        lc = np.array([pts[p].net_cf(t) for p in live]) @ W[live] if live else 0.0
        if record:
            out["total_av"][t] = np.array([pts[p].av_at(t, 7) for p in live]) @ W[live] if live else 0.0
            out["total_pols"][t] = np.array([pts[p].pols_if(t) for p in live]) @ W[live] if live else 0.0
        # assets
        h = np.nonzero(u)[0]
        rec = (u[h] * flows(cpn[h], mat[h], tau)).sum()
        cpre = cash / cur.df[t, 1] + rec + lc
        uv = values(cpn[h], mat[h], tau, cur.df[tau])
        mvp = (u[h] * uv).sum()
        wv = cpre + mvp
        fl = BUF * wv if wv > 0 else 0.0
        f = min(1.0, (fl - cpre) / mvp) if (cpre < fl and mvp > 0) else 0.0
        s = cpre - fl if cpre > fl else 0.0
        u[h[mat[h] <= tau]] = 0.0
        if f > 0:
            u[h] *= (1.0 - f)
        if s > 0:
            sl = NO + G * t + np.arange(G)
            cpn[sl] = cur.par[tau]; mat[sl] = tau + TERMS; u[sl] = RW * s
        cash = cpre + f * mvp - s
        h = np.nonzero(u)[0]
        mv = (u[h] * values(cpn[h], mat[h], tau, cur.df[tau])).sum()
        er = float((u[h] * cpn[h]).sum() / u[h].sum()) if u[h].sum() > 0 else state["earned"][-1]
        out["renewal_rate"][t] = state["earned"][-1] - SPREAD
        state["earned"].append(er)
        for k, v in (("liab_cf", lc), ("mv", mv), ("cash", cash), ("earned_rate", er), ("receipts", rec),
                     ("cash_pre", cpre), ("mv_pre", mvp), ("sell_frac", f), ("reinvest", s), ("value", cash + mv)):
            out[k][t] = v
    return out


def start_amount():
    refs = dict(P_REFS); refs["data"] = DATA
    return sum(W[p] * (mxlite.Space(P_CELLS, refs, {"idx": p}).av_pp_init()
                       * mxlite.Space(P_CELLS, refs, {"idx": p}).pols_if_init()) for p in range(NPT))


def solve(name):
    A = [start_amount()]; V = []
    while True:
        V.append(run(name, A[-1])["value"][-1])
        if abs(V[-1]) <= P["solve"]["tol"] * abs(A[-1]) or len(V) >= P["solve"]["max_trials"]:
            return A, V
        A.append(0.9 * A[0] if len(V) == 1 else A[-1] - V[-1] * (A[-1] - A[-2]) / (V[-1] - V[-2]))


def compare(names):
    sys.path.insert(0, os.path.join(EIN, "formulas"))
    import ebs_reference as R
    exp = json.load(open(os.path.join(EIN, "expected_bel.json")))
    worst = 0.0
    for name in names:
        s = SC.index(name)
        for label, A in (("A0", start_amount()), ("BEL", exp["bel"][s])):
            t0 = time.perf_counter(); mine = run(name, A, record=True); wl = time.perf_counter() - t0
            port, _ = R.trial(R.scenario(s), A)
            line = []
            val = np.array([float(port.value(t)) for t in range(T)])
            body = np.abs(val) >= exp["tail_fraction"] * A        # the run-off tail at a solved amount is excluded for ratios
            ntail = int((~body).sum())
            for q in R.DEBUG:
                ref = np.array([float(getattr(port, q)(t)) for t in range(T)])
                scale = max(np.abs(ref).max(), 1e-300)
                dd = np.abs(mine[q] - ref) / scale
                d = float(dd.max())
                if q in ("earned_rate", "renewal_rate", "sell_frac"):
                    tl = float(dd[~body].max()) if ntail else 0.0
                    d = float(dd[body].max())
                    line.append(f"{q} {d:.1e} (tail {tl:.1e})")
                else:
                    line.append(f"{q} {d:.1e}")
                worst = max(worst, d)
            tv = abs(mine["value"][-1] - port.terminal_value()) / A
            print(f"{name} at {label} = {A:.6f} ({ntail} tail months): max |loop - reference| / max |reference| per series: " + ", ".join(line)
                  + f"; terminal value {mine['value'][-1]:.6e} vs {port.terminal_value():.6e} (diff / A {tv:.1e}); loop {wl:.1f} s")
    print(f"worst normalised difference {worst:.2e}: " + ("PASS (<= 1e-10)" if worst <= 1e-10 else "FAIL"))
    return worst <= 1e-10


def _solve_all(name):
    A = [start_amount()]; V = []; first = last = None
    while True:
        o = run(name, A[-1], record=(name == SC[0]))
        V.append(o["value"][-1])
        if len(V) == 1:
            first = o
        if abs(V[-1]) <= P["solve"]["tol"] * abs(A[-1]) or len(V) >= P["solve"]["max_trials"]:
            return A, V, first, o
        A.append(0.9 * A[0] if len(V) == 1 else A[-1] - V[-1] * (A[-1] - A[-2]) / (V[-1] - V[-2]))


def write(out, workers=4):
    """Solve every scenario with this loop and write the platform output layout of PILOT-EBS-TASK.md into OUT."""
    import multiprocessing as mp
    t0 = time.perf_counter()
    with mp.get_context("fork").Pool(workers) as pool:
        res = pool.map(_solve_all, SC)
    wall = time.perf_counter() - t0
    os.makedirs(out, exist_ok=True)
    bel = [r[0][-1] for r in res]; imax = int(np.argmax(bel))
    json.dump(dict(scenarios=SC, bel=bel, bel_hex=[float(b).hex() for b in bel], trials=[len(r[1]) for r in res],
                   max_bel=bel[imax], max_bel_scenario=SC[imax],
                   trial_history=[[[a, v] for a, v in zip(r[0], r[1])] for r in res]),
              open(os.path.join(out, "ebs_bel.json"), "w"), indent=1, default=float)
    names = ["liab_cf", "mv", "cash", "earned_rate", "renewal_rate", "total_av", "total_pols"]
    np.array([res[0][2][q] for q in names]).astype("<f8").tofile(os.path.join(out, "ebs_base_trial0.bin"))
    np.array([res[0][3][q] for q in names]).astype("<f8").tofile(os.path.join(out, "ebs_base_series.bin"))
    ntr = sum(len(r[1]) for r in res)
    json.dump(dict(platform="python-loop (verification)", task="ebs", book=NB, threads=workers, workers_kind="processes",
                   cores=os.cpu_count(), load_average_at_start=float(open("/proc/loadavg").read().split()[0]),
                   process_s=None, prep_s=None, load_inputs_s=None, first_run_s=wall, warm_runs_s=None, warm_run_s=None,
                   peak_rss_mb=None, n_scenario_items=len(SC), n_portfolio_items=ntr, n_projection_items=ntr * NPT,
                   note="14 weighted points, not book_size items: verification only"),
              open(os.path.join(out, "timing_ebs.json"), "w"), indent=1)
    print(f"wrote {out}: {ntr} trials, {wall:.1f} s on {workers} workers")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "compare"
    if cmd == "compare":
        sys.exit(0 if compare(sys.argv[2:] or ["base", "up_down"]) else 1)
    elif cmd == "write":
        write(sys.argv[2])
    elif cmd == "solve":
        name = sys.argv[2]
        exp = json.load(open(os.path.join(EIN, "expected_bel.json")))
        A, V = solve(name)
        ref = exp["bel"][SC.index(name)]
        print(f"{name}: loop BEL {A[-1]!r} in {len(V)} trials; reference {ref!r} in {exp['trials'][SC.index(name)]}; "
              f"relative difference {abs(A[-1] - ref) / ref:.2e}; loop terminal value / A {V[-1] / A[-1]:.2e}")
