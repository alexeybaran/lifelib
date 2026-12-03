"""m1, constructed problems on the 62db253 face (2e-10 + 1e-6 |c_j|, accept 1e-9 |z|, HiGHS dual tol 1e-10).

(A) pair + background: min K y + c1 x1 + c2 x2, y = 1, x1 + x2 >= 1, x <= 1, c2 = c1 + c0 d; the
    keys prefer x2 (the dearer when d > 0).  c1 = c0 + carry (carry < 0: the mandate's column cost
    is bid-offer - 0.2 carry, so |c_j| is set by the carry, not by the bid-offer).  Overridden =
    x2 = 1 with d > 0.  Seeds 0/7/13/99 and two 1e-12 perturbations of every cost.
(B) a rejected pass loses every tie: a 20-column exact tie (the author's test shape) plus a pair
    whose difference is inside the face but beyond the accept test: is the plan seed-dependent?
(C) z ~ 0 (background K = -(c0 + ...)): the accept test is relative to |z|."""
import sys, json, itertools
sys.path.insert(0, '/home/user/alm_build/review-core1-adv/devnotes/alm/core')
import almcore_path; almcore_path.setup()
import numpy as np
from almcore.mandate import Model, Index, A, lp as L
from almcore.mandate import solve as SV
print('LEX_TOL', SV.LEX_TOL, 'LEX_RTOL', SV.LEX_RTOL, 'LEX_ACCEPT', SV.LEX_ACCEPT, 'opts', L.DEFAULT_OPTIONS)
RUNS = ((0, 0), (7, 0), (13, 0), (99, 0), (0, 1), (0, 2))


def pair(c1, c2, K, seed, pert):
    c = np.array([c1, c2, K])
    if pert:
        c = c * (1 + 1e-12 * np.random.default_rng(pert).standard_normal(3))
    L.DEFAULT_OPTIONS['random_seed'] = seed
    try:
        m = Model('t')
        x = m.var('x', Index('x', 3, attrs=dict(c=c, w=np.array([1.0, 1.0, 0.0]), y=np.array([0.0, 0.0, 1.0]))))
        m.subject_to('need', (A.w * x).sum() >= 1.0)
        m.subject_to('need_hi', (A.w * x).sum() <= 1.0)
        m.subject_to('cap', x <= 1.0)
        m.subject_to('fix', (A.y * x).sum() >= 1.0)
        m.minimize(cost=(A.c * x).sum())
        m.lexkey(x, np.array([1.9, 1.1, 1.5]))
        sol = m.solve()
        v = np.asarray(sol[x])
        return tuple(np.round(v[:2], 9)), sol.diagnostics.get('lex', {})
    finally:
        L.DEFAULT_OPTIONS['random_seed'] = 0


print('\n(A) pair + background')
print('c0      carry    K/|c1|   d        abs_diff  plans(x1,x2)                      overridden  lex.how/rejected')
resA = []
for c0 in (1e-3, 1e-1, 10.0):
    for carry_f in (0.0, -40.0):                     # carry 40x the bid-offer, the sign of the objective's carry term
        for Kr in (0.0, 1e3, 1e6):
            for d in (0.0, 1e-9, 1e-8, 1e-7, 3e-7, 1e-6, 3e-6, 1e-5, 3e-5, 1e-4):
                c1 = c0 * (1 + carry_f)
                c2 = c1 + c0 * d
                K = -Kr * abs(c1) if carry_f else Kr * abs(c1)     # with carry: the book's carry, negative
                plans, hows = set(), set()
                for sd, pr in RUNS:
                    pl, lx = pair(c1, c2, K, sd, pr)
                    plans.add(pl)
                    hows.add((lx.get('how'), bool(lx.get('rejected')), bool(lx.get('retry_of'))))
                ov = d > 0 and any(p[1] == 1.0 for p in plans)
                resA.append(dict(c0=c0, carry=carry_f, Kr=Kr, d=d, plans=sorted(plans), overridden=ov, hows=sorted(map(str, hows))))
                print(f'{c0:7.0e} {carry_f:6.0f} {Kr:8.0e} {d:8.0e} {c0*d:9.1e}  {str(sorted(plans)):32s}  {"OVERRIDE" if ov else "":9s} {sorted(hows)}')
json.dump(resA, open('/home/user/alm_build/rev9-scratch/t_face9_A.json', 'w'))

