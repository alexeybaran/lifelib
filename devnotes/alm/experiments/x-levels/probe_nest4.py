"""L4 probes: collect applied at both levels (Path.collect over k; Trial.collect per trial inside
the path's formulas), on unmodified modelx.  500 bonds, paths 0 and 1, 5 trials per path.

    python probe_nest4.py --runtime live|export [--out results/probe_nest4_<rt>.json]

Variants (each a separate Space pair built on xlmodel's Cells):
  same_key   TrialS[k, b, strat, dummy] reads the SAME collected Space by key:
             {'refs': {'path': PathS[k, strat, method]}}; PathS.solve() calls TrialS.collect.
             The private item's own solve also reads unit_values() (a bracket check) so that the
             path data is needed in both places.
  other_key  TrialD reads a separate durable Space PathD[k] (xlmodel L4 = PathN + TrialD).
  child      Trial as a child Space of Path with collect declared on the static child
             Path.Trial; Path's formula calls Trial.collect(b).
  pass_item  TrialP[path, b, dummy] collected over dummy; Path's formula calls
             TrialP.collect(_space, b): the private item passed as an argument.
For each: answer or exact error, arrays (kernel unit-economics + trial state) alive during and
after, durable items created.
"""
import argparse
import gc
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, 'cells'))
import numpy as np            # noqa: E402
import xlbuild                # noqa: E402
import xlmon                  # noqa: E402
import sbakernels as kern     # noqa: E402

SOLVE = '''def solve():
    chk = float(unit_values()[1].sum())      # the private item needs the path data too
    out = []
    for fr in sweep_fracs:
        out.append({call})
        xlmon.note('trial')
    return (sum(out) + 0.0 * chk, 0.0, len(out))
'''


def build():
    import modelx as mx
    import xlmodel
    import data_cells, path_cells, trial_cells
    strat, params = xlbuild.case_params('cert_kink', 500)
    m = xlmodel.build_model(params, name='XLEV4', layouts=('L1',), paths=(0, 1), sweep=5)
    data, pd = m.Data, m.PathD
    common = {k: getattr(pd, k) for k in ('P', 'T', 'cost', 'step', 'np', 'kern', 'sbadata')}
    prefs = {**common, 'data': data, 'solverlib': pd.solverlib, 'solve_rtol': 1e-6,
             'xlmon': xlmon, 'sweep_fracs': pd.sweep_fracs, 'path_ids': (0, 1)}

    # same_key
    ps = m.new_space_from_module(path_cells, name='PathS', formula=lambda k, strat, method: None,
                                 refs=prefs)
    ts = m.new_space_from_module(trial_cells, name='TrialS',
                                 formula="lambda k, b, strat, method, dummy: {'refs': {'path': PathS[k, strat, method]}}",
                                 refs={**common, 'data': data, 'PathS': ps, 'path': None})
    ts.set_collect(over={'dummy': 'one'}, outputs=xlmodel._trial_outputs)
    ps.TrialS = ts
    ps.new_cells('solve', SOLVE.format(
        call='TrialS.collect(k, fr * pv_liab(), strat, method).sum.min_liq'))
    ps.set_collect(over={'k': 'path_ids'}, outputs=xlmodel._path_outputs)

    # other_key: PathO collected over k, TrialD reads durable PathD[k]
    po = m.new_space_from_module(path_cells, name='PathO', formula=lambda k, strat, method: None,
                                 refs={**prefs, 'TrialD': m.TrialD})
    po.new_cells('solve', SOLVE.format(call='TrialD.collect(k, fr * pv_liab(), strat).sum.min_liq'))
    po.set_collect(over={'k': 'path_ids'}, outputs=xlmodel._path_outputs)

    # child: collect declared on the static child Path.Trial
    pc = m.new_space_from_module(path_cells, name='PathK', formula=lambda k, strat, method: None,
                                 refs=prefs)
    tc = pc.new_space('Trial', formula="lambda b, dummy: {'refs': {'path': pspace}}")
    xlmodel._add_trial_cells(tc, trial_cells)
    tc.new_cells('one', lambda: (0,))
    tc.pspace = pc
    tc.path = None
    for n, x in {**common, 'data': data}.items():
        setattr(tc, n, x)
    declared = None
    try:
        tc.set_collect(over={'dummy': 'one'}, outputs=xlmodel._trial_outputs)
        declared = 'ok'
    except Exception as e:
        declared = type(e).__name__ + ': ' + str(e)
    pc.new_cells('solve', SOLVE.format(call='Trial.collect(fr * pv_liab()).sum.min_liq'))
    pc.set_collect(over={'k': 'path_ids'}, outputs=xlmodel._path_outputs)

    # pass_item: the private item as an argument
    pp = m.new_space_from_module(path_cells, name='PathP', formula=lambda k, strat, method: None,
                                 refs=prefs)
    tp = m.new_space_from_module(trial_cells, name='TrialP',
                                 formula=lambda path, b, strat, dummy: None,
                                 refs={**common, 'data': data})
    tp.set_collect(over={'dummy': 'one'}, outputs=xlmodel._trial_outputs)
    pp.TrialP = tp
    pp.new_cells('solve', SOLVE.format(call='TrialP.collect(_space, fr * pv_liab(), strat).sum.min_liq'))
    pp.set_collect(over={'k': 'path_ids'}, outputs=xlmodel._path_outputs)
    return m, strat, declared


