"""The LP's tie-break, measured (sixth check): plans must not depend on noise below the solver's
tolerance -- HiGHS's pivoting path (its ``random_seed``), the last bit of an input, exported
against compiled.

  dump  MODEL_DIR PKG OUT RUN [RUN ...]
        every decision's ``DecisionInputs`` of the W1 runs (run in order, path 0), pickled
        to OUT/inputs_r{RUN}.pkl (outside the repository).
  sweep OUT VARIANT [VARIANT ...]
        each decision solved alone (the strategy's mandate, column pricing, cold): HiGHS seeds
        0, 7, 13 and two draws of every candidate / holding input column scaled by
        (1 + 1e-12 N(0, 1)); a plan differs when a position (beyond 1e-9 units) appears or goes
        or a unit moves by more than 1e-6 units + 1e-6 relative (the solver's primal
        tolerance).  The objective given up against the plan without the
        lexicographic pass (``tiebreak_lex=False``), in bp of the decision's base, and the time
        of the optimiser call.  VARIANT: 'lex' (the default: the pass), 'nolex', 'eps:1e-4'
        (the perturbation alone at that size), 'tol:1e-6' (the pass at that tolerance).
  sens  REL DIR [DIR ...]
        sensitivity (orchestrator, seventh check): every decision of the dumped runs in DIR,
        its plan against two draws of the book (candidate and holding columns) scaled by
        (1 + REL N(0, 1)): per run, the decisions whose plan jumps (a position appears or goes,
        or a unit moves by more than 1e-4 of the plan's largest), the change of the turnover
        share, the bid-offer and the objective (relative), at their largest; with each jump
        the objective's relative change (an LP's optimal value is continuous in its inputs,
        so a jump at an objective change of order REL is a choice among plans the objective
        cannot tell apart at that level).
  runs  MODEL_DIR PKG RUN [RUN ...]
        whole W1 runs (600 months) at HiGHS seeds 0, 7, 13: every month's plan (decision,
        reinvestment, funding) compared with seed 0's.

One JSON line per result on stdout."""
import copy
import json
import pickle
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent)]
import almcore_path  # noqa: E402
almcore_path.setup()

import numpy as np  # noqa: E402
import almcore.mandate.lp as LPM  # noqa: E402
import almcore.mandate.solve as SV  # noqa: E402
from almcore.mandate import xmandate  # noqa: E402
from almcore.portfoliolib import decision as dec, strategy as pfs  # noqa: E402

SEEDS = (0, 7, 13)


DUST = 1e-9         # units below this are not positions
ATOL, RTOL = 1e-6, 1e-6


def _plan_key(pl):
    b = {int(r): float(u) for r, u in zip(pl.buy_rows, pl.buy_units) if abs(u) > DUST}
    s = {(int(c), int(r)): float(u) for c, r, u in zip(pl.sell_cohort, pl.sell_row,
                                                        pl.sell_units) if abs(u) > DUST}
    return b, s


def _diff(a, b):
    """(positions differing beyond dust, the largest unit difference beyond the tolerance
    ``ATOL + RTOL x size``, relative)."""
    moved, setd = 0.0, False
    for x, y in zip(a, b):
        for k in set(x) | set(y):
            u, v = x.get(k, 0.0), y.get(k, 0.0)
            if abs(u - v) <= ATOL + RTOL * max(abs(u), abs(v)):
                continue
            setd |= (k not in x) or (k not in y)
            moved = max(moved, abs(u - v) / max(abs(u), abs(v), 1e-12))
    return setd, moved


def _same(a, b):
    sd, mv = _diff(a, b)
    return not sd and mv == 0.0


def _perturb(inp, rel, seed):
    rng = np.random.default_rng(seed)
    inp = copy.deepcopy(inp)
    for tab in (inp.cand, inp.held):
        if tab is None:
            continue
        for k in ('v', 'vcash', 'cost', 'cost_cash', 'cost_deriv', 'carry', 'kr', 'krd', 'dvd',
                  'wcf', 'lad', 'vccy'):
            if hasattr(tab, k):
                a = np.asarray(getattr(tab, k), float)
                setattr(tab, k, a * (1 + rel * rng.standard_normal(a.shape)))
    return inp


