"""Task 3 probes: can a formula of the temporary Path item release a finished trial?

    python probe_release.py --runtime live|export|compiled [--out results/probe_release_<rt>.json]

Builds the L2 model (500 bonds, path 0 only, 5 trials) plus one ``solve_<variant>`` Cell per
release attempt, and the L3 model with Cells-argument variants.  Each variant runs the 5 trials
inside Path.collect and samples, after each trial, the kernel arrays alive (a trial's monthly
state is 600 qty arrays).  Records the exact error, the answer and the arrays alive.
"""
import argparse
import json
import os
import sys
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import xlbuild    # noqa: E402
import xlmon      # noqa: E402
import sbakernels as kern   # noqa: E402

LOOP = '''def solve_{name}():
    out = []
    for fr in sweep_fracs:
        bb = fr * pv_liab()
        out.append({value})
        {release}
        xlmon.note('trial')
    return (sum(out), 0.0, len(out))
'''
L2_VARIANTS = {
    'scope': ('Trial[bb].min_liq()', 'pass'),          # let it go out of scope
    'del': ('Trial[bb].min_liq()', 'del Trial[bb]'),
    'clear_at': ('Trial[bb].min_liq()', 'Trial.clear_at(bb)'),
    'clear_items': ('Trial[bb].min_liq()', 'Trial.clear_items()'),
    'del_itemspaces': ('Trial[bb].min_liq()', 'Trial.del_itemspaces()'),
    'uncached_cell': ('tv(bb)', 'pass'),               # tv is an uncached Cells: Trial[bb].min_liq()
    'parent_del': ('Trial[bb].min_liq()', 'del _space.Trial[bb]'),
    'emulated_release': ('Trial[bb].min_liq()', 'xlmon.release_child(Trial, bb)'),
}
L3_VARIANTS = {
    'cells_scope': ('min_liq(bb)', 'pass'),
    'cells_clear': ('min_liq(bb)', 'qty.clear(); cash.clear(); trades.clear()'),
    'cells_clear_at': ('min_liq(bb)', 'qty.clear_at(bb, 600)'),
    'uncached_cells': ('min_liq(bb)', 'pass'),         # qty/cash/trades... made uncached: see below
}


def build(rt):
    import xlmodel
    import modelx as mx
    strat, params = xlbuild.case_params('cert_kink', 500)
    m = xlmodel.build_model(params, name='XLEVP', layouts=('L2', 'L3'), paths=(0,), sweep=5)
    p = m.Path
    p.new_cells('tv', lambda bb: Trial[bb].min_liq())
    p.tv.is_cached = False
    for name, (value, release) in L2_VARIANTS.items():
        p.new_cells('solve_' + name, LOOP.format(name=name, value=value, release=release))
    pc = m.PathC
    for name, (value, release) in L3_VARIANTS.items():
        pc.new_cells('solve_' + name, LOOP.format(name=name, value=value, release=release))
    disp = 'lambda: {%s}[method]()' % ', '.join(
        '%d: solve_%s' % (i, n) for i, n in enumerate(L2_VARIANTS))
    p.solve.formula = disp
    pc.solve.formula = 'lambda: {%s}[method]()' % ', '.join(
        '%d: solve_%s' % (i, n) for i, n in enumerate(L3_VARIANTS))
    return m, strat


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--runtime', default='live')
    ap.add_argument('--out')
    a = ap.parse_args()
    kern.TRACK = True
    xlmon.ON = True
    m, strat = build(a.runtime)
    res = {}
    if a.runtime != 'live':
        import importlib, shutil, pathlib
        folder = xlbuild.BUILD / 'probe_release'
        tag = 'xlevp_' + xlbuild.tag_of({'probe': 1})[5:]
        pkgdir = folder / tag
        if a.runtime == 'export' or not pkgdir.exists():
            shutil.rmtree(folder, ignore_errors=True)
            folder.mkdir(parents=True)
            for f in xlbuild.MODULES:
                shutil.copyfile(os.path.join(HERE, f), folder / f)
            m.export(pkgdir)
        m.close()
        sys.path.insert(0, str(folder))
        if a.runtime == 'compiled':
            pkg = compile_probe(folder, tag)
        else:
            pkg = tag
        m = importlib.import_module(pkg).mx_model
    for space, variants in (('Path', L2_VARIANTS), ('PathC', L3_VARIANTS)):
        for i, name in enumerate(variants):
            if name == 'uncached_cells':
                if a.runtime != 'live':
                    res[name] = {'skipped': 'is_cached is a live-model setting'}
                    continue
                # Only qty: it is a projection of the cached trades(u), so the recursion stays
                # linear.  Making cash/trades uncached too makes the recursion exponential (a first
                # run with cash, trades, cash_before_trades uncached did not finish in minutes).
                m.PathC.qty.is_cached = False
            kern.reset_tracking()
            xlmon.LOG.clear()
            rec = {}
            try:
                r = getattr(m, space).collect(strat, i).individual[0]
                rec['ok'] = True
                rec['x'] = r.x
            except Exception as e:
                rec['ok'] = False
                rec['error'] = (type(e).__name__ + ': ' + str(e))[:700]
            rec['arrays_alive_after_each_trial'] = [n for _, _, _, n, _ in xlmon.LOG]
            rec['arrays_alive_after'] = kern.alive()[0]
            res[name] = rec
            print(name, json.dumps(rec)[:600], flush=True)
    out = {'runtime': a.runtime, 'results': res}
    if a.out:
        open(a.out, 'w').write(json.dumps(out, indent=1))


def compile_probe(folder, tag):
    import subprocess, pathlib
    so = list((folder / (tag + '_cy')).glob('_mx_classes*.so'))
    if not so:
        sample = folder / 'sample.py'
        sample.write_text('import sys\nsys.setrecursionlimit(20_000)\nfrom %s import mx_model as m\n'
                          'for i in range(%d):\n    try:\n        m.Path.collect(0, i)\n'
                          '    except Exception as e:\n        print("sample", i, repr(e)[:200])\n'
                          'for i in range(%d):\n    try:\n        m.PathC.collect(0, i)\n'
                          '    except Exception as e:\n        print("sample C", i, repr(e)[:200])\n'
                          % (tag, len(L2_VARIANTS), len(L3_VARIANTS) - 1))
        (folder / 'spec.py').write_text(repr({'cells_param_size': {'u': 601}, 'spaces': {
            'Path': {'cells': {'unit_receipts': {'return_type': 'object'},
                               'unit_values': {'return_type': 'object'}}},
            'PathC': {'cells': {'unit_receipts': {'return_type': 'object'},
                                'unit_values': {'return_type': 'object'}}}}}) + '\n')
        entry = ('import sys, threading\nsys.setrecursionlimit(20_000)\n'
                 'threading.stack_size(268_435_455)\n'
                 'from modelx_cython.cli import entry_point_main\n'
                 "sys.argv[0] = 'modelx_cython'\nentry_point_main()\n")
        with open(folder / 'compile.log', 'w') as log:
            subprocess.run([sys.executable, '-c', entry, tag, '--sample', 'sample.py', '--spec',
                            'spec.py', '--log-level', 'INFO'], cwd=folder, stdout=log,
                           stderr=subprocess.STDOUT)
    return tag + '_cy'


if __name__ == '__main__':
    main()
