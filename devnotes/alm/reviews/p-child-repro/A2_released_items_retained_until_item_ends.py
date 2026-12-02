"""Part A: released items stay reachable from the frame's _visited set until the outer item ends."""
import gc, modelx as mx
from modelx.core.dynamic import ItemSpaceImpl

def count_trials():
    gc.collect()
    return sum(1 for o in gc.get_objects() if isinstance(o, ItemSpaceImpl) and o._dynbase.name == 'Trial')

def _solve():
    for bb in range(200):
        Trial[bb].resid()
        del Trial[bb]
    return float(count_trials())

m = mx.new_model()
Path = m.new_space('Path', formula='lambda k: None', refs={'ids': (1,), 'count_trials': count_trials})
Path.new_cells('solve', _solve)
Path.set_collect(over={'k': 'ids'}, outputs=lambda: {'individual': {'alive': solve()}})
Trial = Path.new_space('Trial', formula='lambda b: None')
Trial.new_cells('resid', 'lambda: b * 2.0')
for i in range(20):
    Trial.new_cells('c%d' % i, 'lambda: b')
r = m.Path.collect()
print('released Trial items still alive at the end of the outer item:', r.individual[1].alive)
print('after collect:', count_trials())
