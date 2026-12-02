"""Accuracy analysis of X-LIAB (offline, from analysis_run.py's arrays).

    python analyze.py --main ANALYSIS/hetero2000_s1_all.npz --book BOOKDIR
                      [--other ANALYSIS/hetero2000_s2_g0.npz ...] --moves results/curve_moves.json
                      --json results/accuracy.json

Sign conventions (ARCHITECTURE 2.1): value > 0 is an obligation; sensitivity = value(shocked) -
value(base).  full_j = pv_j - pv_base (re-projection); disc_j = pvd_j - pv_base (base cash flows
discounted on curve j: the CS01 part); beh_j = full_j - disc_j (the cash flows' reaction).
"""
import argparse, json
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.cluster.vq import kmeans2

from xliab.model import K12, K5, S12, S5, PAR, S5_10, S5_M, SHOCKS, CLOSES

BASE = len(SHOCKS)


def tri(keys, node, tau):
    """Market.shock_weight on an array of tenors."""
    tau = np.asarray(tau, float)
    w = np.zeros_like(tau)
    k = keys[node]
    left = keys[node - 1] if node > 0 else None
    right = keys[node + 1] if node < len(keys) - 1 else None
    lo = tau <= k
    w[lo] = 1.0 if left is None else np.maximum(0.0, (tau[lo] - left) / (k - left))
    w[~lo] = 1.0 if right is None else np.maximum(0.0, (right - tau[~lo]) / (right - k))
    return w


def pct(x, q):
    return float(np.percentile(x, q)) if len(x) else float('nan')


def span(full, moves):
    """5 keys against 12, book level, per close."""
    s12 = full[:, list(S12)]                       # (closes, 12)
    s5 = full[:, list(S5)]
    par = full[:, PAR]
    # (a) the 5-key vector the 12-key vector implies (first order, curve moves in the 5-key family)
    B = np.array([[tri(K5, j, [t])[0] for j in range(5)] for t in K12])   # 12 x 5
    s5_from12 = s12 @ B
    # (b) the 12-key vector the 5-key vector implies: a 1 bp move at 12-key node i read at the
    #     5 key tenors (the 12-key curve interpolates linearly, flat beyond 240)
    C = np.array([[tri(K12, i, [t])[0] for t in K5] for i in range(12)])  # 12 x 5
    s12_from5 = s5 @ C.T
    resid = s12 - s12_from5
    # (c) P&L explain on one-year G2++ moves
    ten = moves['tenors']
    mv = np.array(moves['moves'])
    i12 = [ten.index(t) for t in K12]
    i5 = [ten.index(t) for t in K5]
    d12 = mv[:, i12] / 1e-4                          # in bp
    d5 = mv[:, i5] / 1e-4
    rows = []
    for c in range(full.shape[0]):
        l12 = d12 @ s12[c]
        l5 = d5 @ s5[c]
        ok = np.abs(l12) > 1e-9 * max(1.0, np.abs(par[c]))
        rel = np.abs(l5[ok] - l12[ok]) / np.abs(l12[ok])
        rows.append((np.median(rel), np.percentile(rel, 95),
                     np.sqrt(np.mean((l5 - l12) ** 2)) / np.sqrt(np.mean(l12 ** 2))))
    rows = np.array(rows)
    scale = np.abs(par)
    good = scale > 0
    return {
        's5_vs_implied_from_12_rel_err': {
            'median': pct((np.abs(s5 - s5_from12).sum(1) / np.abs(s5).sum(1))[good], 50),
            'max': float((np.abs(s5 - s5_from12).sum(1) / np.abs(s5).sum(1))[good].max())},
        'unspanned_12key_residual_over_parallel': {
            'median': pct((np.abs(resid).sum(1) / scale)[good], 50),
            'max': float((np.abs(resid).sum(1) / scale)[good].max()),
            'largest_key_share_median': pct((np.abs(resid).max(1) / scale)[good], 50)},
        'by_key_residual_over_parallel_close_-1': dict(zip(map(str, K12), (resid[0] / par[0]).round(4).tolist())),
        's12_close_-1': s12[0].tolist(), 's5_close_-1': s5[0].tolist(), 'par_close_-1': float(par[0]),
        's5_sum_over_par_median': pct((s5.sum(1) / par)[good], 50),
        's12_sum_over_par_median': pct((s12.sum(1) / par)[good], 50),
        'pnl_explain_g2pp': {'moves': len(mv), 'median_rel_err_median_over_closes': pct(rows[:, 0], 50),
                             'p95_rel_err_median_over_closes': pct(rows[:, 1], 50),
                             'p95_rel_err_max_over_closes': float(rows[:, 1].max()),
                             'rms_err_over_rms_pnl_median_over_closes': pct(rows[:, 2], 50),
                             'rms_err_over_rms_pnl_max_over_closes': float(rows[:, 2].max()),
                             'rms_err_over_rms_pnl_close_-1': float(rows[0, 2])},
        's5_vs_implied_from_12_by_key_close_-1': (s5[0] / s5_from12[0]).round(4).tolist(),
    }