def count_items(m):
    out = {}
    for name in ('PathS', 'PathD', 'PathO', 'PathK', 'PathP', 'TrialS', 'TrialD', 'TrialP'):
        sp = getattr(m, name)
        if hasattr(sp, '_impl'):
            r = sp._impl.collect_runner
            out[name] = (len(sp.itemspaces), len(r.data) if r is not None else None)
        else:
            out[name] = (len(getattr(sp, '_mx_itemspaces', {}) or {}),
                         len(getattr(sp, '_mx_collect_cache', {}) or {}))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--runtime', default='live')
    ap.add_argument('--out')
    a = ap.parse_args()
    kern.TRACK = True
    xlmon.ON = True
    m, strat, declared = build()
    res = {'child_set_collect': declared}
    if a.runtime == 'export':
        import importlib, shutil
        folder = xlbuild.BUILD / 'probe_nest4'
        tag = 'xlev4_' + xlbuild.tag_of({'probe4': 1})[5:]
        shutil.rmtree(folder, ignore_errors=True)
        folder.mkdir(parents=True)
        for f in xlbuild.MODULES:
            shutil.copyfile(os.path.join(HERE, f), folder / f)
        try:
            m.export(folder / tag)
        except Exception as e:
            res['export_error'] = type(e).__name__ + ': ' + str(e)[:500]
            print(res)
            return
        m.close()
        sys.path.insert(0, str(folder))
        m = importlib.import_module(tag).mx_model
    for name in ('same_key', 'other_key', 'child', 'pass_item'):
        space = {'same_key': 'PathS', 'other_key': 'PathO', 'child': 'PathK',
                 'pass_item': 'PathP'}[name]
        kern.reset_tracking()
        xlmon.LOG.clear()
        rec = {}
        try:
            r = getattr(m, space).collect(strat, 3).individual
            rec['ok'] = True
            rec['x'] = {k: v.x for k, v in r.items()}
        except Exception as e:
            rec['ok'] = False
            rec['error'] = (type(e).__name__ + ': ' + str(e))[:900]
        gc.collect()
        rec['arrays_alive_after_each_trial'] = [n for _, _, _, n, _ in xlmon.LOG]
        rec['arrays_alive_after'] = kern.alive()[0]
        rec['items_and_collect_results_after'] = count_items(m)
        res[name] = rec
        print(name, json.dumps(rec)[:900], flush=True)
    if a.out:
        open(a.out, 'w').write(json.dumps({'runtime': a.runtime, 'results': res}, indent=1))


if __name__ == '__main__':
    main()
