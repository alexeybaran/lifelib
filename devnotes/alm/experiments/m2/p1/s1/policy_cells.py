"""Plan row 16 / v7 H13 on the stubs: pro-rata funding as a plain function passed to the run,
and as modelx Cells.  Measures cost per month (live modelx; exported Python via
``mx.export_model``), checks both give the same numbers, shows what a user sees when inspecting
an intermediate value (the sale factor ``s``) for a chosen month, and the stale-cache hazard.
Run from this directory: PYTHONPATH=.:user python policy_cells.py -> results/policy_cells.json"""
import dataclasses
import importlib
import io
import json
import os
import pdb
import shutil
import sys
import time

import modelx as mx
import numpy as np

import stubcore as core

book = core.read_book('data/book.csv')
liab = np.load('data/liab.npy')
scen = core.paths(2, 7)


# ------------------------------------------------------------------ the policy as Cells
def need(t):
    return M[t].floor - M[t].cash


def sellable(t):
    m = M[t]
    return np.where(m.bond & (m.qty > 0), m.value, 0.0)


def net(t):
    return sellable(t).sum() * (1.0 - cost)


def s(t):
    return min(need(t) / net(t), 1.0) if net(t) > 0 else 0.0


def dq(t):
    if need(t) <= 0:
        return None
    return -s(t) * np.where(sellable(t) > 0, M[t].qty, 0.0)


def cells_model(name='PolicyCells'):
    mdl = mx.new_model(name)
    F = mdl.new_space('Funding')
    for f in (need, sellable, net, s, dq):
        F.new_cells(f.__name__, formula=f)
    F.np, F.cost, F.M = np, core.COST, {}
    F.allow_none = True       # a Cell may not return None unless allowed (wrong turn: see log)
    return mdl


def adapter(F):
    """The run calls a plain function; it hands the month to the Space and reads dq(t).
    The month is copied: the step moves m.qty and m.cash after each policy."""
    def funding_cells(m):
        F.M[m.t] = dataclasses.replace(m, qty=m.qty.copy())
        return F.dq(m.t)
    return funding_cells


def run_with(policy, path=0, fresh=None):
    if fresh is not None:
        fresh()
    pol = core.Policies([policy], [core.aggregated()])
    return core.run(book, scen[path], liab, pol, core.FixedProportions())[0]


def timed(policy, fresh=None, reps=11):
    calls = dict(n=0, sec=0.0)

    def wrapped(m):
        t0 = time.perf_counter()
        r = policy(m)
        calls['sec'] += time.perf_counter() - t0
        calls['n'] += 1
        return r
    wrapped.__name__ = getattr(policy, '__name__', 'policy')
    tot = []
    for _ in range(reps):
        calls.update(n=0, sec=0.0)
        t0 = time.perf_counter()
        run_with(wrapped, fresh=fresh)
        tot.append(time.perf_counter() - t0)
    return dict(run_median_ms=1e3 * float(np.median(tot)), run_min_ms=1e3 * min(tot),
                policy_calls=calls['n'], policy_us_per_call=1e6 * calls['sec'] / calls['n'],
                run_us_per_month=1e3 * float(np.median(tot)) / core.MONTHS * 1e3)


