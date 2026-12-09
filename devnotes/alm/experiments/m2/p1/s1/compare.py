"""Runs R1 and R1v (a)-(d) in E1, E2, E3; checks the numbers are identical across styles;
counts lines and tokens of user code and the lines each variant changes.
Run from this directory: PYTHONPATH=.:user python compare.py  -> results/compare.json"""
import difflib
import io
import json
import re
import runpy
import tokenize

import numpy as np

import lib_e3

VARIANTS = ('r1', 'r1_a', 'r1_b', 'r1_c', 'r1_d')
SKIP = {tokenize.NEWLINE, tokenize.NL, tokenize.COMMENT, tokenize.INDENT, tokenize.DEDENT,
        tokenize.ENDMARKER}


def code_lines(path):
    with open(path) as f:
        return [s.rstrip() for s in f if s.strip() and not s.lstrip().startswith('#')]


def tokens(path):
    src = open(path).read()
    if path.endswith('.py'):
        return sum(t.type not in SKIP for t in tokenize.generate_tokens(io.StringIO(src).readline))
    src = '\n'.join(s for s in src.splitlines() if not s.lstrip().startswith('#'))
    return len(re.findall(r'"[^"]*"|[\w.]+|[^\s\w]', src))


def changed(a, b):
    d = list(difflib.unified_diff(code_lines(a), code_lines(b), lineterm='', n=0))
    add = sum(s.startswith('+') and not s.startswith('+++') for s in d)
    rem = sum(s.startswith('-') and not s.startswith('---') for s in d)
    return dict(added=add, removed=rem)


def files(style, v):
    if style == 'e3':
        return [f'user/e3/{v}.toml', 'user/e3/run.py']
    return [f'user/{style}/{v}.py']


def result(style, v):
    if style == 'e3':
        return lib_e3.run(f'user/e3/{v}.toml')
    return runpy.run_path(f'user/{style}/{v}.py')['res']


def same(a, b):
    if isinstance(a, list):
        return len(a) == len(b) and all(same(x, y) for x, y in zip(a, b))
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(same(a[k], b[k]) for k in a)
    return np.array_equal(a, b)


def main():
    out = dict(identical={}, user_code={}, variant_changes={}, check={})
    res = {s: {v: result(s, v) for v in VARIANTS} for s in ('e1', 'e2', 'e3')}
    for v in VARIANTS:
        out['identical'][v] = same(res['e1'][v], res['e2'][v]) and same(res['e2'][v], res['e3'][v])
        r = res['e2'][v]
        r = r[0] if isinstance(r, list) else r
        out['check'][v] = dict(cash_137=float(r['cash'][137]), value_599=float(r['value'][599]))
    for s in ('e1', 'e2', 'e3'):
        fs = files(s, 'r1')
        out['user_code'][s] = dict(files=fs, lines=sum(len(code_lines(f)) for f in fs),
                                   tokens=sum(tokens(f) for f in fs))
        out['variant_changes'][s] = {v: changed(files(s, 'r1')[0], files(s, v)[0])
                                     for v in VARIANTS[1:]}
    out['user_code']['shared user_code.py (sweep, max_yield; not per style)'] = dict(
        lines=len(code_lines('user/user_code.py')), tokens=tokens('user/user_code.py'))
    with open('results/compare.json', 'w') as f:
        json.dump(out, f, indent=1)
    print(json.dumps(out, indent=1))


if __name__ == '__main__':
    main()
