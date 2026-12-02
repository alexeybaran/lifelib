"""Part A: `del Trial[b]` for a Space formula with a default parameter: live vs export."""
import sys, importlib, tempfile, modelx as mx
tmp = tempfile.mkdtemp(prefix='pchild_rev_'); sys.path.insert(0, tmp)
m = mx.new_model('D')
Path = m.new_space('Path', formula='lambda k: None', refs={'ks': (1,)})
Path.new_cells('solve', 'lambda: (Trial[1.0].v(), Trial.__delitem__(1.0), Trial[1.0].v())[2]')
Path.set_collect(over={'k': 'ks'}, outputs=lambda: {'sum': {'s': solve()}})
Trial = Path.new_space('Trial', formula='lambda b, scen=0: None')
Trial.new_cells('v', 'lambda: b + scen')
print('live  ', m.Path.collect().sum.s)
m.export(tmp + '/dpkg'); e = importlib.import_module('dpkg').mx_model
try:
    print('export', e.Path.collect().sum.s)
except Exception as ex:
    print('export raises', type(ex).__name__, ex)