def main():
    out = {}
    mdl = cells_model()
    F = mdl.Funding

    def fresh():
        F.M = {}               # a new ref value clears every Cell that read it

    # same numbers
    a = run_with(core.prorata_funding)
    b = run_with(adapter(F), fresh=fresh)
    out['identical_function_vs_cells'] = all(np.array_equal(a[k], b[k]) for k in a if k != 'labels')

    # stale cache: second path without clearing
    run_with(adapter(F), path=0, fresh=fresh)
    stale = run_with(adapter(F), path=1)
    right = run_with(core.prorata_funding, path=1)
    out['stale_cache_path1_max_abs_cash_diff'] = float(np.abs(stale['cash'] - right['cash']).max())

    # cost (light: 11 runs each)
    out['timing_function'] = timed(core.prorata_funding)
    out['timing_cells_live'] = timed(adapter(F), fresh=fresh)
    out['cells_memory_months_kept'] = len(F.M)
    out['cells_values_kept'] = sum(len(c) for c in F.cells.values())

    # exported Python (modelx export)
    exp_dir = 'results/_export'
    shutil.rmtree(exp_dir, ignore_errors=True)
    try:
        F.M = {}
        mx.export_model(mdl, os.path.join(exp_dir, 'PolicyCells_nomx'))
        sys.path.insert(0, exp_dir)
        pkg = importlib.import_module('PolicyCells_nomx')
        EF = pkg.mx_model.Funding
        sp = EF

        def fresh_exp():
            # exported Cells are methods with private caches _v_<name>; re-assigning the ref
            # clears nothing (no dependency graph), so the caches are emptied by hand
            sp.M = {}
            for c in ('need', 'sellable', 'net', 's', 'dq'):
                getattr(sp, '_v_' + c).clear()

        def exp_adapter(m):
            sp.M[m.t] = dataclasses.replace(m, qty=m.qty.copy())
            return sp.dq(m.t)
        c = run_with(exp_adapter, fresh=fresh_exp)
        out['identical_exported'] = all(np.array_equal(a[k], c[k]) for k in a if k != 'labels')
        out['timing_cells_exported'] = timed(exp_adapter, fresh=fresh_exp)
        fresh_exp()
        run_with(exp_adapter, path=0)
        sp.M = {}                                # the live-model idiom, not enough here
        st = run_with(exp_adapter, path=1)
        out['exported_stale_after_ref_reassign_max_abs_cash_diff'] = float(
            np.abs(st['cash'] - right['cash']).max())
    except Exception as e:                       # recorded, not hidden
        out['export_error'] = f'{type(e).__name__}: {e}'

    # inspection: a month where funding sells, nearest 137
    run_with(adapter(F), fresh=fresh)
    active = [t for t in F.M if F.need(t) > 0]
    t = min(active, key=lambda x: abs(x - 137))
    out['inspect_month'] = t
    out['funding_months'] = len(active)
    lines = [f'# Cells, after the run (month {t}):',
             f'>>> F.need({t}), F.net({t}), F.s({t})',
             repr((F.need(t), F.net(t), F.s(t))),
             f'>>> F.s.precedents({t})',
             repr(F.s.precedents(t)),
             '>>> F.need(137)   # a month without funding',
             repr(F.need(137))]
    # plain function: the month's inputs are re-created, the function re-called; its locals
    # (need, net, s) are only reachable with a debugger or a code change
    m = core.month(book, scen[0], liab, core.Policies([core.prorata_funding],
                                                      [core.aggregated()]),
                   core.FixedProportions(), t)
    lines += [f'# plain function: m = core.month(..., {t}) (re-run to month {t}); then',
              '>>> core.prorata_funding(m)[:6]',
              repr(core.prorata_funding(m)[:6]),
              '# intermediate s: pdb, breakpoint after s is computed:']
    cmds = io.StringIO('b stubcore.py:{}\nc\np need, net, s\nc\n'.format(
        _line_of('    return -s * np.where(sellable > 0, m.qty, 0.0)')))
    so = io.StringIO()
    dbg = pdb.Pdb(stdin=cmds, stdout=so)
    dbg.use_rawinput = False
    dbg.runcall(core.prorata_funding, m)
    lines += [x for x in so.getvalue().splitlines() if x.strip()]
    out['inspection'] = lines
    with open('results/policy_cells.json', 'w') as f:
        json.dump(out, f, indent=1)
    print(json.dumps(out, indent=1))


def _line_of(text):
    for i, s_ in enumerate(open('stubcore.py'), 1):
        if s_.rstrip('\n') == text:
            return i
    raise ValueError(text)


if __name__ == '__main__':
    main()
