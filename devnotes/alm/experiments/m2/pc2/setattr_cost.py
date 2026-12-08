"""PC3 cost: the exported runtime's BaseSpace.__setattr__ runs on every attribute set (ItemSpace
creation copies References and parameters; a Cell without parameters stores its value and flag).
Export with the modelx on PYTHONPATH, then time 20,000 ItemSpaces each computing two Cells
without parameters and one with, minimum of 5 fresh instances.
  python setattr_cost.py DIR TAG"""
import importlib
import json
import sys
import time
from pathlib import Path

import modelx as mx

d, tag = Path(sys.argv[1]).resolve(), sys.argv[2]
name = 'SetAttr' + tag
m = mx.new_model(name)
s = m.new_space('S', formula=lambda i: None)
s.a, s.b, s.c = 1.0, 2.0, 3.0
s.new_cells('g', lambda: a * i + b)
s.new_cells('h', lambda: g() * c)
s.new_cells('f', lambda t: h() + t)
mx.export_model(m, d / (name + '_nomx'))
m.close()
sys.path.insert(0, str(d))
mod = importlib.import_module(name + '_nomx')
cls = type(mod.mx_model)
best = []
for _ in range(5):
    e = cls()
    S = e.S
    t0 = time.perf_counter()
    x = 0.0
    for i in range(20000):
        it = S[i]
        x += it.h() + it.f(1)
    best.append(time.perf_counter() - t0)
sysmod = importlib.import_module(name + '_nomx._mx_sys')
print(json.dumps(dict(tag=tag, modelx=mx.__file__, min_s=min(best),
                      us_per_item=min(best) / 20000 * 1e6,
                      has_hook='__setattr__' in vars(sysmod.BaseSpace))))
