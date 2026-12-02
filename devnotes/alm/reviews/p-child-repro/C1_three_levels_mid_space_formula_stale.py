"""Part C: at three levels, editing the Space formula of the MIDDLE Space leaves the durable
V[1].Path[2].Trial.collect(b) silently stale (the N7 guard only checks Trial's own formula),
while V[1].Path.collect() raises the N7 error. Expected: the fresh-model value, or the N7 error."""
import modelx as mx

def build():
    m = mx.new_model()
    V = m.new_space('V', formula='lambda d: None')
    Path = V.new_space('Path', formula="lambda k: {'refs': {'pw': 1.0}}", refs={'pw': 0.0, 'ks': (1, 2)})
    Path.new_cells('u', 'lambda: k * pw')
    Path.set_collect(over={'k': 'ks'}, outputs=lambda: {'sum': {'u': u()}})
    Trial = Path.new_space('Trial', formula='lambda b, j: None', refs={'P': Path, 'js': (0, 1)})
    Trial.new_cells('v', 'lambda: P.u() * b + j')
    Trial.set_collect(over={'j': 'js'}, outputs=lambda: {'sum': {'v': v()}})
    return m

def edit(m):
    m.V.Path.formula = lambda k: {'refs': {'pw': 3.0}}

m = build()
print('before edit  V[1].Path[2].Trial.collect(1.0) =', m.V[1].Path[2].Trial.collect(1.0).sum.v)
edit(m)
after = m.V[1].Path[2].Trial.collect(1.0).sum.v
f = build(); edit(f)
fresh = f.V[1].Path[2].Trial.collect(1.0).sum.v
print('after edit   V[1].Path[2].Trial.collect(1.0) =', after, '  fresh model =', fresh, '  ->', 'OK' if after == fresh else 'STALE')
try:
    m.V[1].Path.collect()
    print('V[1].Path.collect() computed')
except Exception as e:
    print('V[1].Path.collect() raises', type(e).__name__, '(N7 guard)')
