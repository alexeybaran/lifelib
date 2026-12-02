"""Failure paths and re-entrancy of scoped calls; state left behind.

Run:  /home/user/alm_build/p-scope/venv/bin/python r04_failures.py
After each scenario prints the executor state (callstack, scoped_marks,
collect_frame, rolledback length, durable caches) and checks that the model
then computes the right answer.
"""
import sys
import modelx as mx
from modelx.core.errors import FormulaError


def state(m):
    ex = m._impl.system.executor
    cs = ex.callstack
    return dict(stack=len(cs), idx=len(cs.idxstack), marks=list(cs.scoped_marks),
                frame=ex.collect_frame, refstack=len(ex.refstack), rolledback=len(ex.rolledback),
                Qdata=len(m.Q.f._impl.data), runner=len(m.T._impl.collect_runner.data))


class Boom(BaseException):
    pass


def build():
    m = mx.new_model()
    Q = m.new_space('Q', refs={'mode': 'ok', 'Boom': Boom, 'sys': sys})
    T = m.new_space('T', formula=lambda owner, x, j: None, refs={'one': (0,), 'mode': 'ok'})
    P = m.new_space('P', formula=lambda i: None, refs={'ids': (1, 2, 3), 'Q': Q, 'T': T, 'mode': 'ok'})
    Q.P = P
    T.Q = Q
    Q.new_cells('f', _f)
    Q.new_cells('rec', lambda item, n: item.base() + (rec(item, n - 1) if n else 0))
    T.new_cells('dom', _dom)
    T.new_cells('v', lambda: owner.base() * x)
    T.new_cells('out', _out)
    T.set_collect(over={'j': 'dom'}, outputs=lambda: {'sum': {'v': out()}})
    P.new_cells('base', lambda: float(i))
    P.new_cells('value', lambda: Q.f(_space) + T.collect(_space, 2.0).sum.v)
    P.set_collect(over={'i': 'ids'}, outputs=lambda: {'sum': {'v': value()}})
    return m


def _f(item):
    if mode == 'raise':
        raise ValueError('in scoped Cells')
    if mode == 'base':
        raise Boom('BaseException in scoped Cells')
    if mode == 'reenter':
        return P.collect().sum.v          # durable collect of the owner's own Space
    return item.base()


def _dom(owner):
    if mode == 'dom':
        raise KeyError('in domain')
    return one


def _out():
    if mode == 'output':
        return owner                      # a live object: prepare_output rejects it
    return v()


GOOD = sum(i + 2.0 * i for i in (1, 2, 3))


def scenario(label, setup, call=lambda m: m.P.collect().sum.v, good=GOOD):
    m = build()
    setup(m)
    try:
        r = call(m)
        outcome = 'value %r' % (r,)
    except BaseException as e:
        lines = [l for l in str(e).splitlines() if 'Error' in l or 'Boom' in l]
        outcome = '%s %s' % (type(e).__name__, (lines[1:2] or lines[:1] or [''])[0][:90])
    st = state(m)
    m.Q.mode = m.T.mode = 'ok'
    after = m.P.collect().sum.v
    ok = (st['stack'] == st['idx'] == st['refstack'] == 0 and not st['marks']
          and st['frame'] is None and after == good)
    print('%-5s %-34s -> %s\n      state %s; next collect %r' % (
        'OK' if ok else 'BAD', label, outcome, st, after))
    try:
        m._impl._check_sanity()
    except Exception as e:
        print('      _check_sanity FAILED', e)
    m.close()


scenario('baseline', lambda m: None)
scenario('exception in scoped Cells', lambda m: setattr(m.Q, 'mode', 'raise'))
scenario('BaseException in scoped Cells', lambda m: setattr(m.Q, 'mode', 'base'))
scenario('exception in scoped domain', lambda m: setattr(m.T, 'mode', 'dom'))
scenario('live object in scoped outputs', lambda m: setattr(m.T, 'mode', 'output'))
scenario('scoped call re-enters owner collect', lambda m: setattr(m.Q, 'mode', 'reenter'))
scenario('deep scoped recursion n=3000', lambda m: m.P.value.__setattr__(
    'formula', lambda: Q.rec(_space, 3000) + T.collect(_space, 2.0).sum.v), good=18018.0)
scenario('deep scoped recursion n=60000', lambda m: m.P.value.__setattr__(
    'formula', lambda: Q.rec(_space, 60000) + T.collect(_space, 2.0).sum.v), good=360018.0)
