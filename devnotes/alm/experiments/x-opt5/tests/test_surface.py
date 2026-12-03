"""Every error message and the less common forms of the algebra (term kinds after grouping,
expanding a grouped sum, plain arrays on ordered rows, attribute arithmetic, multi-field
labels, ranged bounds from data and attributes)."""
import os
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from almopt.model import Model                                 # noqa: E402  (internal)
from almopt.expr import A                                      # noqa: E402  (internal)
from almopt import (Table, LabelError, ShapeError, NonLinearError,     # noqa: E402
                    MandateError)
from almopt.index import pack                                                     # noqa: E402

NAMES = dict(ccy=('USD', 'EUR'), rating=('AAA', 'AA', 'A', 'BBB'))


def setup():
    rng = np.random.default_rng(0)
    n = 9
    ix = Table('bond', columns=dict(ccy=rng.integers(0, 2, n), rating=rng.integers(0, 4, n),
                                  p=rng.uniform(1, 2, n), q=rng.uniform(1, 2, n),
                                  kr=rng.normal(size=(n, 3)), flag=rng.integers(0, 2, n) > 0),
               names=NAMES, label=[f'b{i}' for i in range(n)])
    ccys = Table('ccys', columns=dict(ccy=np.arange(2), lo=np.array([1., 2.]),
                                    hi=np.array([50., 60.])), key='ccy', names=dict(ccy=NAMES['ccy']))
    lad = Table('lad', columns=dict(ccy=np.repeat(np.arange(2), 3), b=np.tile(np.arange(3), 2)),
                key=('ccy', 'b'), names=dict(b=lambda i: f'b{i + 1}'))
    m = Model('s')
    x = m.var('x', ix, ub=4)
    return m, ix, ccys, lad, x


ERRORS = [
    (lambda m, ix, c, l, x: pack([np.array([1 << 21]), np.array([0])]), LabelError, 'out of range'),
    (lambda m, ix, c, l, x: Table('n'), ShapeError, 'give n'),
    (lambda m, ix, c, l, x: Table('n', 2, columns=dict(k=np.ones((2, 3))), cols=dict(k=c)),
     ShapeError, 'columns'),
    (lambda m, ix, c, l, x: Table('n', 2, columns=dict(a=np.ones(2)), key='z'), LabelError,
     'key attribute'),
    (lambda m, ix, c, l, x: Table('n', 2, columns=dict(a=np.ones(2)), id='a').ids, LabelError,
     'not unique'),                                   # checked when first used
    (lambda m, ix, c, l, x: Table('n', 2, columns=dict(a=np.ones(2)), id='b'), LabelError,
     'id attribute'),
    (lambda m, ix, c, l, x: ix['nope'], LabelError, 'no attribute'),
    (lambda m, ix, c, l, x: m.var('y', 'bond'), TypeError, 'Table'),
    (lambda m, ix, c, l, x: m.block('nope'), LabelError, 'no variable block'),
    (lambda m, ix, c, l, x: m.block(x.sum()), MandateError, 'not a variable block'),
    (lambda m, ix, c, l, x: m.const(ix, np.ones(3)), ShapeError, 'values of shape'),
    (lambda m, ix, c, l, x: m.const('ccy', [1., 2.], codes=[0, 0]), LabelError, 'repeated'),
    (lambda m, ix, c, l, x: m.subject_to('a', x.sum().between(x.sum(), 1)), MandateError,
     'must be data'),
    (lambda m, ix, c, l, x: m.subject_to('a', x.sum(by='ccy').between(
        m.const('rating', {'AAA': 1.0}), None)), LabelError, 'data over space'),
    (lambda m, ix, c, l, x: m.subject_to('a', x.sum(by='ccy').between(
        m.const('ccy', {'USD': 1.0}), None)), LabelError, 'no value for'),
    (lambda m, ix, c, l, x: m.subject_to('a', x.sum(by='ccy').between(np.ones(2), None)),
     LabelError, 'plain array'),
    (lambda m, ix, c, l, x: m.subject_to('a', x.between(np.ones(3), None)), ShapeError,
     'array of shape'),
    (lambda m, ix, c, l, x: (m.subject_to('a', x <= 1), m.subject_to('a', x <= 1)),
     MandateError, 'exists'),
    (lambda m, ix, c, l, x: m.minimize(c=3.0), TypeError, 'not an expression'),
    (lambda m, ix, c, l, x: m.maximum(x.sum(by='ccy'), x.sum(by='rating')), LabelError,
     'different label spaces'),
    (lambda m, ix, c, l, x: m.maximum(x.sum(by='ccy'), x.sum(by='ccy').sel(['USD'])),
     None, None),                                   # variables: max over the labels present
    (lambda m, ix, c, l, x: (x.max(name='t'), x.max(name='t')), MandateError, 'exists'),
    (lambda m, ix, c, l, x: m.pwl(x.sum(), [0, 0], [0, 1]), ShapeError, 'increase'),
    (lambda m, ix, c, l, x: x.sum(by='ccy').sel(['AAA']), LabelError, 'not a label'),
    (lambda m, ix, c, l, x: x.sum(by='ccy').sel([5]), LabelError, 'not a label'),
    (lambda m, ix, c, l, x: (m.register(c), x.sum(by='ccy').sel([('USD', 'EUR')])),
     LabelError, 'field'),
    (lambda m, ix, c, l, x: (A.kr * x), ShapeError, 'matrix attribute'),
    (lambda m, ix, c, l, x: x.sum(by=3), TypeError, 'sum\\(by='),
    (lambda m, ix, c, l, x: x.where(A.p), TypeError, 'not boolean'),
    (lambda m, ix, c, l, x: x + A.p, TypeError, 'on its own'),
    (lambda m, ix, c, l, x: x.sum(by='ccy') * m.const('rating', {'AA': 1.0}), LabelError,
     'scaling rows'),
    (lambda m, ix, c, l, x: x.sum(by='ccy') * m.const('ccy', {'USD': 1.0}), LabelError,
     'no value'),
    (lambda m, ix, c, l, x: (A.p == 'EUR'), None, None),
    (lambda m, ix, c, l, x: x.where(A.p == 'EUR'), LabelError, 'no names'),
    (lambda m, ix, c, l, x: x.where(A.ccy == 'GBP'), LabelError, 'not a name'),
    (lambda m, ix, c, l, x: x.sum(by='ccy').where(A.ccy == 'USD'), LabelError,
     'no index to take attributes'),
    (lambda m, ix, c, l, x: (m.register(l), m.encode('ccy,b', [(0, 7)])), LabelError,
     'not rows of index'),
    (lambda m, ix, c, l, x: m.const('issuer', {'X': 1.0}), LabelError, 'no names'),
    (lambda m, ix, c, l, x: x.sum(by='issuer'), LabelError, 'no attribute'),
    (lambda m, ix, c, l, x: m.const('ccy', {'USD': 1.0}) * x.sum(by='rating'), LabelError,
     'scaling rows'),
    (lambda m, ix, c, l, x: x * x.sum(), NonLinearError, 'not linear'),
]