def _solve(inp, params, seed, extra):
    LPM.DEFAULT_OPTIONS['random_seed'] = seed
    p = dict(params)
    p.update(extra)
    sp = pfs.IMPLEMENTATIONS['mandate'](p)
    mand = sp.mandate(inp.settings.codes)
    t0 = time.perf_counter()
    pl = xmandate.decide(mand, *dec.to_mandate_objects(inp), pricing=p.get('pricing', 300),
                         keep=True)
    dt = time.perf_counter() - t0
    _, _, D, sol = pl.diagnostics['_model']
    return pl, dt, float(sum(sol.parts.values())), float(D.base)


def _variant(v):
    """'lex' | 'nolex' | 'eps:X' | 'tol:X' (the face's absolute part) | 'rtol:X' (its part
    relative to the column's cost) | 'acc:X' (the accept test, relative) | 'ftol:X' (HiGHS
    primal / dual feasibility tolerance), combined with commas: (extra strategy parameters,
    lex tolerance, ftol); 'rtol' / 'acc' are set on the module."""
    extra, tol, ftol = {}, None, None
    for part in v.split(','):
        if part == 'nolex':
            extra['tiebreak_lex'] = False
        elif part.startswith('eps:'):
            extra.update(tiebreak_lex=False, tiebreak_eps=float(part[4:]))
        elif part.startswith('tol:'):
            tol = float(part[4:])
        elif part.startswith('ftol:'):
            ftol = float(part[5:])
        elif part.startswith('rtol:'):
            SV.LEX_RTOL = float(part[5:])
        elif part.startswith('acc:'):
            SV.LEX_ACCEPT = float(part[4:])
    return extra, tol, ftol


def dump(folder, pkg, out, runs):
    from model import export
    m = export.load(folder, pkg)
    Path(out).mkdir(parents=True, exist_ok=True)
    for r in runs:
        R = m.Path[0].Run[r]
        data = {}
        for u in range(R.v0() + 1, R.last() + 1):
            R.trades(u)
            if R.is_decision(u) and R.decision(u)['plan'].method != 'rule':
                data[u] = dict(inp=R.Decision[u].inputs(), params=dict(R.strategy().params))
        pickle.dump(data, open(Path(out) / f'inputs_r{r}.pkl', 'wb'))
        print(json.dumps(dict(dump=r, decisions=len(data))), flush=True)


def sweep(out, variants):
    files = sorted(Path(out).glob('inputs_r*.pkl'))
    keep_r, keep_a = SV.LEX_RTOL, SV.LEX_ACCEPT
    for v in variants:
        SV.LEX_RTOL, SV.LEX_ACCEPT = keep_r, keep_a
        extra, tol, ftol = _variant(v)
        SV.LEX_TOL, keep_tol = (tol if tol is not None else SV.LEX_TOL), SV.LEX_TOL
        keep_opts = dict(LPM.DEFAULT_OPTIONS)
        if ftol is not None:
            LPM.DEFAULT_OPTIONS.update(primal_feasibility_tolerance=ftol,
                                       dual_feasibility_tolerance=ftol)
        n, unstable, loss, t_on, t_off, rejected, changed = 0, [], [], [], [], 0, 0
        for f in files:
            data = pickle.load(open(f, 'rb'))
            for t, d in sorted(data.items()):
                inp, params = d['inp'], d['params']
                ref, dt0, z0, base = _solve(inp, params, 0, {'tiebreak_lex': False})
                pl, dt, z, _ = _solve(inp, params, 0, extra)
                k = _plan_key(pl)
                lx = pl.diagnostics['_model'][3].diagnostics.get('lex', {})
                rejected += bool(lx.get('rejected'))
                changed += not _same(k, _plan_key(ref))
                n += 1
                t_on.append(dt)
                t_off.append(dt0)
                loss.append(1e4 * (z - z0) / base)
                bad = []
                for sd in SEEDS[1:]:
                    q = _solve(inp, params, sd, extra)[0]
                    if not _same(k, _plan_key(q)):
                        bad.append((f'seed {sd}',) + _diff(k, _plan_key(q)))
                for ps in (1, 2):
                    q = _solve(_perturb(inp, 1e-12, ps), params, 0, extra)[0]
                    if not _same(k, _plan_key(q)):
                        bad.append((f'perturbed {ps}',) + _diff(k, _plan_key(q)))
                if bad:
                    unstable.append((f.stem, t, bad))
        SV.LEX_TOL = keep_tol
        LPM.DEFAULT_OPTIONS.clear()
        LPM.DEFAULT_OPTIONS.update(keep_opts)
        print(json.dumps(dict(variant=v, decisions=n, plans_differing=len(unstable),
                              pass_rejected=rejected, plans_changed_by_pass=changed,
                              which=unstable, loss_bp_mean=float(np.mean(loss)),
                              loss_bp_max=float(np.max(loss)),
                              optimiser_s_mean=float(np.mean(t_on)),
                              optimiser_s_mean_without_pass=float(np.mean(t_off)))), flush=True)


