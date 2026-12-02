# B4 needs an output path: python B4_lifelib_nested_refs_dump.py out.json (run on base and head, diff)
"""Dump the Reference bindings of nested ItemSpaces in lifelib models and a few values."""
import sys, modelx as mx, lifelib, os, json
lib = '/home/user/lifelib/lifelib/libraries'
out = {}
def dump(space, prefix):
    impl = space._impl
    d = {}
    for name, v in sorted(impl._dynbase_refs.items()):
        try:
            d[name] = repr(v.interface if hasattr(v, 'interface') else v)[:80]
        except Exception as e:
            d[name] = 'ERR ' + type(e).__name__
    out[prefix] = d
    for n, c in impl.named_spaces.items():
        dump(c.interface, prefix + '.' + n)

def run(name, build):
    try:
        m = mx.read_model(os.path.join(lib, name, 'model'), name=name)
        vals = build(m, dump)
        out[name + ':values'] = vals
        m.close()
    except Exception as e:
        out[name + ':error'] = '%s: %s' % (type(e).__name__, str(e)[:300])

def nested(m, dump):
    item = m.OuterProj[1].InnerProj[2]
    dump(item, 'nestedlife.OuterProj[1].InnerProj[2]')
    return [float(m.OuterProj[1].PolsIF_End(t)) for t in range(3)] + [float(item.PolsIF_End(t)) for t in range(2, 6)]

def ifrs(m, dump):
    item = m.OuterProj[1].InnerProj[2]
    dump(item, 'ifrs17sim.OuterProj[1].InnerProj[2]')
    vals = [float(item.PolsIF_End(t)) for t in range(2, 6)]
    pv = item.PV[3] if hasattr(item, 'PV') else None
    try:
        dump(item.PV[3], 'ifrs17sim.OuterProj[1].InnerProj[2].PV[3]')
        vals.append(float(item.PV[3].PV_NetCashflow(3)))
    except Exception as e:
        vals.append('ERR %s %s' % (type(e).__name__, str(e)[:200]))
    try:
        vals.append(float(m.OuterProj[1].PV_NetCashflow(0)))
    except Exception as e:
        vals.append('ERR %s' % type(e).__name__)
    return vals

def s2(m, dump):
    names = [s for s in m.spaces]
    scr = m.SCR_life[0, 1]
    item = scr.Projection['mort']
    dump(item, 'solvency2.SCR_life[0,1].Projection[mort]')
    vals = []
    for c in ('SCR_life',):
        try:
            vals.append(float(scr.SCR_life()))
        except Exception as e:
            vals.append('ERR %s %s' % (type(e).__name__, str(e)[:200]))
    return vals

run('nestedlife', nested)
run('ifrs17sim', ifrs)
run('solvency2', s2)
json.dump(out, open(sys.argv[1], 'w'), indent=1, sort_keys=True)
