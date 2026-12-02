"""Export probes: Part A edge cases, private runner argument, Direct nested collect on workers."""
import sys, importlib, itertools, tempfile, threading, time
import modelx as mx
from modelx.export import _mx_sys
tmp = tempfile.mkdtemp(prefix='pchild_rev_')
sys.path.insert(0, tmp)
_n = itertools.count()

def export(m, **kw):
    name = 'rev_pkg_%d' % next(_n)
    m.export(tmp + '/' + name, **kw)
    return importlib.import_module(name).mx_model

def base_model(solve_src):
    m = mx.new_model('E')
    Path = m.new_space('Path', formula='lambda k: None', refs={'ks': (1, 2)})
    Path.new_cells('u', 'lambda: 1.0 * k')
    Path.new_cells('tr', 'lambda b: Trial[b]')
    Path.new_cells('solve', solve_src)
    Path.set_collect(over={'k': 'ks'}, outputs=lambda: {'sum': {'s': solve()}})
    Trial = Path.new_space('Trial', formula='lambda b, j=0: None', refs={'P': Path, 'js': (0, 1)})
    Trial.new_cells('v', 'lambda: P.u() * b + j')
    Trial.new_cells('selfdel', 'lambda: (P.dropit(b), v())[1]')
    Path.new_cells('dropit', 'lambda b: Trial.__delitem__((b, 0))')
    Trial.set_collect(over={'j': 'js'}, outputs=lambda: {'sum': {'v': v()}})
    R = m.new_space('R'); R.new_cells('g', 'lambda fn: 1.0')
    Path.R = R
    return m

def run(label, solve_src):
    for rt in ('live', 'export'):
        m = base_model(solve_src)
        try:
            obj = m if rt == 'live' else export(m)
            r = obj.Path.collect().sum.s
            print('%-26s %-6s OK %r  private_roots_left=%d' % (label, rt, r, len(_mx_sys._PRIVATE_ROOTS)))
        except Exception as e:
            msg = str(e).strip().splitlines()
            msg = [l for l in msg if 'Error' in l][:1] or msg[:1]
            print('%-26s %-6s RAISES %s %s' % (label, rt, type(e).__name__, msg[0][:110]))
        m.close()

run('reread after del', 'lambda: Trial[1.0].v() + (Trial.__delitem__(1.0), Trial[1.0].v())[1]')
run('cells holds item', 'lambda: tr(1.0).v() + (Trial.__delitem__(1.0), tr(1.0).v())[1]')
run('bound method after del', 'lambda: (lambda f: (Trial.__delitem__(1.0), f())[1])(Trial[1.0].v)')
run('del item being calculated', 'lambda: Trial[2.0].selfdel()')
run('private runner as arg', 'lambda: R.g(Trial.collect) + Trial.collect(1.0).sum.v')

# Direct nested collect on workers (free-threaded only)
if not getattr(sys, '_is_gil_enabled', lambda: True)():
    def wm():
        m = mx.new_model('W')
        Path = m.new_space('Path', formula='lambda k: None', refs={'ks': (1, 2)})
        Path.new_cells('u', 'lambda: sum(i * 1e-9 for i in range(20000)) + k')
        Path.new_cells('solve', 'lambda: Trial.collect(1.0).sum.v')
        Path.set_collect(over={'k': 'ks'}, outputs=lambda: {'sum': {'s': solve()}})
        Trial = Path.new_space('Trial', formula='lambda b, j: None', refs={'P': Path, 'js': tuple(range(32))})
        Trial.new_cells('v', 'lambda: P.u() * b + j')
        Trial.set_collect(over={'j': 'js'}, outputs=lambda: {'sum': {'v': v()}, 'individual': {'v': v()}})
        return m
    m = wm(); live = m.Path[2].Trial.collect(1.0).sum.v; m.close()
    for locked in (None, ['Path']):
        for rep in range(5):
            m = wm(); e = export(m, locked_spaces=locked); m.close()
            e._mx_collect_workers = 4
            try:
                r = e.Path[2].Trial.collect(1.0).sum.v
                print('direct nested on 4 workers locked=%s rep %d: %r (live %r) %s' % (locked, rep, r, live, 'EQUAL' if r == live else 'DIFF'))
            except Exception as ex:
                print('direct nested on 4 workers locked=%s rep %d RAISES %s %s' % (locked, rep, type(ex).__name__, str(ex)[:150]))