def _jump(a, b):
    """Whether plan b jumped from a: a position (beyond dust) appears or goes, or a unit moves
    by more than 1e-4 of the plan's largest position."""
    big = max([abs(v) for x in a for v in x.values()] or [1.0])
    for x, y in zip(a, b):
        for k in set(x) | set(y):
            if (k in x) != (k in y):
                return True
            if abs(x[k] - y[k]) > 1e-4 * big:
                return True
    return False


def sens(rel, dirs):
    for dr in dirs:
        for f in sorted(Path(dr).glob('inputs_r*.pkl')):
            data = pickle.load(open(f, 'rb'))
            n, jumps, d_tv, d_bo, d_z = 0, [], [], [], []
            for t, d in sorted(data.items()):
                inp, params = d['inp'], d['params']
                pl, _, z, base = _solve(inp, params, 0, {})
                k = _plan_key(pl)
                tv0 = pl.diagnostics['turnover']
                n += 1
                for draw in (1, 2):
                    q, _, zq, _ = _solve(_perturb(inp, rel, draw), params, 0, {})
                    tv = q.diagnostics['turnover']
                    dt = abs(tv['turnover_share'] - tv0['turnover_share'])
                    db = abs(tv['bidoffer_bonds'] + tv['bidoffer_derivs']
                             - tv0['bidoffer_bonds'] - tv0['bidoffer_derivs'])
                    dz = abs(zq - z) / max(abs(z), 1e-12)
                    d_tv.append(dt)
                    d_bo.append(db)
                    d_z.append(dz)
                    if _jump(k, _plan_key(q)):
                        jumps.append(dict(t=t, draw=draw, turnover_share=tv0['turnover_share'],
                                          d_turnover_share=dt, d_bidoffer=db, d_objective_rel=dz))
            print(json.dumps(dict(rel=rel, run=f.stem, decisions=n,
                                  decisions_jumping=len({j['t'] for j in jumps}),
                                  d_turnover_share_max=float(np.max(d_tv)),
                                  d_turnover_share_mean=float(np.mean(d_tv)),
                                  d_bidoffer_max=float(np.max(d_bo)),
                                  d_objective_rel_max=float(np.max(d_z)), jumps=jumps)),
                  flush=True)


def runs(folder, pkg, rs):
    from model import export
    for r in rs:
        plans = {}
        for sd in SEEDS:
            LPM.DEFAULT_OPTIONS['random_seed'] = sd
            m = export.load(folder, pkg)
            R = m.Path[0].Run[r]
            out = {}
            for u in range(R.v0() + 1, R.last() + 1):
                R.trades(u)
                out[u] = _plan_key(R.plan(u))
            plans[sd] = out
            del m
        res = {}
        for sd in SEEDS[1:]:
            diff = [(u,) + _diff(plans[0][u], plans[sd][u]) for u in plans[0]
                    if not _same(plans[0][u], plans[sd][u])]
            res[f'seed {sd}'] = dict(months_differing=len(diff), first=diff[:3])
        print(json.dumps(dict(run=r, months=len(plans[0]), **res)), flush=True)


if __name__ == '__main__':
    cmd = sys.argv[1]
    if cmd == 'dump':
        dump(sys.argv[2], sys.argv[3], sys.argv[4], [int(a) for a in sys.argv[5:]])
    elif cmd == 'sweep':
        sweep(sys.argv[2], sys.argv[3:])
    elif cmd == 'sens':
        sens(float(sys.argv[2]), sys.argv[3:])
    elif cmd == 'runs':
        runs(sys.argv[2], sys.argv[3], [int(a) for a in sys.argv[4:]])
