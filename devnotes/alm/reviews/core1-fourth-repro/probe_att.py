from common import *
P = m.Path[0]; R = P.Run[1]
b = R.cohort(12)
print(type(b), [a for a in dir(b) if not a.startswith('__')][:80])
print(type(b.book), b.sa.keys() if hasattr(b, 'sa') else None)
k = 25
print(b.contracts[k])
print(R.csa_ccy(), m.Universe.csas)
v = R.val(12, 11)
print(type(v), [a for a in dir(v) if not a.startswith('_')])
ctx = P.ctx(11)
print('ctx date', ctx.date, 'as_of', ctx.as_of, 'fx_today', [ctx.fx_today(i) for i in range(2)])
Rm = R.cohort_R(12)
print(type(Rm), getattr(Rm, 'shape', None), [a for a in dir(Rm) if not a.startswith('_')][:30])
