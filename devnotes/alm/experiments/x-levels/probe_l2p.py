"""Usage: probe_l2p.py [pspace.|_space._parent._parent.]
Does the L2p form (Trial formula returns None; Trial Cells read pspace.X() directly) give the
same answers in live modelx and in the export?  500 bonds, paths 0 and 1, bisection."""
import inspect, json, os, shutil, sys, importlib
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, 'cells'))
import xlbuild, xlmodel, trial_cells
ACC = sys.argv[1] if len(sys.argv) > 1 else 'pspace.'
TAGS = {'pspace.': 'l2p_small', '_space._parent._parent.': 'l2pp_small'}
strat, params = xlbuild.case_params('cert_kink', 500)
m = xlmodel.build_model(params, name='XLEVP2S', layouts=('L2',), paths=(0, 1))
t = m.Path.Trial
t.formula = lambda b: None
del t.path
for name, f in inspect.getmembers(trial_cells, inspect.isfunction):
    if f.__module__ == 'trial_cells' and name in t.cells:
        t.cells[name].formula = inspect.getsource(f).replace('path.', ACC)
out = {}
try:
    out['live'] = {k: (r.x, r.nfev) for k, r in m.Path.collect(strat, 0).individual.items()}
except Exception as e:
    out['live'] = 'ERR ' + (type(e).__name__ + ': ' + str(e))[:600]
d = xlbuild.BUILD / ('probe_' + TAGS[ACC])
shutil.rmtree(d, ignore_errors=True); d.mkdir(parents=True)
for f in xlbuild.MODULES:
    shutil.copyfile(os.path.join(HERE, f), d / f)
m.export(d / TAGS[ACC]); m.close()
sys.path.insert(0, str(d))
em = importlib.import_module(TAGS[ACC]).mx_model
try:
    out['export'] = {k: (r.x, r.nfev) for k, r in em.Path.collect(strat, 0).individual.items()}
except Exception as e:
    out['export'] = 'ERR ' + (type(e).__name__ + ': ' + str(e))[:600]
print(json.dumps(out, indent=1))
open(os.path.join(HERE, 'results', 'probe_' + TAGS[ACC] + '.json'), 'w').write(json.dumps(out, indent=1))
