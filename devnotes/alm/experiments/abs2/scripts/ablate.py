"""Cost attribution of the fused inner loop by ablation, and trials of exact optimisations.

usage: python scripts/ablate.py build        compile the variants into BUILD/ablate<tag>
       python scripts/ablate.py run [--repeats 15] [--v 0] [--n 10000]
Every variant is fused.project_std written in Cython with one change; ``base`` has the same
helpers inlined locally (the shipped kernel cimports them from loanlib.behaviour / engine, which
Cython calls through function pointers). Variants marked exact must give the shipped result bit
for bit (checked); ablations (removing work) are for attribution only. One process, variants
alternating, min of repeats; run pinned (taskset -c 0). Prints JSON lines: ns per
loan-month-view and the difference to ``base``.
"""
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
import env  # noqa: E402

OUT = env.BUILD / f'ablate{env.TAG}'

TEMPLATE = r'''
# cython: boundscheck=False, wraparound=False, cdivision=True, initializedcheck=False, language_level=3
from libc.math cimport exp, expm1, log1p

cdef double tlog[20001]
cdef double tmon[95002]

def init_tables(double refi_mid, double refi_slope):
    cdef Py_ssize_t j
    for j in range(20001):
        tlog[j] = 1.0 / (1.0 + exp(-((j * 1.0e-5 - 0.1) - refi_mid) / refi_slope))
    for j in range(95002):
        tmon[j] = -expm1(log1p(-(j * 1.0e-5 if j * 1.0e-5 < 0.95 else 0.95)) / 12.0)

cdef inline double monthly(double annual) noexcept nogil:
    return -expm1(log1p(-annual) / 12.0)

cdef inline double std_cpr(long long a, double inc, double bfac, double turnover, double ramp,
                           double refi_max, double refi_mid, double refi_slope,
                           double cpr_cap) noexcept nogil:
    cdef double seas = a / ramp
    cdef double cpr
    if seas > 1.0:
        seas = 1.0
    cpr = turnover * seas + refi_max / (1.0 + exp(-(inc - refi_mid) / refi_slope)) * bfac
    if cpr > cpr_cap:
        cpr = cpr_cap
    return cpr

cdef inline double sched_frac(double rate, long long n_rem, long long a, long long io) noexcept nogil:
    cdef double r
    if a <= io:
        return 0.0
    if n_rem == 1:
        return 1.0
    r = rate / 12.0
    if r == 0.0:
        return 1.0 / n_rem
    return r / expm1(n_rem * log1p(r))

cdef inline double note_rate(long long kind, double cpn0, double margin, long long rfreq,
                             double floor_, double cap, long long a_prev, double idx_prev,
                             double prev) noexcept nogil:
    cdef double r
    if kind == 1:
        if a_prev % rfreq == 0:
            r = idx_prev + margin
            if r < floor_:
                r = floor_
            if r > cap:
                r = cap
            return r
        return prev
    return cpn0

cdef inline double std_hazard(double fico, double ltv, double cdr_base, double fico_ref,
                              double fico_scale, double ltv_ref) noexcept nogil:
    cdef double x = ltv / ltv_ref
    return cdr_base * exp(-(fico - fico_ref) / fico_scale) * x * x

cdef inline double std_cdr(long long a, double hazard, long long io, double age_peak,
                           double age_decline, double age_span, double age_floor,
                           double io_shock, double io_shock_m, double cdr_cap) noexcept nogil:
    cdef double f, cdr
    if a < age_peak:
        f = a / age_peak
    else:
        f = 1.0 - age_decline * (a - age_peak) / age_span
        if f < age_floor:
            f = age_floor
    if io > 0 and io < a and a <= io + io_shock_m:
        f = f * io_shock
    cdr = hazard * f
    if cdr > cdr_cap:
        cdr = cdr_cap
    return cdr

cdef inline double std_sev(double ltv, double sev_a, double sev_b, double sev_pivot,
                           double sev_min, double sev_max) noexcept nogil:
    cdef double s = sev_a + sev_b * (ltv - sev_pivot)
    if s < sev_min:
        return sev_min
    if s > sev_max:
        return sev_max
    return s

cpdef double run(long long[::1] kind, double[::1] cpn0, double[::1] margin, long long[::1] rfreq,
               double[::1] floor_, double[::1] cap, long long[::1] term, long long[::1] age0,
               long long[::1] io, double[::1] sfee, double[::1] fico, double[::1] ltv,
               long long v0, double[::1] bal0, double[::1] rate0, double[::1] cum0,
               double[:, ::1] pend0, double[:, ::1] mr, double[:, ::1] idx, double[::1] cp,
               double[::1] cd, double[::1] cs, int lag, double[:, :, ::1] rows) noexcept:
    """rows [nv, 7, nw] (layout ROWS_LAYOUT_DOC). Returns a checksum."""
    cdef Py_ssize_t n = kind.shape[0], nv = idx.shape[0], nw = idx.shape[1]
    cdef Py_ssize_t i, k, j, w, last, wend, a_prev, slot
    cdef double b, rate, cum, inc, sv, hz, d, perf, sched, prep, dl, frac, s, bfac, cum_b, sink = 0.0
    cdef double r_e = -1.0, E = 0.0, rm, lg, u
    cdef double dbuf[24]
    cdef double mbuf[512]
    cdef double fbuf[512]
    cdef double turnover = cp[0], ramp = cp[1], refi_max = cp[2], refi_mid = cp[3]
    cdef double refi_slope = cp[4], burn = cp[5], cpr_cap = cp[6]
    with nogil:
        for i in range(n):
            last = v0 + lag
            if term[i] - age0[i] + lag > last:
                last = term[i] - age0[i] + lag
            if last > nw - 1:
                last = nw - 1
            sv = std_sev(ltv[i], cs[0], cs[1], cs[2], cs[3], cs[4])
            hz = std_hazard(fico[i], ltv[i], cd[0], cd[1], cd[2], cd[3])
            wend = term[i] - age0[i]
            if wend > nw - 1:
                wend = nw - 1
            w = v0 + 1
            while w <= wend:
                mbuf[w] = monthly(std_cdr(age0[i] + w, hz, io[i], cd[4], cd[5], cd[6], cd[7],
                                          cd[8], cd[9], cd[10]))
                w += 1
            HOIST_FRAC
            for k in range(nv):
                b = bal0[i]
                rate = rate0[i]
                cum = cum0[i]
                cum_b = -1.0
                bfac = 0.0
                r_e = -1.0
                for j in range(lag):
                    dbuf[(v0 + 1 + j) % lag] = pend0[i, j]
                slot = (v0 + 1) % lag
                ROW_BL0
                w = v0 + 1
                while w <= last:
                    a_prev = age0[i] + w - 1
                    rate = note_rate(kind[i], cpn0[i], margin[i], rfreq[i], floor_[i], cap[i],
                                     a_prev, idx[k, w - 1], rate)
                    d = 0.0
                    if a_prev < term[i]:
                        inc = rate - mr[k, w - 1]
                        if b > 0.0:
                            BFAC
                            SMM
                            FRAC
                            d = b * mbuf[w]
                            perf = b - d
                            sched = perf * frac
                            prep = (perf - sched) * s
                            b = perf - sched - prep
                            ROWS_A
                        if inc > 0.0:
                            cum = cum + inc / 12.0
                    else:
                        b = 0.0
                    LAGBUF
                    ROWS_B
                    w += 1
    return sink
'''

