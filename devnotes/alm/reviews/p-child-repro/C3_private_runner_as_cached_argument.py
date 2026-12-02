"""Part C: deleting a Direct item that supplied inputs; renaming; private runner as an argument."""
import gc, modelx as mx
from modelx.core.collect import frame_of, BoundCollectRunner

def build():
    m = mx.new_model()
    Path = m.new_space('Path', formula='lambda k: None', refs={'ks': (1, 2)})
    Path.new_cells('u', 'lambda: 1.0 * k')
    Path.new_cells('solve', 'lambda: Trial.collect(1.0).sum.v')
    Path.set_collect(over={'k': 'ks'}, outputs=lambda: {'sum': {'s': solve()}})
    Trial = Path.new_space('Trial', formula='lambda b, j: None', refs={'P': Path, 'js': (0, 1)})
    Trial.new_cells('v', 'lambda: P.u() * b + j')
    Trial.set_collect(over={'j': 'js'}, outputs=lambda: {'sum': {'v': v()}})
    R = m.new_space('R'); R.new_cells('g', 'lambda fn: 1.0')
    return m

print('--- delete a Direct nested item whose input private items read')
m = build()
m.Path[2].Trial[1.0, 0].v[()] = 100.0
a = (m.Path.collect().sum.s, m.Path[2].Trial.collect(1.0).sum.v)
del m.Path[2].Trial[1.0, 0]
b = (m.Path.collect().sum.s, m.Path[2].Trial.collect(1.0).sum.v)
f = build(); c = (f.Path.collect().sum.s, f.Path[2].Trial.collect(1.0).sum.v)
print('with input', a, 'after del', b, 'fresh', c, 'OK' if b == c else 'STALE')

print('--- rename the child Space, then edit it')
m = build()
x = (m.Path.collect().sum.s, m.Path[2].Trial.collect(1.0).sum.v)
try:
    m.Path.Trial.rename('Trial2')
    m.Path.solve.formula = 'lambda: Trial2.collect(1.0).sum.v'
    m.Path.Trial2.v.formula = 'lambda: P.u() * b + 10 * j'
    y = (m.Path.collect().sum.s, m.Path[2].Trial2.collect(1.0).sum.v)
    print('after rename+edit', y)
except Exception as e:
    print('rename raises', type(e).__name__, str(e)[:120])

print('--- the private runner as an argument of a durable Cells')
m = build()
m.Path.solve.formula = 'lambda: R.g(Trial.collect) + Trial.collect(1.0).sum.v'
m.Path.R = m.R
try:
    print('collect', m.Path.collect().sum.s)
except Exception as e:
    print('raises', type(e).__name__, str(e).splitlines()[1][:100])
keys = list(m.R.g._impl.data)
print('durable R.g keys:', keys)
gc.collect()
print('private BoundCollectRunner alive:', sum(1 for o in gc.get_objects() if isinstance(o, BoundCollectRunner) and frame_of(o) is not None))