@pytest.mark.parametrize('k', range(len(ERRORS)))
def test_error(k):
    m, ix, c, l, x = setup()
    f, exc, msg = ERRORS[k]
    if exc is None:
        f(m, ix, c, l, x)
        return
    with pytest.raises(exc, match=msg):
        f(m, ix, c, l, x)


def test_less_common_forms_solve_to_hand_values():
    m, ix, ccys, lad, x = setup()
    p, q, kr = ix['p'], ix['q'], ix['kr']
    xv = np.linspace(0.5, 2, ix.n)
    by_ccy = (A.p * x).sum(by='ccy')
    E = dict(
        spread=by_ccy.expand(lad, key='ccy'),                         # grouped -> rows of lad
        spread_w=by_ccy.expand(lad, key='ccy', weight=A.b + 1),
        back=by_ccy.expand(ix, key='ccy'),                            # onto the bonds
        dot_back=A.kr @ by_ccy.expand(ix, key='ccy'),
        arr=x * np.arange(ix.n) + np.ones(ix.n),
        mat=np.ones((2, ix.n)) @ x,
        attr_math=((A.p + 1) * x - (2 * A.q) * x + (A.p / 2) * x + (1 / A.q) * x
                   + (-A.p) * x + abs(A.p) * x + (A.p - 1) * x + (3 - A.p) * x).sum(),
        rsub=3.0 - x.sum(),
        div=(x / 2.0).sum() + (x / A.q).sum(),
        bool_arr=x.where(np.arange(ix.n) % 2 == 0).sum(),
        flag=x.where(A.flag & ~(A.rating == 'BBB')).sum(),
        dict_by=x.sum(by={'cur': 'ccy'}),
        total_of_grouped=by_ccy.sum(),
        two_field=(A.p * x).sum(by=('ccy', 'rating')).sel([('EUR', 'AA'), ('USD', 'AAA')]),
        lad_scaled=x.sum(by='ccy').expand(lad, key='ccy') * m.const(lad, 2.0),
        by_code=x.sum(by='ccy').sel([1]),
    )
    m.compile()
    z = np.zeros(sum(b.n for b in m.blocks.values()))
    z[:ix.n] = xv
    v = {k: e.one().values(z) for k, e in E.items()}
    tot = np.array([(p * xv)[ix['ccy'] == c].sum() for c in range(2)])
    assert np.allclose(v['spread'], np.repeat(tot, 3))
    assert np.allclose(v['spread_w'], np.repeat(tot, 3) * np.tile([1, 2, 3], 2))
    assert np.allclose(v['back'], tot[ix['ccy']])
    assert np.allclose(v['dot_back'], kr.T @ tot[ix['ccy']])
    assert np.allclose(v['arr'], xv * np.arange(ix.n) + 1)
    assert np.allclose(v['mat'], [xv.sum()] * 2)
    coef = (p + 1) - 2 * q + p / 2 + 1 / q - p + np.abs(p) + (p - 1) + (3 - p)
    assert np.isclose(v['attr_math'][0], coef @ xv)
    assert np.isclose(v['rsub'][0], 3 - xv.sum())
    assert np.isclose(v['div'][0], xv.sum() / 2 + (xv / q).sum())
    assert np.isclose(v['bool_arr'][0], xv[::2].sum())
    assert np.isclose(v['flag'][0], xv[ix['flag'] & (ix['rating'] != 3)].sum())
    assert np.isclose(v['total_of_grouped'][0], tot.sum())
    assert E['dict_by'].one().space == 'cur'
    assert E['two_field'].labels == [l for l in ('USD,AAA', 'EUR,AA') if l in E['two_field'].labels]
    assert np.allclose(v['lad_scaled'], 2 * np.repeat([xv[ix['ccy'] == c].sum() for c in (0, 1)], 3))
    assert E['by_code'].labels == ['EUR']
    assert len(x) == ix.n and 'bond[9]' in repr(x) and 'A.p' in repr(A.p)
    assert repr(x <= 1).startswith('Constraint')
    assert 'Block' in repr(m.blocks['x']) and 'Table' in repr(ix) and 'p' in ix
    assert m.decode('#kr', 2) == '2' and m.decode('', 0) == ''


