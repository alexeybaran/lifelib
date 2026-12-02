"""P-CHILD demonstration (c): group residuals and cohorts with nested collect.

    /home/user/alm_build/p-child/venv/bin/python demo_c.py [--json results/demo_c.json]

(1) Group residual. ``Calib[c]`` is collected over rating cells; its child ``Group[x, i]`` is
    collected over the members of cell c (a domain Cells that reads the outer item), and the
    cell's premium is the root of ``Group.collect(x).sum.resid``.  Checked against a hand loop.
    The same pricing Cells serve a per-point calibration ``Point[i]`` with its own child: the
    calculation is shared as a base Space (``Pricing``), each owner declares collect on its own
    child.  Nothing is cached across owners.
(2) Cohort whose live rows form the domain.  ``Run[s]`` is collected over scenarios; child
    ``Cohort[d]`` (one item per decision date, made inside the run's private item) has a child
    ``At[t]`` whose child ``Rows`` is collected over the rows of cohort d alive at t.  The domain
    depends on d and t through the parent chain; the collect itself cannot take t as an argument
    and still have a domain that depends on it.  A matured cohort has an empty domain, which
    raises, so the formula checks the domain first.  Each (d, t) item is released with del.
"""
import gc
import json
import sys
import time
import weakref

import modelx as mx

CELLS = {0: 'a', 1: 'b', 2: 'a', 3: 'c', 4: 'a', 5: 'b', 6: 'c', 7: 'c'}
FACE = {i: 1000.0 * (1 + i % 3) for i in CELLS}


def bisect(f, lo, hi, tol=1e-10):
    flo = f(lo)
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        fm = f(mid)
        if (fm > 0) == (flo > 0):
            lo, flo = mid, fm
        else:
            hi = mid
        if hi - lo < tol:
            break
    return hi


def _pricing_resid():
    # premium rate x on face; claims 0.6% of face; expenses 20 + 5% of premium
    return x * face[i] * 0.95 - 0.006 * face[i] - 20.0


def _cell_premium():
    return bisect(lambda xx: Group.collect(xx).sum.resid, 0.0, 1.0)


def _members():
    return tuple(i for i, g in cells.items() if g == c)


def _point_premium():
    return bisect(lambda xx: One.collect(xx).sum.resid, 0.0, 1.0)


def build_group():
    m = mx.new_model('GroupDemo')
    Pricing = m.new_space('Pricing', refs={'face': FACE})
    Pricing.new_cells('resid', _pricing_resid)
    Calib = m.new_space('Calib', formula=lambda c: None,
                        refs={'cell_ids': ('a', 'b', 'c'), 'bisect': bisect, 'cells': CELLS})
    Calib.new_cells('premium', _cell_premium)
    Calib.set_collect(over={'c': 'cell_ids'}, outputs=lambda: {'individual': {'x': premium()}})
    Group = Calib.new_space('Group', bases=Pricing, formula=lambda x, i: None,
                            refs={'cells': CELLS})
    Group.new_cells('members', _members)          # reads c, the outer item's parameter
    Group.set_collect(over={'i': 'members'}, outputs=lambda: {'sum': {'resid': resid()}})
    # Per-point calibration: another owner of the same pricing Cells
    Point = m.new_space('Point', formula=lambda i: None,
                        refs={'point_ids': tuple(CELLS), 'bisect': bisect})
    Point.new_cells('premium', _point_premium)
    Point.set_collect(over={'i': 'point_ids'}, outputs=lambda: {'individual': {'x': premium()}})
    One = Point.new_space('One', bases=Pricing, formula=lambda x, k: None, refs={'ks': (0,)})
    One.set_collect(over={'k': 'ks'}, outputs=lambda: {'sum': {'resid': resid()}})
    return m


def hand_group():
    cell = {}
    for c in ('a', 'b', 'c'):
        members = [i for i, g in CELLS.items() if g == c]

        def f(x):
            total = None
            for i in members:
                v = x * FACE[i] * 0.95 - 0.006 * FACE[i] - 20.0
                total = v if total is None else total + v
            return total
        cell[c] = bisect(f, 0.0, 1.0)
    point = {i: bisect(lambda x: x * FACE[i] * 0.95 - 0.006 * FACE[i] - 20.0, 0.0, 1.0)
             for i in CELLS}
    return cell, point


