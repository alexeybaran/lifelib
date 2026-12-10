"""Run helpers for the precision study: single-level models (MYGA, ULSG, VA) and DV01, in any precision mode, with
the scored checks. Reads schedules from ../backends/schedule (read only) or a transformed copy in ./schedules."""
import copy, json, os, subprocess, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import xinterp as X

BACK = os.path.normpath(os.path.join(HERE, "..", "backends"))
PY = sys.executable
INPUTS = {"dv01": os.path.join(HERE, "dv01-inputs"), "dv01_25bp": os.path.join(HERE, "dv01-inputs")}
WORK = os.path.join(HERE, "work")


def load_schedule(model, path=None):
    p = path or os.path.join(BACK, "schedule", f"{model}.json")
    S = json.load(open(p))
    idir = INPUTS.get(model) or os.path.normpath(os.path.join(os.path.dirname(p if path is None else
                                                  os.path.join(BACK, "schedule", "x.json")), S["inputs"]["dir"]))
    return S, idir


def make(S, idir, mode):
    """mode: dict(prec='f64'|'f32'|'mixed', double=[...], single=set|'ALL', tangent=bool, count=bool, trace)"""
    S = copy.deepcopy(S)
    return X.XInterp(S, idir, prec=mode.get("prec", "f64"), double=mode.get("double"), single=mode.get("single"),
                     replay=mode.get("replay"), tangent=mode.get("tangent", False), count=mode.get("count", False),
                     trace=mode.get("trace", False))


# ----------------------------------------------------------------------------- single-level models
def run_model(model, mode, out, books=("shipped", "timing"), S=None, idir=None):
    if S is None: S, idir = load_schedule(model)
    it = make(S, idir, mode)
    P, T, NQ = it.P, it.T, len(it.Q)
    res = np.zeros((P, NQ, T)); disc = np.zeros((P, len(it.discrete), T), dtype="<i8"); errs = 0
    for p in range(P):
        r, e, ec = it.policy(p)
        res[p] = np.array(r, dtype=np.float64)
        disc[p] = np.array(it.last_discrete, dtype=np.int64).reshape(len(it.discrete), T)
        errs += bool(e)
    os.makedirs(out, exist_ok=True)
    if "shipped" in books:
        res.astype("<f8").tofile(os.path.join(out, S["check"]["shipped_out"]))
        disc.tofile(os.path.join(out, "discrete_shipped.bin"))
    if "timing" in books:
        N = S["inputs"]["timing_policies"]
        tot = np.zeros((NQ, T))
        for n in range(N): tot += res[n % P]
        tot.astype("<f8").tofile(os.path.join(out, S["check"]["timing_out"]))
    return {"errors": errs}


def check_model(model, ref, cand):
    """The unchanged four tests (snapshot of backends/precision in ./checks); returns dict test -> (worst, limit)."""
    j = os.path.join(cand, "check.json")
    subprocess.run([PY, os.path.join(HERE, "checks", "precision_check.py"), model, ref, cand, "--json", j,
                    "--schedule", os.path.join(BACK, "schedule", f"{model}.json"),
                    "--thresholds", os.path.join(HERE, "checks", "thresholds.json")], capture_output=True, text=True)
    r = json.load(open(j))
    out = {}
    for k, v in r["tests"].items():
        w = v.get("worst rel", v.get("worst (of policy max)"))
        if w is None: w = 0 if v["pass"] else 1e9
        lim = v.get("limit", 1)
        if "discrete" in k: w, lim = (0.0 if v["pass"] else float(v["differing cell values"]) + 1), 1
        out[k] = {"worst": float(w), "limit": float(lim), "score": float(w) / float(lim), "pass": v["pass"],
                  "at": v.get("at")}
    return out


def score(chk):
    k = max(chk, key=lambda k: chk[k]["score"])
    return chk[k]["score"], k


