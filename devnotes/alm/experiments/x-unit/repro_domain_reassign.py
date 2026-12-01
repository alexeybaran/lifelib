"""Reproducer: a collect domain held in a Reference and reassigned by a driver (the only way to
grow a domain by cohort today, since a domain cannot depend on the other arguments).

Live modelx clears every cached collect result of the Space on reassignment; the export and the
compiled model keep one cached result per domain value and never invalidate other Cells.
Uses the (b) build in /home/user/alm_build/x-unit/b313.  usage: python repro_domain_reassign.py
"""
import sys

import env
import book as B
import model_b

c, mkt = B.make_contracts(100), B.market()
A, Bdom = tuple(range(100)), tuple(range(0, 100, 2))


def probe(m, label):
    r1 = m.Val.collect(10)
    m.Val.rows = Bdom
    r2 = m.Val.collect(10)
    m.Val.rows = A
    r3 = m.Val.collect(10)
    out = m.Book.outputs(2)['V'].shape[0]          # a Cell computed from Bond.collect over ids
    m.Bond.ids = tuple(range(50))
    out2 = m.Book.outputs(2)['V'].shape[0]          # after shrinking Bond's domain
    print(f'{label:9s} A->B->A returns the first result object: {r1 is r3};  '
          f'Book.outputs(2) rows before/after Bond.ids := 50 ids: {out}/{out2}')


probe(model_b.build_model(c, mkt), 'live')
sys.path.insert(0, str(env.BUILD / f'b{env.TAG}'))
env.use_kernel(True)
from model import mx_model as exp  # noqa: E402
m = type(exp)(); model_b.set_inputs(m, c, mkt); probe(m, 'export')
from model_cy import mx_model as cy  # noqa: E402
m = type(cy)(); model_b.set_inputs(m, c, mkt); probe(m, 'compiled')
