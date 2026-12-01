"""The X-COST probe model: Boundary (task 2), Kernel (task 3), Trivial and Trial (task 4).

build(path) writes the exported package `xcost_nomx` under `path`; the kernel extension modules
xc_boundary / xc_bond must be importable (the build directory on sys.path), because the Spaces
hold them as module References and the export imports them by name.
"""
import sys
import modelx as mx
import numpy as np


# ---- Boundary: each loop Cell makes n_calls calls of one shape; rep only defeats the cache ----

def loop_base(rep):
    s = 0.0
    for i in range(n_calls):
        s += 1e-9 * i * 1.0 + 1.0
    return s


def loop_dd(rep):
    s = 0.0
    for i in range(n_calls):
        s += bx.f_dd(1e-9 * i, 1.0)
    return s


def loop_mv(rep):
    x = xarr()
    o = oarr()
    s = 0.0
    for i in range(n_calls):
        s += bx.f_mv(x, o)
    return s


def loop_meth(rep):
    r = rec()
    s = 0.0
    for i in range(n_calls):
        s += r.value(1e-9 * i)
    return s


def loop_attr(rep):
    r = rec()
    s = 0.0
    for i in range(n_calls):
        s += r.a
    return s


def loop_make(rep):
    s = 0.0
    for i in range(n_calls):
        r = bx.make_rec(1e-9 * i, 1.0, 3)
        s += r.a
    return s


# the same calls with the result coerced by float(): the accumulator can stay a C double
def loop_dd_f(rep):
    s = 0.0
    for i in range(n_calls):
        s += float(bx.f_dd(1e-9 * i, 1.0))
    return s


def loop_mv_f(rep):
    x = xarr()
    o = oarr()
    s = 0.0
    for i in range(n_calls):
        s += float(bx.f_mv(x, o))
    return s


def loop_meth_f(rep):
    r = rec()
    s = 0.0
    for i in range(n_calls):
        s += float(r.value(1e-9 * i))
    return s


def loop_attr_f(rep):
    r = rec()
    s = 0.0
    for i in range(n_calls):
        s += float(r.a)
    return s


def loop_make_f(rep):
    s = 0.0
    for i in range(n_calls):
        r = bx.make_rec(1e-9 * i, 1.0, 3)
        s += float(r.a)
    return s


def xarr():
    return np.ones(vec_len)


def oarr():
    return np.zeros(vec_len)


def rec():
    return bx.make_rec(0.5, 2.0, 3)


# one Cell call per boundary call: the Cell machinery around a call, for scale
def cell_dd(i):
    return bx.f_dd(1e-9 * i, 1.0)


def cell_base(i):
    return 1e-9 * i * 1.0 + 1.0


# ---- Kernel ----

def book():
    return bk.sample_book(n_inst, seed)


def curve():
    return bk.sample_curve()


def values(rep):
    out = np.empty(n_inst)
    bk.values(book(), curve(), 0, out)
    return out


def risk(rep):
    out = np.empty((n_inst, 14))
    bk.risk(book(), curve(), 0, out)
    return out


def values_tab(rep):
    out = np.empty(n_inst)
    bk.values_tab(book(), curve(), 0, out)
    return out


def risk_tab(rep):
    out = np.empty((n_inst, 14))
    bk.risk_tab(book(), curve(), 0, out)
    return out


# ---- Trivial collect: Trivial[pid, rep], domain ids() = range(n_items) ----

def ids():
    return tuple(range(n_items))


def x():
    return pid * 1.0 + 0.5


def y():
    return x() * 2.0


# ---- Inner: one SBA-like inner trial per b, months u = 0..months-1, Cells over (u, b) ----

def R():
    return bk.receipts_matrix(bk.sample_book(n_inst, seed), months)


def V():
    return bk.value_matrix(bk.sample_book(n_inst, seed), bk.sample_curve(), months)


def liab(u):
    return liab0 * (1.0 + 0.001 * u)


def receipts(u, b):
    return bk.row_dot(qty(u - 1, b), R(), u)


def mv_pre(u, b):
    return bk.row_dot(qty(u - 1, b), V(), u)


def cash_pre(u, b):
    return (cash(u - 1, b) * (1.0 + 0.03 / 12.0) if u > 0 else 0.0) + receipts(u, b) - liab(u)


def sale_frac(u, b):
    pre = cash_pre(u, b)
    mv = mv_pre(u, b)
    return min(1.0, -pre / mv) if (pre < 0.0 and mv > 0.0) else 0.0


def qty(u, b):
    if u < 0:
        return np.full(n_inst, b)
    q = np.empty(n_inst)
    bk.scale_into(qty(u - 1, b), sale_frac(u, b), q)
    return q


def cash(u, b):
    return cash_pre(u, b) + sale_frac(u, b) * mv_pre(u, b)


def min_cash(b):
    m = 0.0
    for u in range(months):
        m = min(m, cash_pre(u, b))
    return m


def build(path):
    import xc_boundary, xc_bond
    m = mx.new_model('XCost')
    b = m.new_space('Boundary')
    b.bx = xc_boundary
    b.np = np
    b.n_calls = 1000
    b.vec_len = 16
    for f in (loop_base, loop_dd, loop_mv, loop_meth, loop_attr, loop_make, loop_dd_f, loop_mv_f,
              loop_meth_f, loop_attr_f, loop_make_f, xarr, oarr, rec,
              cell_dd, cell_base):
        b.new_cells(formula=f)

    k = m.new_space('Kernel')
    k.bk = xc_bond
    k.np = np
    k.n_inst = 200
    k.seed = 1
    for f in (book, curve, values, risk, values_tab, risk_tab):
        k.new_cells(formula=f)

    inn = m.new_space('Inner')
    inn.bk = xc_bond
    inn.np = np
    inn.n_inst = 200
    inn.months = 24
    inn.seed = 1
    inn.liab0 = 0.004 * 200
    for f in (R, V, liab, receipts, mv_pre, cash_pre, sale_frac, qty, cash, min_cash):
        inn.new_cells(formula=f)

    t = m.new_space('Trivial', formula=lambda pid, rep: None)
    t.n_items = 10
    for f in (ids, x, y):
        t.new_cells(formula=f)
    t.set_collect(over={'pid': t.ids}, outputs=lambda: {'sum': {'y': y()}})

    ti = m.new_space('TrivialInd', formula=lambda pid, rep: None)
    ti.n_items = 10
    for f in (ids, x, y):
        ti.new_cells(formula=f)
    ti.set_collect(over={'pid': ti.ids},
                   outputs=lambda: {'individual': {'y': y()}, 'sum': {'y': y()}})

    # the disposable trial: a one-element domain, collected once per funding amount b
    tr = m.new_space('Trial', formula=lambda one, b: None)
    tr.new_cells('one_dom', lambda: (0,))
    tr.new_cells('cash', lambda: b * 1.5 + one)
    tr.set_collect(over={'one': tr.one_dom}, outputs=lambda: {'sum': {'cash': cash()}})

    m.export(path / 'xcost_nomx')
    m.close()


if __name__ == '__main__':
    from pathlib import Path
    build(Path(sys.argv[1]))