TEMPLATE_MV = TEMPLATE.split('cpdef double run(')[0] + r"""
cpdef double run(long long[::1] kind, double[::1] cpn0, double[::1] margin, long long[::1] rfreq,
               double[::1] floor_, double[::1] cap, long long[::1] term, long long[::1] age0,
               long long[::1] io, double[::1] sfee, double[::1] fico, double[::1] ltv,
               long long v0, double[::1] bal0, double[::1] rate0, double[::1] cum0,
               double[:, ::1] pend0, double[:, ::1] mr, double[:, ::1] idx, double[::1] cp,
               double[::1] cd, double[::1] cs, int lag, double[:, :, ::1] rows) noexcept:
    cdef Py_ssize_t n = kind.shape[0], nv = idx.shape[0], nw = idx.shape[1]
    cdef Py_ssize_t i, k, j, w, last, wend, a_prev, slot
    cdef double sv, hz, d, perf, sched, prep, dl, frac, s, rm, mdr_w, frac_w, sink = 0.0
    cdef double bb[8]
    cdef double rr[8]
    cdef double cc[8]
    cdef double cb[8]
    cdef double bf[8]
    cdef double re[8]
    cdef double EE[8]
    cdef double dbuf[8][24]
    cdef double mbuf[512]
    cdef double turnover = cp[0], ramp = cp[1], refi_max = cp[2], refi_mid = cp[3]
    cdef double refi_slope = cp[4], burn = cp[5], cpr_cap = cp[6], inc, rate
    cdef bint fixed, alive
    with nogil:
        for i in range(n):
            last = v0 + lag
            if term[i] - age0[i] + lag > last:
                last = term[i] - age0[i] + lag
            if last > nw - 1:
                last = nw - 1
            sv = std_sev(ltv[i], cs[0], cs[1], cs[2], cs[3], cs[4])
            hz = std_hazard(fico[i], ltv[i], cd[0], cd[1], cd[2], cd[3])
            wend = term[i] - age0[i]
            if wend > nw - 1:
                wend = nw - 1
            w = v0 + 1
            while w <= wend:
                mbuf[w] = monthly(std_cdr(age0[i] + w, hz, io[i], cd[4], cd[5], cd[6], cd[7],
                                          cd[8], cd[9], cd[10]))
                w += 1
            fixed = kind[i] == 0
            for k in range(nv):
                bb[k] = bal0[i]
                rr[k] = rate0[i]
                cc[k] = cum0[i]
                cb[k] = -1.0
                bf[k] = 0.0
                re[k] = -1.0
                for j in range(lag):
                    dbuf[k][(v0 + 1 + j) % lag] = pend0[i, j]
                rows[k, v0, 4] += bb[k]
            slot = (v0 + 1) % lag
            w = v0 + 1
            while w <= last:
                a_prev = age0[i] + w - 1
                alive = a_prev < term[i]
                frac_w = 0.0
                if alive and fixed:
                    frac_w = sched_frac(cpn0[i], term[i] - a_prev, a_prev + 1, io[i])
                mdr_w = mbuf[w] if alive else 0.0
                for k in range(nv):
                    rate = note_rate(kind[i], cpn0[i], margin[i], rfreq[i], floor_[i], cap[i],
                                     a_prev, idx[k, w - 1], rr[k])
                    rr[k] = rate
                    d = 0.0
                    if alive:
                        inc = rate - mr[k, w - 1]
                        if bb[k] > 0.0:
                            if cc[k] != cb[k]:
                                bf[k] = exp(-cc[k] / burn)
                                cb[k] = cc[k]
                            s = monthly(std_cpr(a_prev + 1, inc, bf[k], turnover, ramp, refi_max,
                                                refi_mid, refi_slope, cpr_cap))
                            if fixed:
                                frac = frac_w
                            elif a_prev + 1 <= io[i]:
                                frac = 0.0
                            elif term[i] - a_prev == 1:
                                frac = 1.0
                            else:
                                rm = rate / 12.0
                                if rate != re[k]:
                                    EE[k] = expm1((term[i] - a_prev) * log1p(rm))
                                    re[k] = rate
                                else:
                                    EE[k] = (EE[k] - rm) / (1.0 + rm)
                                frac = rm / EE[k]
                            d = bb[k] * mdr_w
                            perf = bb[k] - d
                            sched = perf * frac
                            prep = (perf - sched) * s
                            bb[k] = perf - sched - prep
                            rows[k, w, 0] += perf * rate / 12.0 - perf * sfee[i] / 12.0
                            rows[k, w, 1] += sched
                            rows[k, w, 2] += prep
                            rows[k, w, 6] += d
                        if inc > 0.0:
                            cc[k] = cc[k] + inc / 12.0
                    else:
                        bb[k] = 0.0
                    dl = dbuf[k][slot]
                    dbuf[k][slot] = d
                    rows[k, w, 3] += dl * (1.0 - sv)
                    rows[k, w, 5] += dl * sv
                    rows[k, w, 4] += bb[k]
                slot += 1
                if slot == lag:
                    slot = 0
                w += 1
    return sink
"""

