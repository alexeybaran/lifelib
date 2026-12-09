"""Three typical mistakes in each style, run as the user runs a script (a fresh process);
what the user sees on stderr is kept verbatim in results/mistakes.json and results/mistakes/.
Run from this directory: PYTHONPATH=.:user python mistakes.py"""
import json
import os
import subprocess
import sys

OUT = 'results/mistakes'
os.makedirs(OUT, exist_ok=True)
with open('user/mistake_code.py', 'w') as f:
    f.write('def sweep_bad(m):\n    return m.cash - m.floor        # a cash amount, not units per row\n')

CASES = {
    'e1': {
        'wrong_column': ("R1.by = 'cls'", "R1.by = 'clss'"),
        'policy_shape': ("R1.by = 'cls'", "R1.by = 'cls'\nfrom mistake_code import sweep_bad\n"
                         "R1.sweep_bad = sweep_bad\n"
                         "R1.between.formula = lambda: [core.prorata_funding, sweep_bad]"),
        'missing_input': ("R1.liab_cf = np.load('data/liab.npy')\n", ''),
    },
    'e2': {
        'wrong_column': ("by='cls'", "by='clss'"),
        'policy_shape': ("alm.add_policy(m, alm.prorata_funding)",
                         "alm.add_policy(m, alm.prorata_funding)\n"
                         "from mistake_code import sweep_bad\nalm.add_policy(m, sweep_bad)"),
        'missing_input': ("alm.add_liabilities(m, np.load('data/liab.npy'))\n", ''),
    },
    'e3': {
        'wrong_column': ('by = "cls"', 'by = "clss"'),
        'policy_shape': ('name = "prorata_funding"\n',
                         'name = "prorata_funding"\n\n[[policies]]\nfunction = "mistake_code:sweep_bad"\n'),
        'missing_input': ('[liabilities]\ncash_flows = "../../data/liab.npy"\n', ''),
    },
}


def main():
    env = dict(os.environ, PYTHONPATH='.:user')
    rec = {}
    for style, cases in CASES.items():
        src = f'user/{style}/r1.' + ('toml' if style == 'e3' else 'py')
        text = open(src).read()
        for case, (old, new) in cases.items():
            assert old in text, (style, case)
            if style == 'e3':
                path = f'user/e3/_mistake_{case}.toml'     # beside r1.toml: same relative paths
                cmd = [sys.executable, 'user/e3/run.py', path]
            else:
                path = f'{OUT}/{style}_{case}.py'
                cmd = [sys.executable, path]
            with open(path, 'w') as f:
                f.write(text.replace(old, new))
            p = subprocess.run(cmd, capture_output=True, text=True, env=env)
            rec[f'{style}/{case}'] = dict(returncode=p.returncode, stderr=p.stderr,
                                         stderr_lines=len(p.stderr.splitlines()))
            with open(f'{OUT}/{style}_{case}.stderr.txt', 'w') as f:
                f.write(p.stderr)
            if style == 'e3':
                os.replace(path, f'{OUT}/e3_{case}.toml')
    with open('results/mistakes.json', 'w') as f:
        json.dump(rec, f, indent=1)
    for k, v in rec.items():
        print(f'===== {k} (rc {v["returncode"]}, {v["stderr_lines"]} lines)\n{v["stderr"]}')


if __name__ == '__main__':
    main()
