import gc, tracemalloc, modelx as mx
from modelx.core.collect import _CollectFrame
def mem(): gc.collect(); return tracemalloc.get_traced_memory()[0]
def _solve():
    m0 = mem()
    for bb in range(N):
        Trial[bb].resid(); del Trial[bb]
    return (mem() - m0) / N
def run(n, clear_visited):
    global N
    m = mx.new_model()
    Path = m.new_space('Path', formula='lambda k: None', refs={'ids': (1,), 'mem': mem, 'N': n})
    Path.new_cells('solve', _solve)
    Path.set_collect(over={'k': 'ids'}, outputs=lambda: {'individual': {'b': solve()}})
    Trial = Path.new_space('Trial', formula='lambda b: None')
    Trial.new_cells('resid', 'lambda: b * 2.0')
    for i in range(20): Trial.new_cells('c%d' % i, 'lambda: b')
    orig = _CollectFrame.release_item
    if clear_visited:
        def patched(self, item):
            orig(self, item)
            self._visited = {o for o in self._visited if getattr(o, 'parent', None) is not None and getattr(o.parent, '_collect_frame', None) is None or o.parent in self.spaces}
        _CollectFrame.release_item = patched
    tracemalloc.start()
    r = m.Path.collect().individual[1].b
    tracemalloc.stop(); _CollectFrame.release_item = orig; m.close()
    return r
print('bytes retained per released trial (20 Cells, values freed): %.0f' % run(300, False))
print('same with _visited pruned on release (sketch of the fix): %.0f' % run(300, True))