BASE = {
    'HOIST_FRAC': 'pass',
    'ROW_BL0': 'rows[k, 4, v0] += b',
    'BFAC': 'bfac = exp(-cum / burn)',
    'SMM': 's = monthly(std_cpr(a_prev + 1, inc, bfac, turnover, ramp, refi_max, refi_mid, refi_slope, cpr_cap))',
    'FRAC': 'frac = sched_frac(rate, term[i] - a_prev, a_prev + 1, io[i])',
    'ROWS_A': ('rows[k, 0, w] += perf * rate / 12.0 - perf * sfee[i] / 12.0\n'
               '                            rows[k, 1, w] += sched\n'
               '                            rows[k, 2, w] += prep\n'
               '                            rows[k, 6, w] += d'),
    'LAGBUF': 'dl = dbuf[w % lag]\n                    dbuf[w % lag] = d',
    'ROWS_B': ('rows[k, 3, w] += dl * (1.0 - sv)\n'
               '                    rows[k, 5, w] += dl * sv\n'
               '                    rows[k, 4, w] += b'),
    'ROWS_LAYOUT_DOC': '[nv, 7, nw]',
}
LOCAL_ROWS = {   # rows [nv, nw, 7]: one month's seven sums in one cache line
    'ROW_BL0': 'rows[k, v0, 4] += b',
    'ROWS_A': ('rows[k, w, 0] += perf * rate / 12.0 - perf * sfee[i] / 12.0\n'
               '                            rows[k, w, 1] += sched\n'
               '                            rows[k, w, 2] += prep\n'
               '                            rows[k, w, 6] += d'),
    'ROWS_B': ('rows[k, w, 3] += dl * (1.0 - sv)\n'
               '                    rows[k, w, 5] += dl * sv\n'
               '                    rows[k, w, 4] += b'),
    'ROWS_LAYOUT_DOC': '[nv, nw, 7]',
}
HOIST = {   # a fixed loan's scheduled share does not depend on the view: once per loan-month
    'HOIST_FRAC': ('if kind[i] == 0:\n'
                   '                w = v0 + 1\n'
                   '                while w <= wend:\n'
                   '                    fbuf[w] = sched_frac(cpn0[i], term[i] - (age0[i] + w - 1), age0[i] + w, io[i])\n'
                   '                    w += 1'),
    'FRAC': ('if kind[i] == 0:\n'
             '                                frac = fbuf[w]\n'
             '                            else:\n'
             '                                frac = sched_frac(rate, term[i] - a_prev, a_prev + 1, io[i])'),
}
RING = {
    'LAGBUF': ('dl = dbuf[slot]\n                    dbuf[slot] = d\n'
               '                    slot += 1\n                    if slot == lag:\n                        slot = 0'),
}
CUMCACHE = {   # exp(-cum / burn) only when cum has changed (it is constant while inc <= 0)
    'BFAC': 'if cum != cum_b:\n                                bfac = exp(-cum / burn)\n                                cum_b = cum',
}
VARIANTS = {
    'base': {},
    'no_cpr': {'SMM': 's = 0.004', 'BFAC': 'pass'},
    'no_monthly': {'SMM': 's = std_cpr(a_prev + 1, inc, bfac, turnover, ramp, refi_max, refi_mid, refi_slope, cpr_cap) / 12.0'},
    'no_frac': {'FRAC': 'frac = 0.003'},
    'no_noterate': {},       # filled below: rate fixed at cpn0 (ARMs too)
    'no_rows': {'ROW_BL0': 'sink += b', 'ROWS_A': 'sink += prep', 'ROWS_B': 'sink += dl + b'},
    'no_lagbuf': {'LAGBUF': 'dl = d'},
    'rows_local': LOCAL_ROWS,
    'frac_hoist': HOIST,
    'ring': RING,
    'cum_cache': CUMCACHE,
    'all_exact': {**LOCAL_ROWS, **HOIST, **RING, **CUMCACHE},
}
ARM_RECUR = {   # floating loans: E = (1+r)^n - 1 by recurrence while the note rate is unchanged
    'FRAC': ('if kind[i] == 0:\n'
             '                                frac = fbuf[w]\n'
             '                            elif a_prev + 1 <= io[i]:\n'
             '                                frac = 0.0\n'
             '                            elif term[i] - a_prev == 1:\n'
             '                                frac = 1.0\n'
             '                            else:\n'
             '                                rm = rate / 12.0\n'
             '                                if rate != r_e:\n'
             '                                    E = expm1((term[i] - a_prev) * log1p(rm))\n'
             '                                    r_e = rate\n'
             '                                else:\n'
             '                                    E = (E - rm) / (1.0 + rm)\n'
             '                                frac = rm / E'),
}
TAB = {   # tabulated logistic of the incentive and annual->monthly conversion (linear interpolation)
    'SMM': ('u = (inc + 0.1) * 1.0e5\n'
            '                            if u < 0.0:\n'
            '                                u = 0.0\n'
            '                            if u > 19999.0:\n'
            '                                u = 19999.0\n'
            '                            j = <Py_ssize_t>u\n'
            '                            lg = tlog[j] + (u - j) * (tlog[j + 1] - tlog[j])\n'
            '                            s = turnover * (1.0 if (a_prev + 1) / ramp > 1.0 else (a_prev + 1) / ramp) + refi_max * lg * bfac\n'
            '                            if s > cpr_cap:\n'
            '                                s = cpr_cap\n'
            '                            u = s * 1.0e5\n'
            '                            j = <Py_ssize_t>u\n'
            '                            s = tmon[j] + (u - j) * (tmon[j + 1] - tmon[j])'),
}
VARIANTS['arm_recur'] = {**LOCAL_ROWS, **HOIST, **RING, **CUMCACHE, **ARM_RECUR}
VARIANTS['approx_monthly_rate'] = {**LOCAL_ROWS, **HOIST, **RING, **CUMCACHE,
    'SMM': 's = std_cpr(a_prev + 1, inc, bfac, turnover, ramp, refi_max, refi_mid, refi_slope, cpr_cap) / 12.0'}
