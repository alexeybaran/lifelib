"""Cost of owning the layer: lines by module and by category, cyclomatic complexity (radon),
coverage of almopt by X-OPT2's own tests (``coverage json`` produced by rerun/cost.sh).
Usage: cost.py [coverage.json]  -> markdown on stdout, results/raw/cost.json"""
import ast
import json
import os
import sys

from radon.complexity import cc_visit

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
X2 = os.path.join(os.path.dirname(ROOT), 'x-opt2', 'almopt')

# category of each top-level function/class of almopt (default: by module, below)
CAT_LP = {  # lp.py, by function
    'LP': 'a', 'label_of': 'a', '_bound': 'a', '_term_triplets': 'a', 'compile_model': 'a',
    '_clip': 'b', 'HighsResult': 'b', 'highs_run': 'b', '_fill': 'b', 'Solution': 'b',
    'solve_model': 'b', '_elastic': 'b', 'relax': 'b',
    'reduced_costs': 'p', 'columns': 'p', 'objective_vector': 'p', 'column_generation': 'p',
    'Check': 'd', 'check_plan': 'd'}
CAT_MOD = {'expr.py': 'a', 'repair.py': 'c', 'rules.py': 'd', 'xmandate.py': 'e',
           'decision.py': 'e', 'state.py': 'e', 'tradeplan.py': 'e', 'kernel.py': 'k',
           'fastev.py': 'k', 'pool.py': 'k', '__init__.py': 'a'}
NAMES = dict(a='(a) algebra and matrix assembly', p="(a') column pricing over the terms",
             b='(b) solver interface, reporting, infeasibility', c='(c) round-and-repair',
             d='(d) rules and plan checker', e='(e) mandate-specific (any option needs it)',
             k='decision kernel (pool evaluation; not part of the layer)')


def code_lines(src):
    """Set of line numbers that hold code (not blank, comment-only or docstring)."""
    tree = ast.parse(src)
    doc = set()
    for node in ast.walk(tree):
        body = getattr(node, 'body', None)
        if isinstance(body, list) and body and isinstance(body[0], ast.Expr) and \
                isinstance(getattr(body[0], 'value', None), ast.Constant) and \
                isinstance(body[0].value.value, str):
            doc.update(range(body[0].lineno, body[0].end_lineno + 1))
    out = set()
    for i, line in enumerate(src.splitlines(), 1):
        s = line.strip()
        if s and not s.startswith('#') and i not in doc:
            out.add(i)
    return out, tree


def by_category(path, fname):
    src = open(path).read()
    lines, tree = code_lines(src)
    cats = {}
    owner = {}
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.ClassDef)):
            for i in range(node.lineno - len(node.decorator_list), node.end_lineno + 1):
                owner[i] = node.name
    for i in lines:
        if fname == 'lp.py':
            c = CAT_LP.get(owner.get(i), 'b')
        else:
            c = CAT_MOD.get(fname, 'e')
        cats[c] = cats.get(c, 0) + 1
    return len(src.splitlines()), len(lines), cats


def complexity(path):
    blocks = cc_visit(open(path).read())
    fs = []
    for b in blocks:
        fs.append((b.name, b.complexity))
        for m in getattr(b, 'methods', []):
            fs.append((f'{b.name}.{m.name}', m.complexity))
    fs = [f for f in fs if '.' in f[0] or not any(g[0].startswith(f[0] + '.') for g in fs)]
    cc = [c for _, c in fs]
    return dict(n=len(cc), mean=sum(cc) / max(len(cc), 1), max=max(cc, default=0),
                over10=sorted([f for f in fs if f[1] > 10], key=lambda t: -t[1]))


def main():
    cov = None
    if len(sys.argv) > 1 and os.path.exists(sys.argv[1]):
        cov = json.load(open(sys.argv[1]))['files']
    out = dict(modules={}, categories={}, mini={}, glue={})
    print('## almopt: lines, complexity, coverage\n')
    print('| module | lines | code lines | functions | mean CC | max CC | CC > 10 | '
          'covered by X-OPT2 tests |')
    print('|---|---:|---:|---:|---:|---:|---|---:|')
    tot = {}
    for fname in sorted(os.listdir(X2)):
        if not fname.endswith('.py'):
            continue
        p = os.path.join(X2, fname)
        n, code, cats = by_category(p, fname)
        cx = complexity(p)
        cv = '–'
        if cov:
            k = next((k for k in cov if k.endswith('almopt/' + fname)), None)
            if k:
                cv = f"{cov[k]['summary']['percent_covered']:.0f}%"
        for c, v in cats.items():
            tot[c] = tot.get(c, 0) + v
        out['modules'][fname] = dict(lines=n, code=code, cats=cats, cc=cx, coverage=cv)
        hi = ', '.join(f'{a} {b}' for a, b in cx['over10'][:3])
        print(f"| {fname} | {n} | {code} | {cx['n']} | {cx['mean']:.1f} | {cx['max']} | {hi} | {cv} |")
    print('\n| category | code lines |\n|---|---:|')
    for c in 'apbcdek':
        print(f'| {NAMES[c]} | {tot.get(c, 0)} |')
        out['categories'][NAMES[c]] = tot.get(c, 0)
    # minimal layer and the candidates' mandate code
    print('\n## The minimal layer and each candidate\'s mandate code (code lines)\n')
    print('| file | code lines | functions | mean CC | max CC |\n|---|---:|---:|---:|---:|')
    files = [os.path.join(ROOT, 'minlayer', 'mini.py')] + sorted(
        os.path.join(ROOT, 'cands', f) for f in os.listdir(os.path.join(ROOT, 'cands'))
        if f.endswith('_m.py') or f in ('matrices.py', 'rowwise.py'))
    for p in files:
        src = open(p).read()
        code, _ = code_lines(src)
        cx = complexity(p)
        rel = os.path.relpath(p, ROOT)
        out['glue'][rel] = dict(code=len(code), cc=cx)
        print(f"| {rel} | {len(code)} | {cx['n']} | {cx['mean']:.1f} | {cx['max']} |")
    os.makedirs(os.path.join(ROOT, 'results', 'raw'), exist_ok=True)
    json.dump(out, open(os.path.join(ROOT, 'results', 'raw', 'cost.json'), 'w'), indent=1,
              default=str)


if __name__ == '__main__':
    main()
