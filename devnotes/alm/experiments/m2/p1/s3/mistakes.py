"""Typical mistakes in arrangements (i) bases and (ii) copy, run as the user runs a script;
stderr kept in results/mistakes/.  Run from this directory:
PYTHONPATH=.:../s2:../s1:../s1/user python mistakes.py"""
import json
import os
import subprocess
import sys

OUT = 'results/mistakes'
os.makedirs(OUT, exist_ok=True)
COMMON = {
    'wrong_column': ("res = ", "R1.by = 'clss'\nres = "),
    'policy_shape': ("res = ", "import stubcore as core\nfrom mistake_code import sweep_bad\n"
                     "R1.between = [core.prorata_funding, sweep_bad]\nres = "),
    'missing_input': ("R1.liab_file = '../s1/data/liab.npy'\n", ''),
}
CASES = {'bases': dict(COMMON, forgot_refs=("m.import_module(b, refs=b.REFS)", "m.import_module(b)")),
         'copy': dict(COMMON, forgot_refs=(", refs=AllInOne.REFS", ''))}
rec = {}
for opt, cases in CASES.items():
    text = open(f'user/{opt}/r1.py').read()
    for case, (old, new) in cases.items():
        assert text.count(old) == 1, (opt, case)
        path = f'{OUT}/{opt}_{case}.py'
        open(path, 'w').write(text.replace(old, new))
        env = dict(os.environ, PYTHONPATH=os.getcwd() + ':' + os.environ['PYTHONPATH'])
        p = subprocess.run([sys.executable, '-W', 'ignore', path], capture_output=True, text=True,
                           env=env, stdin=subprocess.DEVNULL, timeout=120)
        open(f'{OUT}/{opt}_{case}.stderr.txt', 'w').write(p.stderr)
        key = [x for x in p.stderr.splitlines() if x and not x.startswith(' ')]
        rec[f'{opt}/{case}'] = dict(
            lines=len(p.stderr.splitlines()),
            message=key[2] if 'FormulaError' in p.stderr else (key[-1] if key else 'no error'),
            formula_traceback=[x for x in p.stderr.splitlines() if x[:3] in ('0: ', '1: ', '2: ')])
json.dump(rec, open('results/mistakes.json', 'w'), indent=1)
print(json.dumps(rec, indent=1))