VARIANTS['months_views'] = {}
VARIANTS['approx_tables'] = {**LOCAL_ROWS, **HOIST, **RING, **CUMCACHE, **TAB}
EXACT = ('base', 'rows_local', 'frac_hoist', 'ring', 'cum_cache', 'all_exact')


def source(name):
    if name == 'months_views':
        return TEMPLATE_MV
    t = TEMPLATE
    sub = dict(BASE, **VARIANTS[name])
    if name == 'no_noterate':
        t = t.replace('''rate = note_rate(kind[i], cpn0[i], margin[i], rfreq[i], floor_[i], cap[i],
                                     a_prev, idx[k, w - 1], rate)''', 'rate = cpn0[i]')
    for key, val in sub.items():
        t = t.replace(key, val)
    return t


FLOOR = r'''
# cython: boundscheck=False, wraparound=False, cdivision=True, language_level=3
from libc.math cimport exp, expm1, log1p
cpdef double floor(double[::1] x, int what) noexcept:
    """Cost of the transcendental calls alone over x (one per element)."""
    cdef Py_ssize_t i
    cdef double s = 0.0
    with nogil:
        if what == 0:
            for i in range(x.shape[0]):
                s += exp(-(x[i] - 0.0075) / 0.002)
        elif what == 1:
            for i in range(x.shape[0]):
                s += -expm1(log1p(-x[i]) / 12.0)
        else:
            for i in range(x.shape[0]):
                s += -expm1(log1p(-x[i] * 0.5) / 12.0) + exp(-(x[i] - 0.0075) / 0.002)
    return s
'''