# ----------------------------------------------------------------------------- DV01
def run_dv01(S, idir, mode, book="shipped", closes=None, shock_bp=None, keep_items=False):
    """Returns dict: liability_pv [N][C][13], dv01 [C][12], cs01 [C][12], plus tangent results when mode['tangent'].
    closes: subset of the report's closes (default all). shock_bp: replace the bump literal (bump-and-revalue)."""
    S = copy.deepcopy(S)
    if shock_bp is not None: set_shock(S, shock_bp)
    lv = S["levels"][0]
    top = make(S, idir, {k: v for k, v in mode.items() if k not in ("tangent", "replay")})
    V = make(lv["schedule"], idir, mode)
    P = S["inputs"]["points"]
    N = P if book == "shipped" else 1050 if book == "twins1050" else int(book)
    row = (lambda n: n % 7) if book == "twins1050" else (lambda n: n % P)
    rep = S["report"]
    allc = rep["closes"]
    closes = allc if closes is None else closes
    curves = [X.TANGENT_SHOCK] if mode.get("tangent") else rep["curves"]
    qi_top = {q: i for i, q in enumerate(top.Q)}
    qv = {q: i for i, q in enumerate(V.Q)}
    lpv, cfs, proj, tang, items = {}, {}, {}, {}, {}
    for r in sorted({row(n) for n in range(N)}):
        outA, e, ec = top.policy(r)
        for ci, m in enumerate(closes):
            for imp in lv["imports"]:
                V.data[imp["field"]][r] = outA[qi_top[imp["from_quantity"]]][m + 1]
            V.data["valuation_month"] = m
            for kk, k in enumerate(curves):
                V.data["shock"] = k
                outV, e, ec = V.policy(r)
                L, T0 = V.last_L, V.last_T0
                pv = outV[qv["pv_acc"]][L - 1] if L - 1 >= T0 else 0.0
                if mode.get("tangent"):
                    pv = pv if isinstance(pv, X.Dual) else X.Dual(pv, np.zeros(12))
                    lpv[(r, ci, 0)] = -float(pv.v)
                    tang[(r, ci)] = np.asarray(pv.d, dtype=np.float64)          # d pv_acc / d s_k
                    cfs[(r, ci)] = [float(X.dval(x)) for x in outV[qv["net_cf"]]]
                else:
                    lpv[(r, ci, kk)] = -float(pv)
                    if k == -1: cfs[(r, ci)] = outV[qv["net_cf"]]
                if keep_items: items[(r, ci, k)] = V.last_trace if V.trace else None
                proj[r] = L
    nk = len(curves)
    lp = np.array([[[lpv[(row(n), ci, kk)] for kk in range(nk)] for ci in range(len(closes))] for n in range(N)])
    bpe = max(proj[row(n)] for n in range(N))
    res = {"liability_pv": lp, "closes": closes, "N": N, "bpe": bpe, "items": items}
    cf = {}
    for ci, m in enumerate(closes):
        c = [0.0] * V.T
        for n in range(N):
            x = cfs[(row(n), ci)]
            for t in range(V.T): c[t] += x[t]
        cf[ci] = c
    res["cf"] = cf
    price = V.c_keyed["mkt_price"]
    st = X.XPolicy(); st.row, st.k, st.cur, st.lz, st.err, st.err_cell, st.T0 = 0, {}, {}, {}, 0, 0, 0
    st.comp, st.calls, st.inj, st.tr = {}, {}, {}, None
    base_of = lambda ci: sum(lp[n, ci, 0] for n in range(N))
    if mode.get("tangent"):
        # dv01_k(h) ~ h * sum_i d pv_acc_i / d s_k ; cs01_k(h) ~ h * sum_j cf_j * dP_k/ds (from the price seed)
        dpv = np.zeros((len(closes), 12))
        for ci in range(len(closes)):
            for n in range(N): dpv[ci] += tang[(row(n), ci)]
        dcs = np.zeros((len(closes), 12))
        Vt = V
        for ci, m in enumerate(closes):
            for j in range(max(0, bpe - m - 1)):
                pr = Vt.tangent_price(m + 1, m + j + 2) if hasattr(Vt, "tangent_price") else None
                dcs[ci] += cf[ci][m + 1 + j] * pr
        res["d_dv01"], res["d_cs01"] = dpv, dcs
        return res
    dv01 = np.zeros((len(closes), nk - 1)); cs01 = np.zeros((len(closes), nk - 1))
    cs01_diff = np.zeros((len(closes), nk - 1))
    for ci, m in enumerate(closes):
        base = base_of(ci)
        for kk in range(1, nk):
            s = 0.0
            for n in range(N): s += lp[n, ci, kk]
            dv01[ci, kk - 1] = base - s
            c = 0.0; c2 = 0.0
            for j in range(max(0, bpe - m - 1)):
                pk = float(price(st, 0, {"as_of": m + 1, "sh": curves[kk], "maturity_month": m + j + 2}))
                pb = float(price(st, 0, {"as_of": m + 1, "sh": -1, "maturity_month": m + j + 2}))
                c += cf[ci][m + 1 + j] * pk
                c2 += cf[ci][m + 1 + j] * (pk - pb)
            cs01[ci, kk - 1] = base + c
            cs01_diff[ci, kk - 1] = c2          # report reformulated: sum cf * (P_k - P_base), no loop-PV in it
    res.update(dv01=dv01, cs01=cs01, cs01_diff=cs01_diff)
    return res


def set_shock(S, bp):
    """Replace the bump literal (shock_bp) in mkt_price and mkt_affected of both levels by bp (in rate units)."""
    old = S.get("variant", {}).get("shock_bp", 1e-4)
    n = 0
    def walk(x):
        nonlocal n
        if isinstance(x, dict):
            if x.get("op") == "const" and x.get("type") == "f64" and x.get("value") == old:
                x["value"] = bp; n += 1
            for v in x.values(): walk(v)
        elif isinstance(x, list):
            for v in x: walk(v)
    for SS in (S, S["levels"][0]["schedule"]):
        for f in SS["keyed_functions"]:
            if f["name"] in ("mkt_price", "mkt_affected"): walk(f["stmts"])
    assert n >= 2, n
    S.setdefault("variant", {})["shock_bp"] = bp
    return n


def dv01_scored(ref, cand, ci=0, cs_key="cs01"):
    """The owner's new DV01 target: total DV01 and total CS01 at the first close, each within 0.5%."""
    tr, tc = ref["dv01"][ci].sum(), cand["dv01"][ci].sum()
    cr, cc = ref["cs01"][ci].sum(), cand[cs_key][ci].sum()
    e1, e2 = abs(tc - tr) / abs(tr), abs(cc - cr) / abs(cr)
    return {"total_dv01_rel": e1, "total_cs01_rel": e2, "score": max(e1, e2) / 5e-3,
            "dv01_ref": tr, "dv01": tc, "cs01_ref": cr, "cs01": cc,
            "krd_worst_of_total": float(np.abs(cand["dv01"][ci] - ref["dv01"][ci]).max() / abs(tr)),
            "cs01_key_worst_rel": float((np.abs(cand[cs_key][ci] - ref["cs01"][ci]) / np.abs(ref["cs01"][ci])).max())}
