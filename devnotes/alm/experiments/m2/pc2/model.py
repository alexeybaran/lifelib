"""PC2 + PC3 toy: a block of scalar liability Cells (model points x months), stepped month by month
by an asset-side host that hands in the credited rate of month t, which depends on the host's
own state at t-1.

Liab (per model point i, month t; scalar Cells):
  pol(i, t)   policies in force           pol(i, t-1) * (1 - qx(i, t-1) - lapse)
  av(i, t)    account value per policy    (av(i, t-1) + prem[i]) * (1 + cred(t))
  death, surr, premcf (i, t)              cash flows of month t
  net_cf(t)   sum over i of premcf - death - surr   (what the host reads)
  reserve(t)  sum over i of pol * av
  cred(t)     the credited rate of month t: in the block, the step input rates[t];
              in the whole model, A.cred(t) (the host's Cell, read directly)

Asset (host):
  cred(t)     0.8 * (y + 0.02 * tanh(asset(t-1) / a0 - 1)) / 12, floored at 0
  asset(t)    asset(t-1) * (1 + ret(t)) + liab_cf(t)
  liab_cf(t)  the block's net_cf(t): L.net_cf(t) (whole model) or
              blk.step(t, rates=cred(t))[0] (host with the block as a component)
"""
import math
import numpy as np
import modelx as mx

N_MP = 2000
T = 600


def make_inputs(n_mp=N_MP, T=T, seed=7):
    rng = np.random.default_rng(seed)
    return dict(
        n_mp=n_mp,
        prem=rng.uniform(50.0, 500.0, n_mp),
        pol0=rng.uniform(1.0, 20.0, n_mp),
        av0=rng.uniform(1000.0, 50000.0, n_mp),
        sa=rng.uniform(10000.0, 100000.0, n_mp),
        qx0=rng.uniform(0.0001, 0.002, n_mp),
        lapse=0.004,
    )


def host_inputs(T=T, seed=11):
    rng = np.random.default_rng(seed)
    return dict(a0=5.0e8, y=0.04, shock=rng.normal(0.0, 0.004, T + 1))


# ---- Liab formulas (shared) ----
def qx(i, t):
    return qx0[i] * (1.0 + 0.0005 * t)


def pol(i, t):
    if t == 0:
        return pol0[i]
    return pol(i, t - 1) * (1.0 - qx(i, t - 1) - lapse)


def av(i, t):
    if t == 0:
        return av0[i]
    return (av(i, t - 1) + prem[i]) * (1.0 + cred(t))


def death(i, t):
    return pol(i, t - 1) * qx(i, t - 1) * max(av(i, t), sa[i])


def surr(i, t):
    return pol(i, t - 1) * lapse * av(i, t) * 0.97


def premcf(i, t):
    return pol(i, t - 1) * prem[i]


def net_cf(t):
    if t == 0:
        return 0.0
    s = 0.0
    for i in range(n_mp):
        s += premcf(i, t) - death(i, t) - surr(i, t)
    return s


def reserve(t):
    s = 0.0
    for i in range(n_mp):
        s += pol(i, t) * av(i, t)
    return s


def cred_block(t):
    return rates[t]


def cred_whole(t):
    return A.cred(t)


# ---- Asset formulas ----
def a_cred(t):
    if t == 0:
        return 0.0
    x = 0.8 * (y + 0.02 * math.tanh(asset(t - 1) / a0 - 1.0)) / 12.0
    return x if x > 0.0 else 0.0


def ret(t):
    return y / 12.0 + shock[t]


def asset(t):
    if t == 0:
        return a0
    return asset(t - 1) * (1.0 + ret(t)) + liab_cf(t)


def liab_cf_whole(t):
    return L.net_cf(t)


def liab_cf_comp(t):
    return blk.step(t, rates=cred(t))[0]


LIAB_CELLS = (qx, pol, av, death, surr, premcf, net_cf, reserve)


def _add_liab(model, inputs, cred_formula):
    s = model.new_space('Liab')
    for k, v in inputs.items():
        setattr(s, k, v)
    for f in LIAB_CELLS:
        s.new_cells(f.__name__, formula=f)
    s.new_cells('cred', formula=cred_formula)
    return s


def _add_asset(model, hin, liab_cf):
    s = model.new_space('Asset')
    s.math = math
    for k, v in hin.items():
        setattr(s, k, v)
    s.new_cells('cred', formula=a_cred)
    s.new_cells('ret', formula=ret)
    s.new_cells('asset', formula=asset)
    s.new_cells('liab_cf', formula=liab_cf)
    return s


def build_block(name='LiabBlock', n_mp=N_MP, T=T):
    """The liability block alone; its credited rates are a step input (rates[t])."""
    m = mx.new_model(name)
    s = _add_liab(m, make_inputs(n_mp, T), cred_block)
    s.rates = np.full(T + 1, np.nan)
    return m


def build_whole(name='Whole', n_mp=N_MP, T=T):
    """Host and block in one model (J1): the block reads the host's cred(t) directly."""
    m = mx.new_model(name)
    liab = _add_liab(m, make_inputs(n_mp, T), cred_whole)
    a = _add_asset(m, host_inputs(T), liab_cf_whole)
    a.L = liab
    liab.A = a
    return m


def build_host(blk, name='Host', T=T):
    """The host alone; ``blk`` is a modelx_cython.Component of the compiled block."""
    m = mx.new_model(name)
    a = _add_asset(m, host_inputs(T), liab_cf_comp)
    a.blk = blk
    return m
