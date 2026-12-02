"""Part A export: the driver deletes a Direct item that a durable cached Cells returned."""
import sys, importlib, tempfile, modelx as mx
tmp = tempfile.mkdtemp(); sys.path.insert(0, tmp)
m = mx.new_model('DD')
Path = m.new_space('Path', formula='lambda k: None', refs={'ks': (1, 2)})
Path.new_cells('u', 'lambda: 1.0 * k')
Path.set_collect(over={'k': 'ks'}, outputs=lambda: {'sum': {'u': u()}})
Trial = Path.new_space('Trial', formula='lambda b: None', refs={'P': Path})
Trial.new_cells('v', 'lambda: P.u() * b')
R = m.new_space('R', refs={'Path': Path}); R.new_cells('get', 'lambda: Path[2]')
m.export(tmp + '/ddpkg'); e = importlib.import_module('ddpkg').mx_model
print('before del:', e.R.get().Trial[3.0].v())
del e.Path[2]
try:
    print('after del, cached R.get() still used:', e.R.get().Trial[4.0].v())
except Exception as ex:
    print('after del, cached R.get() raises', type(ex).__name__, ex)
