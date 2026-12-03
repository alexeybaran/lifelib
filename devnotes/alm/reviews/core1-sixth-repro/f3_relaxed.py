"""F3: run 25 month 23 (paths 0, 9003), as is and at a 90% floor: 'count' / 'clip' x bid-offer
multiplier 1 / 5 / 100 -- rows relaxed, shortfall, key-rate breach, purchases' stressed change,
bid-offer, plan differences; the post-trade stressed term (held / purchased) per stress and the
shortfall measured with gains counting (owner) and capped; the bid-offer range over the
minimisers (authors' relaxed_range and an unrestricted variant without the zero-slack fixing)."""
import sys
sys.path.insert(0, '/home/user/alm_build/rev6-scratch')
from common6 import *
from dataclasses import replace
from almcore.portfoliolib import StrategySpec, strategy as pfs, decision as dec
from almcore.mandate import xmandate, solve


def make(how, mult=1.0):
    return pfs.make(StrategySpec('mandate', (('operating_cash', 0.70), ('relaxed_purchase_gains', how),
                                             ('bidoffer_mult', mult))), m.Strategy.defaults)


def unrestricted_range(mm, lp, vec, options=None):
    """relaxed_range without fixing phase 1's zero slacks at zero (all minimisers within rtol)."""
    import numpy as np
    INF = solve.INF if hasattr(solve, 'INF') else np.inf
    mrow, n = lp.nrow, lp.ncol
    pen = np.empty(mrow)
    for g in lp.groups:
        pen[g.start:g.start + g.R] = g.relax
    lo, hi = lp.row_lo, lp.row_hi
    soft = np.isfinite(pen)
    rl = np.nonzero(np.isfinite(lo) & soft)[0]; rh = np.nonzero(np.isfinite(hi) & soft)[0]
    ns = len(rl) + len(rh); w = np.concatenate([pen[rl], pen[rh]])
    lbx = np.concatenate([lp.col_lb, np.zeros(ns)]); ubx = np.concatenate([lp.col_ub, np.full(ns, INF)])
    indptr = np.concatenate([lp.A_indptr, lp.A_indptr[-1] + np.arange(1, ns + 1)])
    indices = np.concatenate([lp.A_indices, rl, rh]).astype(np.int32)
    data = np.concatenate([lp.A_data, np.ones(len(rl)), -np.ones(len(rh))])
    r = solve.highs_run(np.concatenate([np.zeros(n), w]), lbx, ubx, lo, hi, (indptr, indices, data), options=options)
    z1 = float(w @ r.x[n:])
    cnt = np.concatenate([np.diff(lp.A_indptr), np.full(ns, 2)])
    ip2 = np.concatenate([[0], np.cumsum(cnt)])
    sl_rows = np.stack([np.concatenate([rl, rh]), np.full(ns, mrow)], axis=1).ravel()
    sl_data = np.stack([np.concatenate([np.ones(len(rl)), -np.ones(len(rh))]), w], axis=1).ravel()
    ix2 = np.concatenate([lp.A_indices, sl_rows]).astype(np.int32); da2 = np.concatenate([lp.A_data, sl_data])
    cap = z1 * (1.0 + 1e-9) + 1e-9
    out = []
    for sgn in (1.0, -1.0):
        r2 = solve.highs_run(np.concatenate([sgn * vec, np.zeros(ns)]), lbx, ubx, np.concatenate([lo, [-INF]]),
                             np.concatenate([hi, [cap]]), (ip2, ix2, da2), options=options)
        out.append((r2.status, float(vec @ r2.x[:n])))
    return z1, out


for s in (0, 9003):
    R = m.Path[s].Run[25]
    inp = R.Decision[23].inputs()
    for case, x in (('as is', inp), ('floor 90%', replace(inp, floor=0.9 * R.value_pre(23)))):
        print(f'== path {s} run 25 m23 {case}: floor {x.floor:,.0f}', flush=True)
        ref = {}
        for how in ('count', 'clip'):
            for mult in (1.0, 5.0, 100.0):
                pl = make(how, mult).decide(x)
                rel = pl.diagnostics.get('relaxation', [])
                rows = {}
                for n_, _, v in rel:
                    k = n_.split('[')[0]; rows[k] = rows.get(k, 0.0) + v
                tv = pl.diagnostics['turnover']
                hq, cq = dec.post_units(x, pl)
                gains = [float(cq @ x.cand.dvd[:, k]) for k in range(x.cand.dvd.shape[1])]
                held_pre = [float(np.asarray(x.held.q) @ x.held.dvd[:, k]) for k in range(x.held.dvd.shape[1])]
                held_post = [float(hq @ x.held.dvd[:, k]) for k in range(x.held.dvd.shape[1])]
                own = post_req(x, pl, capg=False); capd = post_req(x, pl, capg=True)
                key = (how,)
                vec = np.concatenate([hq, cq])
                d = '' if key not in ref else f" | plan vs mult 1: max|dunits| {np.max(np.abs(vec - ref[key])):.3g}, rel L1 {np.abs(vec-ref[key]).sum()/max(np.abs(ref[key]).sum(),1e-12):.2e}"
                if key not in ref: ref[key] = vec
                print(f"  {how:5s} mult {mult:5g}: {pl.status} cash_relaxed={pfs.cash_relaxed(pl)} rows {{{', '.join(f'{k} {v:,.0f}' for k, v in rows.items())}}} "
                      f"bid-offer {tv['bidoffer_bonds']+tv['bidoffer_derivs']:.4f} purchases' dvd {np.round(gains)} held pre {np.round(held_pre)} held post {np.round(held_post)} "
                      f"shortfall owner(gains count) {own['floor']+own['buf']-own['liq']:,.0f} capped {capd['floor']+capd['buf']-capd['liq']:,.0f} "
                      f"post agg {np.round(own['agg'])}{d}", flush=True)
        for cap in (False, True):
            y = replace(x, cap_gains=True) if cap else x
            sp = make('count')
            pl = xmandate.decide(sp.mandate(y.settings.codes), *dec.to_mandate_objects(y), pricing=0, keep=True)
            mm, _, _, sol = pl.diagnostics['_model']
            bo = sum(sol.lp.obj_vec[t] for t in ('bidoffer_bonds', 'bidoffer_derivs', 'fx_cost'))
            lo, hi = solve.relaxed_range(mm, sol.lp, bo)
            z1, un = unrestricted_range(mm, sol.lp, bo)
            print(f"  range cap_gains={cap}: authors [{lo:.6f}, {hi:.6f}] rel {(hi-lo)/max(hi,1e-12):.2e}; unrestricted (all minimisers within rtol) "
                  f"{un} rel {(un[1][1]-un[0][1])/max(un[1][1],1e-12):.2e}; z1 {z1:,.2f}", flush=True)