def build():
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir(parents=True)
    for name in VARIANTS:
        (OUT / f'abl_{name}.pyx').write_text(source(name))
    (OUT / 'abl_floor.pyx').write_text(FLOOR)
    (OUT / 'abn_all_exact.pyx').write_text(source('all_exact'))
    (OUT / 'setup.py').write_text(
        "from setuptools import setup, Extension\nfrom Cython.Build import cythonize\n"
        "import glob\nexts = [Extension(f[:-4], [f], extra_compile_args=['-O3']) for f in glob.glob('abl_*.pyx')]\n"
        "exts += [Extension('abn_all_exact', ['abn_all_exact.pyx'], extra_compile_args=['-O3', '-march=native'])]\n"
        "setup(ext_modules=cythonize(exts, annotate=True, compiler_directives={'freethreading_compatible': True}))\n")
    subprocess.run([sys.executable, 'setup.py', 'build_ext', '--inplace'], cwd=OUT, check=True,
                   stdout=subprocess.DEVNULL)
    print('built', OUT)


def main_run(argv):
    import argparse
    import importlib
    ap = argparse.ArgumentParser()
    ap.add_argument('--repeats', type=int, default=15)
    ap.add_argument('--n', type=int, default=10000)
    ap.add_argument('--v', type=int, default=0)
    a = ap.parse_args(argv)
    env.use_lib(True)
    sys.path.insert(0, str(OUT))
    import numpy as np
    import market as M
    import params as P
    import pool as PL
    from loanlib import api, fused
    pool = PL.make_pool(a.n)
    T = api.tape_arrays(pool)
    lnp = M.curves(1)
    views = M.date_views(lnp, a.v)
    mrv, idxv = np.ascontiguousarray(views[:, 0]), np.ascontiguousarray(views[:, 1])
    cp = np.array([P.PREPAY[k] for k in P.PREPAY_ORDER])
    cd = np.array([P.DEFAULT[k] for k in P.DEFAULT_ORDER])
    cs = np.array([P.SEVERITY[k] for k in P.SEVERITY_ORDER])
    st = api.fresh_state(pool, P.LAG)
    assert a.v == 0, 'states at v > 0: use v = 0 (all loans fresh)'
    lm = int(np.minimum(T['term'] - T['age0'], P.N_MONTHS).sum())
    mods = {nm: importlib.import_module(f'abl_{nm}') for nm in VARIANTS}
    mods['native_all_exact'] = importlib.import_module('abn_all_exact')
    mods['approx_tables'].init_tables(cp[3], cp[4])
    args13 = [T[k] for k in ('kind', 'cpn0', 'margin', 'rfreq', 'floor', 'cap', 'term', 'age0',
                              'io', 'sfee', 'fico', 'ltv')]
    n = a.n
    v0s = np.zeros(n, np.int64)
    coh = np.zeros(n, np.int64)

    def shipped():
        rows = np.zeros((6, 1, P.NW, 7))       # the library's layout (since the optimisation)
        fused.project_std(*args13, v0s, coh, st['bal'], st['rate'], st['cum'], st['pend'], mrv,
                          idxv, cp, cd, cs, P.LAG, rows, np.zeros(0, np.int64),
                          np.zeros((n, 0, 8)), np.zeros((n, 0)), np.zeros(6, np.int64))
        return rows[:, 0].transpose(0, 2, 1)

    def variant(nm):
        local = nm not in ('base', 'no_cpr', 'no_monthly', 'no_frac', 'no_noterate', 'no_rows',
                           'no_lagbuf', 'frac_hoist', 'ring', 'cum_cache')
        rows = np.zeros((6, P.NW, 7)) if local else np.zeros((6, 7, P.NW))
        mods[nm].run(*args13, 0, st['bal'], st['rate'], st['cum'], st['pend'], mrv, idxv, cp, cd,
                     cs, P.LAG, rows)
        return rows.transpose(0, 2, 1) if local else rows

    ref = shipped()
    exact = {nm: bool(np.array_equal(variant(nm), ref)) for nm in EXACT + ('native_all_exact',)}
    err = {}
    for nm in ('arm_recur', 'months_views', 'approx_monthly_rate', 'approx_tables', 'native_all_exact'):
        x = variant(nm)
        err[nm] = float(max(np.abs(x[:, k] - ref[:, k]).max() / np.abs(ref[:, k]).max()
                            for k in range(7)))
    names = list(VARIANTS) + ['native_all_exact']
    cases = [('shipped', shipped)] + [(nm, (lambda nm=nm: variant(nm))) for nm in names]
    fl = importlib.import_module('abl_floor')
    xs = np.random.default_rng(0).uniform(0.0, 0.3, lm * 6)
    for wh, nm in ((0, 'floor_exp'), (1, 'floor_monthly'), (2, 'floor_exp_monthly')):
        cases.append((nm, (lambda wh=wh: fl.floor(xs, wh))))
    best = {c: float('inf') for c, _ in cases}
    for r in range(a.repeats + 1):
        for c, f in cases:
            t0 = time.perf_counter()
            f()
            dt = time.perf_counter() - t0
            if r:
                best[c] = min(best[c], dt)
    steps = lm * 6
    for c, _ in cases:
        print(json.dumps({'variant': c, 'wall_min': best[c], 'ns': 1e9 * best[c] / steps,
                          'delta_vs_base_ns': 1e9 * (best[c] - best['base']) / steps,
                          'exact': exact.get(c), 'rows_rel_err': err.get(c),
                          'loan_months': lm, 'views': 6,
                          'repeats': a.repeats, 'load': env.load()[0]}), flush=True)


if __name__ == '__main__':
    if sys.argv[1] == 'build':
        build()
    else:
        main_run(sys.argv[2:])
