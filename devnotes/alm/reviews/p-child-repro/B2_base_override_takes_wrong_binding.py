"""Part B: an item whose Space formula returns {'base': Alt} takes the counterpart's binding
of a same-named Reference, even though Alt's own Reference names another Space."""
import modelx as mx
m = mx.new_model()
Path = m.new_space('Path', formula='lambda k: None')
Other = Path.new_space('Other'); Other.new_cells('who', 'lambda: "Other %s" % k')
Path.new_cells('who', 'lambda: "Path %s" % k')
Alt = Path.new_space('Alt', refs={'P': Other})          # Alt.P names Path.Other
Alt.new_cells('who', 'lambda: P.who()')
Trial = Path.new_space('Trial', formula="lambda b: {'base': AltS}", refs={'P': Path})   # Trial.P names Path
Trial.set_ref('AltS', Alt, refmode='absolute')
Trial.new_cells('who', 'lambda: P.who()')
print('Path[1].Alt.who()       =', m.Path[1].Alt.who())
try:
    print('Path[1].Trial[0].who()  =', m.Path[1].Trial[0].who(), '  P ->', m.Path[1].Trial[0]._impl._dynbase_refs['P'])
except Exception as e:
    print('Path[1].Trial[0].who() raises', type(e).__name__, str(e).strip().splitlines()[1][:100])
import sys, tempfile, importlib
tmp = tempfile.mkdtemp(); sys.path.insert(0, tmp)
try:
    m.export(tmp + '/b4pkg'); e = importlib.import_module('b4pkg').mx_model
    print('export Path[1].Trial[0].who() =', e.Path[1].Trial[0].who())
except Exception as ex:
    print('export raises', type(ex).__name__, str(ex)[:150])
