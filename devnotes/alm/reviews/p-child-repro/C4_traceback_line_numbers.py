"""Formula traceback line numbers: Direct vs collect vs nested collect (multi-line formulas)."""
import modelx as mx

def _outputs():
    x = 0
    return {'sum': {'v': v()}}        # line 3

def _v():
    a = 1
    b2 = 2
    return w() + a + b2               # line 4

def _w():
    a = 1
    b2 = 2
    c = 3
    return 1 / j                      # line 5

def _solve():
    z = 0
    return Trial.collect(1.0).sum.v   # line 3

def _pouts():
    return {'sum': {'s': solve()}}    # line 2

m = mx.new_model()
Path = m.new_space('Path', formula='lambda k: None', refs={'ks': (1,)})
Path.new_cells('solve', _solve)
Path.set_collect(over={'k': 'ks'}, outputs=_pouts)
Trial = Path.new_space('Trial', formula='lambda b, j: None', refs={'js': (0, 1)})
Trial.new_cells('v', _v); Trial.new_cells('w', _w)
Trial.set_collect(over={'j': 'js'}, outputs=_outputs)
T1 = m.new_space('T1', formula='lambda j: None', refs={'js': (0, 1)})
T1.new_cells('v', _v); T1.new_cells('w', _w)
T1.set_collect(over={'j': 'js'}, outputs=_outputs)
def show(label, f):
    try: f()
    except Exception as e:
        s = str(e); print('==', label); print(s[s.find('Formula traceback') + 18:s.find('Formula source')].strip())
show('Direct T1[0].v() [expect v line 4, w line 5]', lambda: m.T1[0].v())
show('T1.collect() [expect outputs 3, v 4, w 5]', lambda: m.T1.collect())
show('Path.collect() nested [expect outputs 2, solve 3, inner outputs 3, v 4, w 5]', lambda: m.Path.collect())
