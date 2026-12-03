"""Platform gap (modelx export): a Reference reassigned on the model after an ItemSpace was
made is not seen by that item -- not even by a Cell first computed after the assignment.
Live modelx gives the new value.  FW-1 met it in its compile sample: ``Path[0]`` was made by
the core's sample, ``Path.sba_keys = ()`` was assigned later, and ``Path[0].collect_outputs()``
then ran six W1 funding solves (346 s, +2.2 GB; under the tracer the compile was killed for
memory).  X-PREM reported the same on the baseline ("reassigning the Reference is silently
ignored").  usage: python repro_export_stale_reference.py DIR"""
import importlib
import sys
from pathlib import Path

import modelx as mx


def build():
    m = mx.new_model('StaleRef')
    s = m.new_space('S', formula=lambda i: None)
    s.r = 1
    s.new_cells('f', lambda: r)
    s.new_cells('g', lambda: r * 10)
    return m


def check(m, label):
    a = m.S[0].f()           # item made, f computed with r = 1
    m.S.r = 2                # reassign on the model
    g = m.S[0].g()           # g first computed after the assignment
    f_new = m.S[1].f()       # a new item
    print(f'{label}: S[0].f={a}  S[0].g={g} (expect 20)  S[1].f={f_new} (expect 2)')
    return g, f_new


if __name__ == '__main__':
    folder = Path(sys.argv[1] if len(sys.argv) > 1 else '/tmp/stale_ref').resolve()
    folder.mkdir(parents=True, exist_ok=True)
    m = build()
    live = check(m, 'live  ')
    m.close()
    m = build()
    m.export(folder / 'stale_ref_pkg')
    m.close()
    sys.path.insert(0, str(folder))
    em = importlib.import_module('stale_ref_pkg').mx_model
    exp = check(em, 'export')
    print('GAP REPRODUCED' if exp != live else 'no gap: export == live')
