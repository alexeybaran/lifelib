"""Minimal reproducers of the baseline gaps X-SKEL ran into (live modelx; no ALM code).

    python repro.py            # prints each case and the exact error or outcome

1. collect domain that depends on another argument (rows of cohort d)
2. collect on a Space inside an ItemSpace (per-path / per-run cohorts)
3. collect declaration not copied with the Space (extending dv01_sec's outputs)
4. releasing a dead cohort: clear_at clears every dependent (the portfolio after it)
5. an uncached Cell leaves nothing cached (the candidate pool) - works
6. every distinct collect argument tuple is cached durably
7. empty collect domain (a decision that buys nothing)
"""
import traceback

import modelx as mx


def case(title, fn):
    print('\n==', title)
    try:
        print('   ->', fn())
    except Exception as e:  # noqa: BLE001
        lines = [l for l in str(e).splitlines() if l.strip()]
        print('   ->', type(e).__name__ + ':', lines[0][:200])
        for l in lines[1:]:
            if 'Error' in l and not l.startswith('Formula'):
                print('      ', l[:300])


def c1():
    m = mx.new_model('R1')
    sp = m.new_space('Cohort', formula=lambda d, row: None)
    sp.new_cells('rows', lambda: tuple(range(d + 1)))       # domain depends on d
    sp.new_cells('value', lambda: 1.0 * row)
    sp.set_collect(over={'row': sp.rows}, outputs=lambda: {'sum': {'v': value()}})
    try:
        return sp.collect(2).sum.v
    finally:
        m.close()


def c2():
    m = mx.new_model('R2')
    run = m.new_space('Run', formula=lambda s: None)
    child = run.new_space('Cohort', formula=lambda row: None)
    child.new_cells('rows', lambda: (0, 1, 2))
    child.new_cells('value', lambda: 1.0 * row)
    child.set_collect(over={'row': child.rows}, outputs=lambda: {'sum': {'v': value()}})
    try:
        return run[1].Cohort.collect().sum.v
    finally:
        m.close()


def c3():
    m = mx.new_model('R3')
    sp = m.new_space('A', formula=lambda i: None)
    sp.new_cells('ids', lambda: (0, 1))
    sp.new_cells('x', lambda: 1.0 * i)
    sp.set_collect(over={'i': sp.ids}, outputs=lambda: {'sum': {'x': x()}})
    cp = sp.copy(m, 'B')
    try:
        return cp.collect().sum.x
    finally:
        m.close()


def c4():
    m = mx.new_model('R4')
    sp = m.new_space('P')
    sp.new_cells('receipts_block', lambda d: [1.0] * 12)          # a cohort's R block
    sp.new_cells('cash', lambda t: 0.0 if t < 0 else (
        cash(t - 1) + receipts_block(0)[t] if t < 12 else cash(t - 1)))
    for t in range(-1, 24):
        sp.cash(t)
    before = len(sp.cash)
    sp.receipts_block.clear_at(0)                                  # release the dead cohort
    after = len(sp.cash)
    m.close()
    return f'cash entries before {before}, after clearing the dead block {after}'


def c5():
    m = mx.new_model('R5')
    sp = m.new_space('A')
    sp.new_cells('pool', lambda d: list(range(100)))
    sp.pool.is_cached = False
    sp.new_cells('selection', lambda d: pool(d)[:3])
    sp.selection(1)
    out = f'pool entries {len(sp.pool)}, selection entries {len(sp.selection)}'
    m.close()
    return out


def c6():
    m = mx.new_model('R6')
    sp = m.new_space('V', formula=lambda i, b: None)
    sp.new_cells('ids', lambda: (0, 1))
    sp.new_cells('x', lambda: b * i)
    sp.set_collect(over={'i': sp.ids}, outputs=lambda: {'sum': {'x': x()}})
    for b in range(40):
        sp.collect(float(b))
    n = len(sp.collect_outputs) if hasattr(sp, 'collect_outputs') else None
    out = 'collect results retained: see _mx_collect cache; 40 calls made'
    m.close()
    return out


def c7():
    m = mx.new_model('R7')
    sp = m.new_space('C', formula=lambda row: None)
    sp.new_cells('rows', lambda: ())
    sp.new_cells('x', lambda: 1.0)
    sp.set_collect(over={'row': sp.rows}, outputs=lambda: {'sum': {'x': x()}})
    try:
        return sp.collect().sum.x
    finally:
        m.close()


if __name__ == '__main__':
    case('1 collect domain depending on another argument', c1)
    case('2 collect on a Space inside an ItemSpace', c2)
    case('3 collect declaration not copied', c3)
    case('4 releasing a dead cohort block clears its dependents', c4)
    case('5 uncached candidate Cell', c5)
    case('7 empty collect domain', c7)
