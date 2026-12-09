"""The three typical mistakes in N1, N2, N3, run as the user runs a script; stderr kept verbatim
in results/mistakes/.  Run from this directory: PYTHONPATH=.:../s1:../s1/user python mistakes.py"""
import json
import os
import subprocess
import sys

OUT = 'results/mistakes'
os.makedirs(OUT, exist_ok=True)
BAD = 'from mistake_code import sweep_bad\n'
CASES = {
    'n1': {'wrong_column': ("res = ", "R1.by = 'clss'\nres = "),
           'policy_shape': ("res = ", "import stubcore as core\n" + BAD +
                            "R1.between = [core.prorata_funding, sweep_bad]\nres = "),
           'missing_input': ("R1.liab_file = '../s1/data/liab.npy'\n", '')},
    'n2': {'wrong_column': ("aggregated('cls')", "aggregated('clss')"),
           'policy_shape': ("Run.between = [core.prorata_funding]",
                            BAD + "Run.between = [core.prorata_funding, sweep_bad]"),
           'missing_input': ("Run.liab_cf = np.load('../s1/data/liab.npy')\n", '')},
    'n3': {'wrong_column': ("res = ", "m.Run.outputs = [core.aggregated('clss')]\nres = "),
           'policy_shape': ("res = ", BAD + "m.Run.between = [core.prorata_funding, sweep_bad]\nres = "),
           'missing_input': ("m.Run.liab_cf = np.load('../s1/data/liab.npy')\n", '')},
}


def main():
    rec = {}
    for opt, cases in CASES.items():
        text = open(f'user/{opt}/r1.py').read()
        for case, (old, new) in cases.items():
            assert text.count(old) == 1, (opt, case)
            path = f'{OUT}/{opt}_{case}.py'
            open(path, 'w').write(text.replace(old, new))
            p = subprocess.run([sys.executable, '-W', 'ignore', path], capture_output=True,
                               text=True)
            open(f'{OUT}/{opt}_{case}.stderr.txt', 'w').write(p.stderr)
            key = [x for x in p.stderr.splitlines() if x and not x.startswith(' ')]
            rec[f'{opt}/{case}'] = dict(returncode=p.returncode, lines=len(p.stderr.splitlines()),
                                        message=key[2] if 'FormulaError' in p.stderr else key[-1],
                                        formula_traceback=[x for x in p.stderr.splitlines()
                                                           if x[:3] in ('0: ', '1: ', '2: ')])
    json.dump(rec, open('results/mistakes.json', 'w'), indent=1)
    print(json.dumps(rec, indent=1))


if __name__ == '__main__':
    main()
