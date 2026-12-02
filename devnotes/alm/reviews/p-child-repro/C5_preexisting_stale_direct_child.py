"""Pre-existing: a Direct item of a child of a Direct item keeps the old Space formula."""
import modelx as mx
m = mx.new_model()
V = m.new_space('V', formula='lambda d: None')
Path = V.new_space('Path', formula="lambda k: {'refs': {'pw': 1.0}}", refs={'pw': 0.0})
Path.new_cells('u', 'lambda: k * pw')
print('before', m.V[1].Path[2].u())
Path.formula = lambda k: {'refs': {'pw': 3.0}}
print('after edit V[1].Path[2].u() =', m.V[1].Path[2].u(), ' (fresh model gives 6.0)')
