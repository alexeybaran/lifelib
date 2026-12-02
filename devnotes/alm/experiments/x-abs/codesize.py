"""Non-blank, non-comment, non-docstring lines per file (and per kernel function)."""
import ast
import io
import json
import tokenize
from pathlib import Path

HERE = Path(__file__).resolve().parent


def count(src, lo=None, hi=None):
    lines = src.splitlines()
    doc = set()
    tree = ast.parse(src)
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.FunctionDef, ast.ClassDef)) and node.body:
            b = node.body[0]
            if isinstance(b, ast.Expr) and isinstance(b.value, ast.Constant) and isinstance(b.value.value, str):
                doc.update(range(b.lineno, b.end_lineno + 1))
    n = 0
    for i, line in enumerate(lines, 1):
        if lo and not lo <= i <= hi:
            continue
        s = line.strip()
        if s and not s.startswith('#') and i not in doc:
            n += 1
    return n


def func_span(src, name):
    for node in ast.parse(src).body:
        if isinstance(node, ast.FunctionDef) and node.name == name:
            return node.lineno, node.end_lineno


out = {}
for f in ['cells/loan.py', 'cells/hist.py', 'cells/pool_a.py', 'cells/newloan.py', 'cells/nhist.py',
          'cells/loanv.py', 'cells/poolv.py', 'cells/vec.py', 'cells/vhist.py', 'cells/pool_b.py',
          'cells/newvec.py', 'cells/nvhist.py', 'cells/kern.py', 'cells/pool_c.py', 'kerndrv.py',
          'cells/wf.py', 'cells/val.py', 'cells/views.py', 'cells/mkt.py', 'cells/data.py',
          'cells/poolcommon.py', 'flowbook.py', 'oracle.py', 'market.py', 'pool.py', 'absmodel.py']:
    out[f] = count((HERE / f).read_text())
k = (HERE / 'loankernel.py').read_text()
for fn in ('project', 'project_views'):
    out[f'loankernel.py:{fn}'] = count(k, *func_span(k, fn))
print(json.dumps(out, indent=1))
(HERE / 'results' / 'codesize.json').write_text(json.dumps(out, indent=1) + '\n')
