"""Part A: calling a bound Cells of a released item evaluates it as a durable
Cells: its node goes into the trace graph and onto the durable collect node."""
import modelx as mx
from modelx.core.collect import frame_of

m = mx.new_model()
Path = m.new_space('Path', formula='lambda k: None', refs={'ids': (1, 2)})
Path.new_cells('solve', """def solve():
    f = Trial[1.0].const
    v = f()
    del Trial[1.0]
    return v + f()""")
Path.set_collect(over={'k': 'ids'}, outputs=lambda: {'individual': {'s': solve()}})
Trial = Path.new_space('Trial', formula="lambda b: None")
Trial.new_cells('const', 'lambda: 21.0')
r = Path.collect()
print('result', {k: v.s for k, v in r.individual.items()})
bad = [n for n in m._impl.tracegraph.nodes if frame_of(n[0]) is not None]
print('private/released nodes in durable trace graph:', bad)
for n in bad:
    print('  succ:', list(m._impl.tracegraph.successors(n)), 'data:', n[0].data)
try:
    m._impl._check_sanity(); print('sanity ok')
except Exception as e:
    print('sanity', type(e).__name__, e)
# now edit the formula and recompute
Trial.const.formula = 'lambda: 1.0'
r = Path.collect()
print('after edit', {k: v.s for k, v in r.individual.items()})
