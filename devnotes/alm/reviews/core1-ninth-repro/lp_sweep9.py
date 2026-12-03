"""Claims T(a)-(e) on the fixture's LP decisions (lp_inputs.pkl, no model loaded).
Per decision, cold one-shot solves (xmandate.decide, pricing as the strategy):
  lex seeds 0/7/13/99, two 1e-12 perturbations, candidate order shuffled, held order shuffled;
  nolex seeds 0/7/13 (was it unstable before?);
  the model's own plan (its run's reproducibility: 'fast' warm across decisions by default)
  against the cold lex plan;
  lex diagnostics (how, objective_change, moved, time), objective vs nolex (bp of base);
  LEX_TOL variants 1e-9 / 1e-5 (sensitivity of the face to the tolerance).
argv: out.jsonl [mode]   mode 'full' (default) | 'hash' (seed-0 lex plan digest only)"""
import sys, json, time, copy, pickle, hashlib
from dataclasses import replace
sys.path.insert(0, '/home/user/alm_build/review-core1-adv/devnotes/alm/core')
sys.path.insert(0, '/home/user/alm_build/review-core1-adv/devnotes/alm/core/bench')
sys.path.append('/home/user/alm_build/review-core1-adv/devnotes/alm/core/tests')
import almcore_path; almcore_path.setup()
import numpy as np
import tiebreak as TB
import almcore.mandate.solve as SV
import almcore.mandate.lp as LPM
from almcore.mandate import xmandate
from almcore.portfoliolib import decision as dec, strategy as pfs

data = pickle.load(open('/home/user/alm_build/rev9-scratch/lp_inputs9.pkl', 'rb'))
out = open(sys.argv[1], 'w')
mode = sys.argv[2] if len(sys.argv) > 2 else 'full'


def key_of(pl, cand=None):
    """plan keyed by identity: buys by pool row (cand.row of the table solved), sells by
    (cohort, row), fx by pair."""
    rows = np.asarray(pl.buy_rows)
    if cand is not None:
        rows = np.asarray(cand.row)[rows]
    b = {int(r): float(u) for r, u in zip(rows, pl.buy_units) if abs(u) > TB.DUST}
    s = {(int(c), int(r)): float(u) for c, r, u in zip(pl.sell_cohort, pl.sell_row, pl.sell_units)
         if abs(u) > TB.DUST}
    f = {(int(a), int(b_)): float(u) for a, b_, u in zip(pl.fx_from, pl.fx_to, pl.fx_amount)
         if abs(u) > TB.DUST}
    return b, s, f


def maxdiff(a, b):
    """largest |difference| over positions, relative to the larger (0 if identical within
    the bench's tolerance), and whether the set of positions differs."""
    setd, mv, ab = False, 0.0, 0.0
    for x, y in zip(a, b):
        for k in set(x) | set(y):
            u, v = x.get(k, 0.0), y.get(k, 0.0)
            ab = max(ab, abs(u - v))
            if abs(u - v) <= TB.ATOL + TB.RTOL * max(abs(u), abs(v)):
                continue
            setd |= (k not in x) or (k not in y)
            mv = max(mv, abs(u - v) / max(abs(u), abs(v), 1e-12))
    return dict(set=setd, rel=mv, abs=ab)


def permute(tab, perm):
    tab = copy.deepcopy(tab)
    n = tab.n
    for k, v in list(vars(tab).items()):
        if isinstance(v, np.ndarray) and v.ndim >= 1 and v.shape[0] == n:
            setattr(tab, k, v[perm])
        elif isinstance(v, (list, tuple)) and len(v) == n and k not in ('names',):
            setattr(tab, k, type(v)(v[i] for i in perm))
    return tab


def solve(inp, params, seed, extra, tol=None, face=None, dual=None):
    keep = (SV.LEX_TOL, SV.LEX_RTOL, SV.LEX_ACCEPT, LPM.DEFAULT_OPTIONS['dual_feasibility_tolerance'])
    if tol is not None:
        SV.LEX_TOL = tol
    if face == 'sixth':
        SV.LEX_TOL, SV.LEX_RTOL, SV.LEX_ACCEPT = 1e-7, 0.0, 1e9
        LPM.DEFAULT_OPTIONS['dual_feasibility_tolerance'] = 1e-9
    if dual is not None:
        LPM.DEFAULT_OPTIONS['dual_feasibility_tolerance'] = dual
    try:
        pl, dt, z, base = TB._solve(inp, params, seed, extra)
    finally:
        SV.LEX_TOL, SV.LEX_RTOL, SV.LEX_ACCEPT, LPM.DEFAULT_OPTIONS['dual_feasibility_tolerance'] = keep
        LPM.DEFAULT_OPTIONS['random_seed'] = 0
    return pl, dt, z, base


def digest(k):
    h = hashlib.sha1()
    for d in k:
        for kk in sorted(d):
            h.update(repr((kk, round(d[kk], 6))).encode())
    return h.hexdigest()[:16]


