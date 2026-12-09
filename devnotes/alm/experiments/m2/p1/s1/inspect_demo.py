"""How a user inspects month 137's cash, value by class, and the trades of the last decision,
in each style, after running R1.  Prints each expression and what it shows ->
results/inspect.txt.  Run from this directory: PYTHONPATH=.:user python inspect_demo.py"""
import contextlib
import io
import runpy

import numpy as np

import lib_e3

np.set_printoptions(precision=2, linewidth=100, threshold=12)

STEPS = {
    'e1': ['R1.result()["cash"][137]',
           'R1.result()["value_by"][137], R1.result()["labels"]["value_by"]',
           'R1.state(138).cash',
           'R1.state(600).last_decision',
           'R1.month(137).cash, R1.month(137).floor',
           'list(R1.cells)'],
    'e2': ['m.Run.result()["cash"][137]',
           'm.Run.result()["value_by"][137], m.Run.result()["labels"]["value_by"]',
           'm.Run.state(138).cash',
           'm.Run.state(600).last_decision',
           'm.Run.month(137).cash, m.Run.month(137).floor',
           'list(m.Run.cells)'],
    'e3': ['res["cash"][137]',
           'res["value_by"][137], res["labels"]["value_by"]',
           '# the trades of the last decision are in the carry, not in res: the user builds the model',
           'm = lib_e3.build("user/e3/r1.toml")',
           'm.Run.state(600).last_decision'],
}


def main():
    buf = io.StringIO()
    for style, steps in STEPS.items():
        if style == 'e3':
            ns = dict(lib_e3=lib_e3, res=lib_e3.run('user/e3/r1.toml'))
        else:
            ns = runpy.run_path(f'user/{style}/r1.py')
        print(f'===== {style}', file=buf)
        for s in steps:
            print(f'>>> {s}', file=buf)
            if s.startswith('#'):
                continue
            if s.startswith('m = '):
                exec(s, ns)
                continue
            with contextlib.redirect_stdout(buf):
                print(repr(eval(s, ns)))
    open('results/inspect.txt', 'w').write(buf.getvalue())
    print(buf.getvalue())


if __name__ == '__main__':
    main()
