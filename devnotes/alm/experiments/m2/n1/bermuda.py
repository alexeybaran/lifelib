"""The Bermuda solve's 8 trials (f10's amounts, results/b_sequence.json) as ItemSpace items.

usage: python bermuda.py ref N              -> /root/alm_build/m2/n1/bermuda_ref_{N}.npz
       quiet-run taskset -c 3 python bermuda.py time FORM N   -> results/bermuda.jsonl
Trial j is item Run[5 + j] (integer index; the amount is read from the Reference amounts).  The
solver's choice of the next amount is not modelled: the amounts are f10's recorded sequence.
Each trial's monthly cash (reporting currency) and value are compared with ref.py run with the
same amount (f8's table host).
"""
import json, os, resource, sys, time
import numpy as np
import run_model as rm

mode, *a = sys.argv[1:]
B = rm.B_SEQ
if mode == 'ref':
    n = int(a[0])
    import ref

    path, spec, S, mis, info = ref.setup(n)
    nk = ref.nhost.load()
    out = {}
    for j, b in enumerate(B):
        r = ref.run(path, spec, S, mis, nk, b=b, checks=False, record=False)
        out[f'cash{j}'] = np.array([x['cash_rep'] for x in r['months']])
        out[f'value{j}'] = np.array([x['value'] for x in r['months']])
    np.savez(f'/root/alm_build/m2/n1/bermuda_ref_{n}.npz', **out)
    print('ref done', n)
    sys.exit()
form, n = a[0], int(a[1])
R = np.load(f'/root/alm_build/m2/n1/bermuda_ref_{n}.npz')
load = os.getloadavg()
m, tb, t_path, _ = rm.load(form, 'cy', n)
trials = []
t_all = time.perf_counter()
for j in range(len(B)):
    s, cr, v, tm = rm.one(m, 5 + j)
    tm.update(trial=j, b=B[j], end_value=float(v[-1]),
              cash_months_differing=int(np.sum(cr != R[f'cash{j}'])),
              value_months_differing=int(np.sum(v != R[f'value{j}'])),
              value_maxrel=float(np.max(np.abs(v - R[f'value{j}']) / np.abs(R[f'value{j}']))))
    trials.append(tm)
total = time.perf_counter() - t_all
res = dict(form=form, n=n, build=rm.TAG, loadavg_start=load, path_s=t_path, total_s=total,
           trials=trials, maxrss_mb=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024)
with open(rm.HERE / 'results' / 'bermuda.jsonl', 'a') as f:
    f.write(json.dumps(res) + '\n')
print(json.dumps(dict(form=form, n=n, total=round(total, 3),
                      trials=[round(x['wall_s'], 4) for x in trials],
                      differing=[x['value_months_differing'] for x in trials],
                      maxrel=max(x['value_maxrel'] for x in trials))))