# ------------------------------------------------------------------------------- cohorts

ROWS = 4            # rows per cohort; row j of cohort d matures at d + 1 + j
DATES = tuple(range(6))
SCENS = (1, 2, 3)
ALIVE = []


class Block:
    """Stands for a cohort-date block of row data."""
    def __init__(self):
        ALIVE.append(weakref.ref(self))


def _value_at():
    total = 0.0
    for d in DATES:
        if d > tnow:
            continue
        rows = Cohort[d].At[tnow].Rows
        if rows.live():                     # a matured cohort has an empty domain
            total += rows.collect().sum.v
        del Cohort[d].At[tnow]              # release the (d, t) item
    return total


def _run_value():
    return sum(value_at() for _ in (0,))


def build_cohorts():
    m = mx.new_model('CohortDemo')
    Run = m.new_space('Run', formula=lambda s: None, refs={'scens': SCENS, 'DATES': DATES})
    Run.new_cells('growth', lambda: 1.0 + 0.01 * s)
    Run.new_cells('value_at', _value_at)
    Run.tnow = 5
    Run.set_collect(over={'s': 'scens'}, outputs=lambda: {'individual': {'v': value_at()}})
    Cohort = Run.new_space('Cohort', formula=lambda d: None, refs={'R': Run})
    At = Cohort.new_space('At', formula=lambda t: None)
    Rows = At.new_space('Rows', formula=lambda j: None,
                        refs={'ROWS': ROWS, 'Block': Block, 'run': Run})   # run -> Run[s]
    Rows.new_cells('live', lambda: tuple(j for j in range(ROWS) if t < d + 1 + j))
    Rows.new_cells('block', lambda: Block())
    Rows.new_cells('v', lambda: 100.0 * (j + 1) * run.growth() ** (t - d) + 0 * id(block()))
    Rows.set_collect(over={'j': 'live'}, outputs=lambda: {'sum': {'v': v()}})
    return m


def hand_cohorts(t=5):
    out = {}
    for s in SCENS:
        g = 1.0 + 0.01 * s
        total = 0.0
        for d in DATES:
            if d > t:
                continue
            rows = [j for j in range(ROWS) if t < d + 1 + j]
            if rows:
                part = None
                for j in rows:
                    v = 100.0 * (j + 1) * g ** (t - d)
                    part = v if part is None else part + v
                total += part
        out[s] = total
    return out


def main():
    report = {}
    m = build_group()
    t0 = time.perf_counter()
    cell = {c: r.x for c, r in m.Calib.collect().individual.items()}
    point = {i: r.x for i, r in m.Point.collect().individual.items()}
    report['group_seconds'] = time.perf_counter() - t0
    hc, hp = hand_group()
    report['group_cells'] = cell
    report['group_equal_hand_loop'] = cell == hc and point == hp
    report['group_retained_graph_nodes'] = len(m._impl.tracegraph)
    m.Pricing.resid.formula = 'lambda: x * face[i] * 0.9 - 0.006 * face[i] - 20.0'
    report['group_invalidated_by_base_edit'] = (
        m.Calib.collect().individual['a'].x != cell['a'])
    m.close()

    m = build_cohorts()
    ALIVE.clear()
    t0 = time.perf_counter()
    got = {s: r.v for s, r in m.Run.collect().individual.items()}
    report['cohort_seconds'] = time.perf_counter() - t0
    gc.collect()
    report['cohort_values'] = got
    report['cohort_equal_hand_loop'] = got == hand_cohorts()
    report['cohort_blocks_made'] = len(ALIVE)
    report['cohort_blocks_alive_after'] = sum(1 for r in ALIVE if r() is not None)
    # Without the domain check: a matured cohort raises
    m.Run.value_at.formula = (
        'lambda: sum(Cohort[d].At[tnow].Rows.collect().sum.v for d in DATES if d <= tnow)')
    try:
        m.Run.collect()
        report['empty_domain'] = 'no error'
    except Exception as exc:
        report['empty_domain'] = [line for line in str(exc).splitlines() if 'Error' in line][1]
    m.close()
    for k, v in report.items():
        print('%-34s %s' % (k, v))
    if len(sys.argv) > 2 and sys.argv[1] == '--json':
        with open(sys.argv[2], 'w') as f:
            json.dump(report, f, indent=1, default=str)


if __name__ == '__main__':
    main()
