"""Lines of code (no blank lines, comments or docstrings) of the split, and what a user reads to
understand or change the prepayment model in each variant. Prints JSON."""
import ast
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def _code_lines(src, node=None):
    tree = ast.parse(src) if node is None else node
    doc = set()
    for n in ast.walk(tree):
        if isinstance(n, (ast.FunctionDef, ast.ClassDef, ast.Module)) and n.body:
            b = n.body[0]
            if isinstance(b, ast.Expr) and isinstance(getattr(b, 'value', None), ast.Constant) \
                    and isinstance(b.value.value, str):
                doc.update(range(b.lineno, b.end_lineno + 1))
    lines = src.splitlines()
    lo, hi = (1, len(lines)) if node is None else (node.lineno, node.end_lineno)
    if node is not None and node.decorator_list:
        lo = min(d.lineno for d in node.decorator_list)
    n = 0
    for i in range(lo, hi + 1):
        s = lines[i - 1].strip()
        if s and not s.startswith('#') and i not in doc:
            n += 1
    return n


def file_lines(rel):
    src = (HERE / rel).read_text()
    if rel.endswith('.pxd'):
        return sum(1 for x in src.splitlines() if x.strip() and not x.strip().startswith('#'))
    return _code_lines(src)


def func_lines(rel, *names):
    src = (HERE / rel).read_text()
    tree = ast.parse(src)
    out = 0
    for n in ast.walk(tree):
        if isinstance(n, ast.FunctionDef) and n.name in names:
            sub = ast.Module(body=[n], type_ignores=[])
            out += _code_lines(src, n) - 0 * len(sub.body)
    return out


def main():
    lib = {f: file_lines(f'loanlib/{f}') for f in ('engine.py', 'behaviour.py', 'fused.py',
                                                     'api.py', 'engine.pxd', 'behaviour.pxd',
                                                     'fused.pxd')}
    cells = {f.name: file_lines(f'cells/{f.name}') for f in sorted((HERE / 'cells').glob('*.py'))
             if f.name != '__init__.py'}
    cells['model.py (builder)'] = file_lines('model.py')
    # what a user reads to understand / change the prepayment model
    std = func_lines('loanlib/behaviour.py', 'monthly', 'std_cpr')
    fill = func_lines('loanlib/behaviour.py', 'fill_prepay')
    fused = func_lines('loanlib/fused.py', 'project_std')
    cells_pp = func_lines('cells/loanref.py', 'rate', 'cum', 'smm', 'smm_row')
    glue_cells = (func_lines('cells/path.py', 'cells_rates') + func_lines('cells/date.py', 'cells_rates'))
    beh = func_lines('cells/behaviour.py', 'prepay_coef', 'cp')
    user_age = func_lines('cells/behaviour.py', 'user_cpr', 'by_age')
    read = {
        '(i) fused': {'read': std + fused + beh, 'change': std + fill + fused + beh,
                      'note': 'the formula, the fused loop that calls it; a change must also '
                              'be made in fill_prepay (tables path) and recompiled'},
        '(ii)/(iii) tables': {'read': std + fill + beh, 'change': std + fill + beh,
                              'note': 'the formula and the filler; the engine is not read'},
        '(iv) rates from Cells': {'read': cells_pp + glue_cells, 'change': cells_pp,
                                  'note': 'scalar Cells rate, cum, smm (+ smm_row output); no '
                                          'compilation of the library'},
        'user CPR by age (Cells)': {'read': user_age, 'change': func_lines('cells/behaviour.py', 'user_cpr'),
                                    'note': 'one Cells by age; the engine reads it at the loan age'},
        '(v) reference Cells': {'read': cells_pp, 'change': cells_pp,
                                'note': 'the same Cells as (iv), inside the full per-loan model'},
    }
    return {'library': lib, 'library_total': sum(v for k, v in lib.items() if k.endswith('.py')),
            'cells': cells, 'cells_total': sum(cells.values()),
            'waterfall': cells['waterfall.py'], 'prepayment_lines': read}


if __name__ == '__main__':
    print(json.dumps(main(), indent=1))