def groups_of(book, info, closes):
    """Labels of each (policy, close)."""
    n, c = info.shape[:2]
    arch = np.repeat(book['renewal_architecture'].to_numpy()[:, None], c, 1)
    fam = np.repeat(book['mva_family'].to_numpy()[:, None], c, 1)
    gp = np.repeat(book['guar_period'].to_numpy()[:, None], c, 1)
    dur = info[..., 3]
    py = np.where(dur >= 0, dur // 12 + 1, 0)
    in_igp = (dur >= 0) & (dur < 12 * gp)
    state = np.where(dur < 0, 'not issued', np.where(in_igp, 'initial GP', 'after initial GP'))
    money = info[..., 1] - info[..., 2]           # credited - competitor (entry month)
    mb = np.select([np.isnan(money), money < -0.01, money < -0.005, money < 0, money < 0.005],
                   ['n/a', '< -100bp', '-100..-50bp', '-50..0bp', '0..+50bp'], '> +50bp')
    rem = info[..., 0]
    rb = np.select([rem <= 0, rem <= 60, rem <= 120, rem <= 240, rem <= 360],
                   ['0', '1-60', '61-120', '121-240', '241-360'], '> 360')
    return {'type': np.char.add(np.char.add(arch.astype(str), ' / '), fam.astype(str)),
            'guarantee period': gp.astype(str), 'state at close': state,
            'moneyness (credited - competitor)': mb, 'remaining months': rb}


def decomposition(pv, pvd, react, info, book):
    base = pv[..., BASE]
    full = pv[..., :BASE] - base[..., None]
    disc = pvd[..., :BASE] - base[..., None]
    beh = full - disc
    keys = list(S5) + [PAR]
    out = {}
    # book level by key
    F = full.sum(0); D = disc.sum(0); Bh = beh.sum(0)
    out['book_by_key'] = {str(K5[i] if i < 5 else 'parallel'): {
        'behavioural_share_of_full_median_over_closes': pct((Bh[:, k] / F[:, k])[np.abs(F[:, k]) > 0], 50),
        'close_-1': {'full': float(F[0, k]), 'discount_only': float(D[0, k]), 'behavioural': float(Bh[0, k])}}
        for i, k in enumerate(keys)}
    # by group: sum |beh| / sum |full| over the five keys
    labels = groups_of(book, info, None)
    b5 = np.abs(beh[..., list(S5)]).sum(-1)
    f5 = np.abs(full[..., list(S5)]).sum(-1)
    bp_ = beh[..., PAR]; fp = full[..., PAR]
    act = info[..., 0] > 0
    out['by_group'] = {}
    for name, lab in labels.items():
        rows = {}
        for g in np.unique(lab[act]):
            sel = act & (lab == g)
            rows[str(g)] = {'cells': int(sel.sum()),
                            'abs_behav_over_abs_full_5keys': float(b5[sel].sum() / max(f5[sel].sum(), 1e-300)),
                            'behav_over_full_parallel': float(bp_[sel].sum() / fp[sel].sum()) if fp[sel].sum() else None,
                            'share_of_book_abs_full_5keys': float(f5[sel].sum() / f5[act].sum())}
        out['by_group'][name] = rows
    # cells where discount-only is within tolerance (per (policy, close): all five keys)
    tol = {}
    for t in (0.01, 0.05, 0.10):
        ok = act & (np.abs(beh[..., list(S5)]) <= t * np.abs(full[..., list(S5)]) + 1e-12).all(-1)
        tol[str(t)] = {'cells_share': float(ok.sum() / act.sum()),
                       'share_of_abs_full': float(f5[ok].sum() / f5[act].sum())}
    out['discount_only_within_tol_per_cell'] = tol
    # restart: where behaviour reacts
    rem = info[..., 0]
    te = None
    r = {}
    for i, k in enumerate(keys):
        rm = react[..., k].astype(float)
        # react is on the valuation clock; months to first reaction from the close
        first = rm - (np.arange(len(CLOSES[:pv.shape[1]]))[None, :] * 12)   # t_entry = v + 1 = 12d
        never = act & (first >= rem)
        frac_skipped = np.where(act, np.minimum(first, rem) / np.maximum(rem, 1), 0)
        r[str(K5[i] if i < 5 else 'parallel')] = {
            'no_reaction_cells_share': float(never.sum() / act.sum()),
            'projection_months_skipped_share': float((frac_skipped * rem)[act].sum() / rem[act].sum())}
    out['restart'] = r
    return out, full, disc, beh


def estimators(pv, full, disc, beh):
    base = pv[..., BASE]
    keys = list(S5)
    F = full.sum(0)                      # (closes, 31)
    par = F[:, PAR]
    val = base.sum(0)
    est = {}
    # E0 discount only
    est['discount_only'] = disc[..., keys].sum(0)
    # E1 behavioural part of a parallel shock allocated by the discount sensitivities
    w = np.divide(disc[..., keys], disc[..., [PAR]], out=np.zeros_like(disc[..., keys]),
                  where=np.abs(disc[..., [PAR]]) > 0)
    est['parallel_allocated'] = (disc[..., keys] + beh[..., [PAR]] * w).sum(0)
    # E2 +10 bp / 10 and two-sided
    est['bump_10bp_scaled'] = full[..., list(S5_10)].sum(0) / 10.0
    est['two_sided'] = (full[..., keys] - full[..., list(S5_M)]).sum(0) / 2.0
    out = {}
    ref = F[:, keys]
    ok = np.abs(par) > 0
    for name, e in est.items():
        err = e - ref
        out[name] = {
            'max_abs_err_over_abs_parallel': float((np.abs(err).max(1) / np.abs(par))[ok].max()),
            'median_abs_err_over_abs_parallel': pct((np.abs(err).max(1) / np.abs(par))[ok], 50),
            'max_rel_err_per_key': float((np.abs(err) / np.maximum(np.abs(ref), 1e-12))[ok].max()),
            'median_rel_err_per_key': pct((np.abs(err) / np.maximum(np.abs(ref), 1e-12))[ok].ravel(), 50),
            'max_abs_err_over_value': float((np.abs(err).max(1) / np.abs(val))[ok].max()),
            'close_-1_err_by_key': err[0].tolist()}
    return out


def select_reps(pv, book, cf0, k, features, strata=False, seed=1):
    """Representatives and weights (the lifelib cluster library's method: k-means; the policy
    nearest each centroid; scaled by the cluster's size = premium x count)."""
    n = pv.shape[0]
    size = (book['premium'] * book['policy_count']).to_numpy()
    years = -(-cf0.shape[1] // 12)
    cfy = np.zeros((n, years))
    for y in range(years):
        cfy[:, y] = cf0[:, 12 * y:12 * y + 12].sum(1)
    if features == 'cf_shape':
        feats = cfy / size[:, None]
    elif features == 'cf_abs':
        feats = cfy.copy()
    else:
        base0 = pv[:, 0, BASE]
        feats = np.column_stack([base0, pv[:, 0, list(S5)] - base0[:, None], pv[:, 0, PAR] - base0])
        feats = feats / feats.std(0).clip(1e-300)
    if strata:
        key = (book['renewal_architecture'].astype(str) + '/' + book['guar_period'].astype(str)
               + '/' + np.where(book['duration_mth'] < 0, 'future', 'inforce')).to_numpy()
    else:
        key = np.zeros(n, dtype=object)
    reps, w = [], []
    groups = [np.flatnonzero(key == g) for g in np.unique(key)]
    alloc = [max(1, int(round(k * len(g) / n))) for g in groups]
    for g, kg in zip(groups, alloc):
        kg = min(kg, len(g))
        cent, lab = kmeans2(feats[g], kg, minit='++', seed=seed)
        for c in range(kg):
            mem = g[lab == c]
            if not len(mem):
                continue
            dd = ((feats[mem] - cent[c]) ** 2).sum(1)
            r = mem[dd.argmin()]
            reps.append(r)
            w.append(size[mem].sum() / size[r])
    return np.array(reps), np.array(w)


def compress(main, others, book, cf0, ks, features, seed=1, strata=False):
    """Errors of the compressed book on every close and path (features: 'cf_shape' = expected
    net cash flows from t0 in annual buckets aligned with the closes, per unit of size;
    'cf_abs' = the same, not divided; 't0_values' = base value, 5-key and parallel
    sensitivities at t0; '+strata' = k-means within renewal architecture x guarantee period x
    issued/not issued)."""
    if features.endswith('+strata'):
        features, strata = features[:-7], True
    pv = main['pv']
    n = pv.shape[0]
    res = {}
    for k in ks:
        reps, w = select_reps(pv, book, cf0, k, features, strata, seed)
        rows = {}
        for name, data in [('calibration path', main)] + others:
            P = data['pv']
            idx = [BASE] + list(S5) + [PAR]
            true = P[:, :, idx].sum(0)
            approx = (P[reps][:, :, idx] * w[:, None, None]).sum(0)
            tv, av = true[:, 0], approx[:, 0]
            ts, as_ = true[:, 1:] - tv[:, None], approx[:, 1:] - av[:, None]
            big = np.abs(tv) >= 0.1 * np.abs(tv).max()       # closes holding >= 10% of the peak value
            par = np.abs(ts[:, -1])
            e_sens = np.abs(as_ - ts)[:, :5].max(1)
            rows[name] = {
                'value_err_over_t0_value_max': float((np.abs(av - tv) / abs(tv[0])).max()),
                'value_rel_err_max_big_closes': float((np.abs(av - tv) / np.abs(tv))[big].max()),
                'value_rel_err_median_big_closes': pct((np.abs(av - tv) / np.abs(tv))[big], 50),
                'sens_err_over_parallel_max_big_closes': float((e_sens / par)[big].max()),
                'sens_err_over_parallel_median_big_closes': pct((e_sens / par)[big], 50),
                'sens_err_over_t0_parallel_max': float((e_sens / par[0]).max()),
                'value_rel_err_close_-1': float(abs(av[0] - tv[0]) / abs(tv[0])),
                'sens_err_over_parallel_close_-1': float(e_sens[0] / par[0]),
                'big_closes': int(big.sum())}
        res[str(k)] = {'representatives': int(len(reps)), 'reduction': float(n / len(reps)), **rows}
    return res


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--main', required=True); p.add_argument('--book', required=True)
    p.add_argument('--other', nargs='*', default=[]); p.add_argument('--moves')
    p.add_argument('--json', required=True); p.add_argument('--cf0', required=True)
    p.add_argument('--compress-only', action='store_true')
    p.add_argument('--ks', default='10,20,50,100,200,400')
    p.add_argument('--features', default='cf_shape,cf_abs,t0_values,cf_shape+strata,cf_abs+strata')
    a = p.parse_args()
    d = np.load(a.main)
    book = pd.read_csv(Path(a.book) / 'model_point_table_sec.csv').iloc[d['ids']].reset_index(drop=True)
    pv, pvd, react, info = d['pv'], d['pvd'], d['react'], d['info']
    out = {'policies': int(pv.shape[0]), 'closes': int(pv.shape[1]), 'path': int(d['s'])}
    if not a.compress_only:
        dec, full, disc, beh = decomposition(pv, pvd, react, info, book)
        out['span_5_vs_12'] = span(full.sum(0), json.loads(Path(a.moves).read_text()))
        out['decomposition'] = dec
        out['estimators'] = estimators(pv, full, disc, beh)
    others = [(f'path {int(np.load(f)["s"])}', {'pv': np.load(f)['pv']}) for f in a.other]
    d = {'pv': pv, 's': d['s'], 'ids': d['ids']}
    cf0 = np.load(a.cf0)[d['ids']]
    ks = tuple(int(k) for k in a.ks.split(','))
    out['compression'] = {f: compress(d, others, book, cf0, ks, f)
                          for f in a.features.split(',')}
    Path(a.json).write_text(json.dumps(out, indent=1, default=float))
    print(json.dumps(out, indent=1, default=float)[:6000])


if __name__ == '__main__':
    main()