def test_bounds_from_data_and_attributes_and_ranges():
    m, ix, ccys, lad, x = setup()
    m.register(ccys)
    m.register(lad)
    by_ccy = (A.p * x).sum(by='ccy')
    m.subject_to('range_attr', by_ccy.between(A.lo, A.hi))
    m.subject_to('range_data', by_ccy.between(m.const(ccys, 'lo'), m.const(ccys, A.hi) * 2))
    m.subject_to('range_lab', x.sum(by='ccy').expand(lad, key='ccy').between(0.0, None))
    m.subject_to('label_rows', x.sum(by=('ccy', 'rating')) <= m.const(
        'ccy,rating', {('USD', 'AAA'): 9.0, ('EUR', 'AAA'): 9.0, ('USD', 'AA'): 9.0,
                       ('EUR', 'AA'): 9.0, ('USD', 'A'): 9.0, ('EUR', 'A'): 9.0,
                       ('USD', 'BBB'): 9.0, ('EUR', 'BBB'): 9.0}))
    m.subject_to('free_row', x.sum().between(None, None))          # dropped with a note
    m.subject_to('const_ok', m.const(ccys, 1.0) - m.const(ccys, 'lo') <= 5)
    m.maximize(c=x.sum())
    s = m.solve()
    assert s.ok
    r = s.row('range_attr')
    assert np.all(r['activity'] <= ccys['hi'] + 1e-9) and r['labels'] == ['USD', 'EUR']
    assert any('free_row' in n for n in m.notes) and 'const_ok' in m.cons
    assert 'note:' in s.report()
    assert s.eval(x.sum(by='ccy'), labels=True).keys() == {'USD', 'EUR'}


def test_matrix_attributes_with_named_columns():
    rng = np.random.default_rng(2)
    keys = Table('krk', 6, columns=dict(ccy=np.repeat([0, 1], 3), key=np.tile([0, 1, 2], 2)),
                 key=('ccy', 'key'), names=dict(ccy=('USD', 'EUR'), key=('2y', '10y', '30y')))
    ix = Table('h', 5, columns=dict(kr=rng.normal(size=(5, 6))), cols=dict(kr=keys))
    m = Model('k')
    x = m.var('x', ix)
    e = A.kr @ x
    assert e.labels == ['USD,2y', 'USD,10y', 'USD,30y', 'EUR,2y', 'EUR,10y', 'EUR,30y']
    assert e.sel([('EUR', '10y')]).labels == ['EUR,10y']
    assert e.sel(('EUR', '10y')).labels == ['EUR,10y']
    assert e.drop([('USD', '2y')]).one().R == 5
    with pytest.raises(LabelError, match='not a label'):
        m.encode('ccy,key', [(1, 2), (1, 7)])
