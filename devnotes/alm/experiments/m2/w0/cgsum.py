"""Summary of results/cg/*.json (cg_all.sh): per region Ir, watched Python C-API calls (section 7
list), calls into Python other than OpenBLAS's ddot.  usage: python cgsum.py TAG ... -> results/cg_summary.json"""
import json, sys, glob, os
os.chdir('/home/user/alm_build/m2-w0/devnotes/alm/experiments/m2/w0/results/cg')
REG = ['path','link_path','first_item','first_m0','first_m1','repeat_item','repeat_m0','repeat_m1']
out = {}
for tag in sys.argv[1:]:
    for r in REG:
        f = f'{tag}.{r}.json'
        if not os.path.exists(f): continue
        d = json.load(open(f))
        w = {k: v for k, v in d['watched'].items() if v}
        ip = {k: v for k, v in d['into_python'].items() if v and 'ddot' not in k}
        ddot = sum(v for k, v in d['into_python'].items() if 'ddot' in k)
        # watched calls made from compiled model / kernel code (not the interpreter's own frames)
        comp = {k: v for k, v in d['watched_callers'].items() if v and '_PyEval' not in k.split(' <- ')[1] and 'Py' not in k.split(' <- ')[1][:3]}
        out[f'{tag}.{r}'] = dict(Ir=d['total_ir'], watched=d['watched_total'], into_python_ex_ddot=sum(ip.values()), ddot=ddot, into=ip, watched_by=w)
        print(f"{tag:12} {r:12} Ir {d['total_ir']:>13,} watched {d['watched_total']:>9,} into_py(ex ddot) {sum(ip.values()):>9,} ddot {ddot:>6}  {dict(list(ip.items())[:6]) if r.endswith(('m1','m0','item')) else ''}")
json.dump(out, open('/home/user/alm_build/m2-w0/devnotes/alm/experiments/m2/w0/results/cg_summary.json', 'w'), indent=1)