for i, d in enumerate(data):
    inp, params = d['inp'], d['params']
    rec = dict(s=d['s'], r=d['r'], t=d['t'], status=d['status'])
    try:
        assert np.array_equal(np.asarray(inp.cand.row), np.arange(inp.cand.n))
        pl0, dt0, z0, base = solve(inp, params, 0, {})
        k0 = key_of(pl0)
        rec.update(digest=digest(k0), status_cold=pl0.status, lex=pl0.diagnostics.get('lex'))
        if mode == 'hash':
            out.write(json.dumps(rec, default=str) + '\n'); out.flush()
            continue
        rec['t_lex'] = dt0
        nl, dtn, zn, _ = solve(inp, params, 0, {'tiebreak_lex': False})
        kn = key_of(nl)
        rec.update(z_lex=z0, z_nolex=zn, t_nolex=dtn, given_bp=1e4 * (z0 - zn) / base, base=base,
                   lex_vs_nolex=maxdiff(k0, kn))
        var = {}
        for sd in (7, 13, 99):
            var[f'seed{sd}'] = maxdiff(k0, key_of(solve(inp, params, sd, {})[0]))
        for ps in (1, 2):
            var[f'pert{ps}'] = maxdiff(k0, key_of(solve(TB._perturb(inp, 1e-12, ps), params, 0, {})[0]))
        rng = np.random.default_rng(5)
        pc = rng.permutation(inp.cand.n)
        ic = replace(inp, cand=permute(inp.cand, pc))
        try:
            var['shuffle_cand'] = maxdiff(k0, key_of(solve(ic, params, 0, {})[0], ic.cand))
        except Exception as e:
            var['shuffle_cand'] = f'error {type(e).__name__}: {e}'[:200]
        if inp.held is not None and inp.held.n:
            ph = rng.permutation(inp.held.n)
            ih = replace(inp, held=permute(inp.held, ph))
            try:
                var['shuffle_held'] = maxdiff(k0, key_of(solve(ih, params, 0, {})[0]))
            except Exception as e:
                var['shuffle_held'] = f'error {type(e).__name__}: {e}'[:200]
        rec['lex_var'] = var
        nv = {}
        for sd in (7, 13):
            nv[f'seed{sd}'] = maxdiff(kn, key_of(solve(inp, params, sd, {'tiebreak_lex': False})[0]))
        nv['pert1'] = maxdiff(kn, key_of(solve(TB._perturb(inp, 1e-12, 1), params, 0, {'tiebreak_lex': False})[0]))
        rec['nolex_var'] = nv
        # the sixth check's face (absolute 1e-7, no accept, dual 1e-9)
        p6, dt6, z6, _ = solve(inp, params, 0, {}, face='sixth')
        rec['sixth'] = dict(diff=maxdiff(k0, key_of(p6)), dz_bp=1e4 * (z6 - z0) / base, t=dt6)
        # dual 1e-9 with this face; nolex at dual 1e-9 (sixth tolerance) and its stability
        p9, dt9, z9, _ = solve(inp, params, 0, {}, dual=1e-9)
        rec['dual9'] = dict(diff=maxdiff(k0, key_of(p9)), t=dt9, status=p9.status)
        n9, dtn9, zn9, _ = solve(inp, params, 0, {'tiebreak_lex': False}, dual=1e-9)
        kn9 = key_of(n9)
        rec['nolex9'] = dict(t=dtn9, vs_nolex=maxdiff(kn, kn9))
        rec['nolex9_var'] = {f'seed{sd}': maxdiff(kn9, key_of(solve(inp, params, sd, {'tiebreak_lex': False}, dual=1e-9)[0])) for sd in (7, 13)}
        rec['nolex9_var']['pert1'] = maxdiff(kn9, key_of(solve(TB._perturb(inp, 1e-12, 1), params, 0, {'tiebreak_lex': False}, dual=1e-9)[0]))
        nv['seed99'] = maxdiff(kn, key_of(solve(inp, params, 99, {'tiebreak_lex': False})[0]))
        nv['pert2'] = maxdiff(kn, key_of(solve(TB._perturb(inp, 1e-12, 2), params, 0, {'tiebreak_lex': False})[0]))
        rec['presolve_retry'] = pl0.diagnostics.get('presolve_retry')
        sol0 = pl0.diagnostics.get('_model')
        rec['status_detail'] = pl0.status
        mp = d['plan']
        km = ({int(r): float(u) for r, u in zip(mp['buy_rows'], mp['buy_units']) if abs(u) > TB.DUST},
              {(int(c), int(r)): float(u) for c, r, u in zip(mp['sell_cohort'], mp['sell_row'], mp['sell_units'])
               if abs(u) > TB.DUST},
              {(int(a), int(b_)): float(u) for a, b_, u in zip(mp['fx_from'], mp['fx_to'], mp['fx_amount'])
               if abs(u) > TB.DUST})
        rec['model_vs_cold'] = maxdiff(k0, km)
        rec['model_status'] = d['status']
        rec['model_lex'] = d['lex']; rec['model_presolve_retry'] = d.get('presolve_retry')
        rec['relaxed_clip'] = d['relaxed_clip']
    except Exception as e:
        import traceback
        rec['error'] = traceback.format_exc()[-800:]
    out.write(json.dumps(rec, default=str) + '\n'); out.flush()
    print(i, rec['s'], rec['r'], rec['t'], rec.get('status'), rec.get('given_bp'), flush=True)
