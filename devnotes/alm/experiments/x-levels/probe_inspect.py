"""(d) Inspection after an L2 solve (live, 500 bonds, 2 paths): open Path[k].Trial[b] directly,
then delete the direct item.  Does either step invalidate or recompute the durable collect
result?  What does the direct item retain?"""
import gc
import json
import sys
import os
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import xlbuild, xlmodel, sbakernels as kern   # noqa: E402

kern.TRACK = True
strat, params = xlbuild.case_params('cert_kink', 500)
m = xlmodel.build_model(params, layouts=('L2',), paths=(0, 1))
out = {}
r = m.Path.collect(strat, 2).individual
x0 = r[0].x
runner = m.Path._impl.collect_runner
out['after_solve'] = {'collect_results': len(runner.data), 'arrays': kern.alive(),
                      'graph_nodes': len(m._impl.tracegraph)}
t = m.Path[0, strat, 2].Trial[x0]
out['min_liq_at_answer'] = t.min_liq()
out['cash_1_12_24'] = [t.cash(u) for u in (1, 12, 24)]
gc.collect()
out['after_open_trial'] = {'collect_results': len(runner.data), 'arrays': kern.alive(),
                           'Path_items': len(m.Path.itemspaces),
                           'Trial_items_in_Path0': len(m.Path[0, strat, 2].Trial.itemspaces),
                           'graph_nodes': len(m._impl.tracegraph)}
del m.Path[0, strat, 2].Trial[x0]
gc.collect()
out['after_del_trial'] = {'collect_results': len(runner.data), 'arrays': kern.alive()}
del m.Path[0, strat, 2]
gc.collect()
out['after_del_path_item'] = {'collect_results': len(runner.data), 'arrays': kern.alive(),
                              'Path_items': len(m.Path.itemspaces)}
# reading the collect result again: cached?
import time
t0 = time.perf_counter()
m.Path.collect(strat, 2)
out['collect_reread_s'] = time.perf_counter() - t0
print(json.dumps(out, indent=1, default=float))
open(os.path.join(HERE, 'results', 'probe_inspect_live.json'), 'w').write(json.dumps(out, indent=1, default=float))