# boundary scan, no background, c0 = 1e-3 and 1e-4: where does the plan become seed-dependent?
print('\n(A2) fine boundary scan, no background and K/|c1| = 1e6: differences c0 d from 5e-11 to 1e-8 (absolute)')
for c0 in (1e-4, 1e-3, 1e-2):
    for Kr in (0.0, 1e6):
        row = []
        for ad in (5e-11, 1e-10, 1.5e-10, 2e-10, 3e-10, 5e-10, 1e-9, 2e-9, 5e-9, 1e-8, 2e-8, 5e-8, 1e-7):
            d = ad / c0
            plans = set()
            for sd, pr in RUNS:
                plans.add(pair(c0, c0 * (1 + d), Kr * c0, sd, pr)[0])
            tag = 'x1' if plans == {(1.0, 0.0)} else ('x2' if plans == {(0.0, 1.0)} else 'BOTH')
            row.append(f'{ad:.0e}:{tag}')
        print(f'c0={c0:.0e} K/c0={Kr:.0e}: ' + ' '.join(row))

print('\n(B) a 20-column exact tie + one pair inside the face but beyond the accept test')
n = 20
rng = np.random.default_rng(3)
keys20 = 1.0 + rng.random(n)


def combo(dpair, Kr, seed, pert, tie_noise=0.0):
    c0 = 1e-3
    c20 = c0 * (1 + tie_noise * rng.standard_normal(n)) if tie_noise else np.full(n, c0)
    cp = np.array([c0, c0 * (1 + dpair)])
    c = np.concatenate([c20, cp, [Kr * c0]])
    if pert:
        c = c * (1 + 1e-12 * np.random.default_rng(pert).standard_normal(len(c)))
    w20 = np.r_[np.ones(n), 0, 0, 0]; wp = np.r_[np.zeros(n), 1, 1, 0]; wy = np.r_[np.zeros(n + 2), 1]
    cap = np.r_[np.full(n, 0.3), 1, 1, 1]
    L.DEFAULT_OPTIONS['random_seed'] = seed
    try:
        m = Model('t')
        x = m.var('x', Index('x', n + 3, attrs=dict(c=c, a=w20, b=wp, y=wy, icap=1.0 / cap)))
        m.subject_to('need20', (A.a * x).sum() >= 1.0)
        m.subject_to('needp', (A.b * x).sum() >= 1.0)
        m.subject_to('fix', (A.y * x).sum() >= 1.0)
        m.subject_to('cap', (A.icap * x) <= 1.0)
        m.minimize(cost=(A.c * x).sum())
        m.lexkey(x, np.r_[keys20, 1.9, 1.1, 1.5])
        sol = m.solve()
        v = np.asarray(sol[x])
        return tuple(np.round(v[:n + 2], 9)), sol.diagnostics.get('lex', {})
    finally:
        L.DEFAULT_OPTIONS['random_seed'] = 0


for Kr in (0.0, 1e2, 1e4):
    for dp in (0.0, 1e-8, 1e-7, 1e-6):
        plans, hows = set(), set()
        for sd, pr in RUNS:
            pl, lx = combo(dp, Kr, sd, pr)
            plans.add(pl)
            hows.add((lx.get('how'), bool(lx.get('rejected')), lx.get('objective_change')))
        print(f'K/c0={Kr:6.0e} pair d={dp:6.0e}: distinct plans {len(plans)}; pair picks {sorted({p[n:] for p in plans})}; '
              f'20-tie supports {sorted({tuple(np.nonzero(np.array(p[:n]) > 1e-9)[0]) for p in plans})}; lex {sorted(map(str, hows))[:3]}')

print('\n(C) z ~ 0: background K = -(c1 + c2)/2 ... (objective near zero), exact tie d = 0 and d = 1e-12')
for c0 in (1e-3, 1.0):
    for zfrac in (1.0, 1e-3, 1e-6, 0.0):
        for d in (0.0, 1e-12, 1e-10):
            plans, hows = set(), set()
            K = -c0 * (1 - zfrac)                     # z = c0 + K = zfrac c0
            for sd, pr in RUNS:
                pl, lx = pair(c0, c0 * (1 + d), K, sd, pr)
                plans.add(pl)
                hows.add((lx.get('how'), bool(lx.get('rejected')), bool(lx.get('retry_of'))))
            print(f'c0={c0:.0e} z/c0={zfrac:.0e} d={d:.0e}: plans {sorted(plans)} lex {sorted(map(str, hows))}')
