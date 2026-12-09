"""Review experiment: structural analysis of the *_US_SEC product models (the owner's
representative workload). Reads each model's Space modules with `ast`; runs nothing.
For every formula (Cells) it records what the formula uses, so that each feature can be checked
against a candidate platform's model layer.
Usage: python analyse_sec.py [--uk | --uksec | --upstream-us] [--detail MODEL]
  default: the fork's *_US_SEC; --uk: the fork's *_UK_S; --uksec / --upstream-us: upstream lifelib 0.17.6
"""
import ast
import collections
import glob
import json
import os
import sys

LIB = __file__.rsplit("/devnotes/", 1)[0] + "/lifelib/libraries"
UP = "/root/alm_build/upstream-lifelib/x/lifelib/libraries"     # upstream lifelib 0.17.6, unpacked outside the repository (read only)
ROOT, PATTERN = ((LIB + "/uklib/products", "/*/*_UK_S") if "--uk" in sys.argv else (UP + "/uklib/products", "/*/*_UK_SEC") if "--uksec" in sys.argv
                 else (UP + "/uslib/products", "/*/*_US_SEC") if "--upstream-us" in sys.argv else (LIB + "/uslib/products", "/*/*_US_SEC"))
STAGE_ARGS = {"timing", "kind", "name"}


def cells_of(path):
    tree = ast.parse(open(path).read())
    fns = [n for n in tree.body if isinstance(n, ast.FunctionDef)]
    names = {f.name for f in fns}
    assigns = {}
    for n in tree.body:
        if isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name):
            assigns[n.targets[0].id] = n.value
    return tree, fns, names, assigns


def strip_doc(f):
    b = f.body
    if b and isinstance(b[0], ast.Expr) and isinstance(getattr(b[0], "value", None), ast.Constant) and isinstance(b[0].value.value, str):
        b = b[1:]
    return b


def toff(node):
    """Offset of a time argument: t -> 0, t - k -> -k, t + k -> +k, anything else containing t -> 'expr'."""
    if isinstance(node, ast.Name) and node.id == "t":
        return 0
    if isinstance(node, ast.BinOp) and isinstance(node.left, ast.Name) and node.left.id == "t" and isinstance(node.right, ast.Constant):
        return -node.right.value if isinstance(node.op, ast.Sub) else node.right.value if isinstance(node.op, ast.Add) else "expr"
    if any(isinstance(x, ast.Name) and x.id == "t" for x in ast.walk(node)):
        return "expr"
    return None


def analyse(path, all_names):
    tree, fns, names, assigns = cells_of(path)
    out = []
    for f in fns:
        body = strip_doc(f)
        args = [a.arg for a in f.args.args]
        feats = set()
        if not args: feats.add("sig: no argument")
        elif args == ["t"]: feats.add("sig: t only")
        elif "t" in args: feats.add("sig: t and another argument")
        else: feats.add("sig: arguments other than t")
        if set(args) & STAGE_ARGS: feats.add("stage argument (timing/kind): several values of one variable within a month")
        mod = ast.Module(body=body, type_ignores=[])
        for n in ast.walk(mod):
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in all_names:
                callee = n.func.id
                offs = [toff(a) for a in n.args]
                for o in offs:
                    if o == -1: feats.add("reads another variable at t-1")
                    elif isinstance(o, int) and o < -1: feats.add("lag longer than one month (t-k, k>1)")
                    elif isinstance(o, int) and o > 0: feats.add("reads a variable at t+k (backward recursion)")
                    elif o == "expr": feats.add("reads a variable at a computed month (window, anniversary, entry month)")
                if n.args and all(o is None for o in offs) and "t" in args:
                    pass
                if callee == f.name:
                    feats.add("self-recursive")
                    if any(o is None for o in offs) and not all(isinstance(a, (ast.Name, ast.Constant)) for a, o in zip(n.args, offs) if o is None):
                        feats.add("recursion on an argument other than t")
                    if "t" not in args:
                        feats.add("recursion on an argument other than t")
            if isinstance(n, (ast.If, ast.IfExp, ast.While)):
                test = n.test
                calls = [c for c in ast.walk(test) if isinstance(c, ast.Call) and isinstance(c.func, ast.Name) and c.func.id in all_names]
                if calls: feats.add("branch on a computed value (Python if on another variable)")
                elif any(isinstance(x, ast.Name) and x.id == "t" for x in ast.walk(test)): feats.add("branch on t only")
                else: feats.add("branch on an argument, parameter or local")
            if isinstance(n, ast.BoolOp):
                feats.add("and/or on values")
            if isinstance(n, (ast.For, ast.While, ast.ListComp, ast.GeneratorExp, ast.DictComp, ast.SetComp)):
                feats.add("loop or comprehension inside the formula")
            if isinstance(n, ast.Raise): feats.add("raises an error on invalid data")
            if isinstance(n, ast.Subscript): feats.add("table or array lookup by computed index")
            if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id == "data": feats.add("reads the shared Data space through a Reference")
            if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id in ("pd", "np", "math"): feats.add("pandas / numpy / math call")
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in ("min", "max", "abs", "round", "int", "float"): feats.add("min/max/abs/round/int on scalars")
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "sum": feats.add("sum over a range inside the formula")
            if isinstance(n, ast.Name) and n.id == "t" and isinstance(getattr(n, "ctx", None), ast.Load):
                pass
        # t used as a number (not only as the argument of a call to a variable)
        t_as_number = False
        for n in ast.walk(mod):
            if isinstance(n, ast.BinOp) and any(isinstance(x, ast.Name) and x.id == "t" for x in (n.left, n.right)):
                if not (isinstance(n.op, (ast.Sub, ast.Add)) and isinstance(n.right, ast.Constant)): t_as_number = True
            if isinstance(n, ast.Compare) and any(isinstance(x, ast.Name) and x.id == "t" for x in [n.left] + n.comparators):
                if not (len(n.ops) == 1 and isinstance(n.ops[0], ast.Eq) and isinstance(n.comparators[0], ast.Constant) and n.comparators[0].value == 0): feats.add("compares t with something other than 0 (entry month, horizon, anniversary)")
        if t_as_number: feats.add("t used in arithmetic (duration, calendar, modulo)")
        ret_calls = [n for n in ast.walk(mod) if isinstance(n, ast.Attribute) and n.attr in ("DataFrame", "Series")]
        if ret_calls: feats.add("returns a table (DataFrame/Series)")
        out.append((f.name, args, feats, sum(len(ast.unparse(b).splitlines()) for b in body)))
    return out, assigns


def model_summary(model_dir):
    spaces = sorted(glob.glob(model_dir + "/**/__init__.py", recursive=True))
    spaces = [s for s in spaces if os.path.dirname(s) != model_dir]
    all_names = set()
    for s in spaces:
        all_names |= cells_of(s)[2]
    res = {}
    for s in spaces:
        cells, assigns = analyse(s, all_names)
        formula = ast.unparse(assigns["_formula"]) if "_formula" in assigns else "None"
        bases = ast.unparse(assigns["_bases"]) if "_bases" in assigns else "[]"
        refs = [k for k in assigns if not k.startswith("_")]
        res[os.path.basename(os.path.dirname(s))] = dict(cells=cells, formula=formula, bases=bases, refs=refs)
    return res


def main():
    models = sorted(glob.glob(ROOT + PATTERN))
    table = collections.OrderedDict()
    feats_all = collections.Counter()
    for m in models:
        s = model_summary(m)
        name = os.path.basename(m)
        cells = [c for sp in s.values() for c in sp["cells"]]
        cnt = collections.Counter(f for c in cells for f in c[2])
        table[name] = (s, cells, cnt)
        feats_all.update(cnt)
    names = list(table)
    short = [n.replace("_US_SEC", "").replace("_UK_SEC", "").replace("_UK_S", "") for n in names]
    print("| Feature of a formula | " + " | ".join(short) + " |")
    print("|---|" + "---|" * len(names))
    print("| Spaces (parameterised by) | " + " | ".join(f"{len(table[n][0])} ({', '.join(k + '[' + v['formula'].replace('lambda ', '').replace(': None', '') + ']' for k, v in table[n][0].items() if v['formula'] != 'None')})" for n in names) + " |")
    print("| Formulas (Cells) | " + " | ".join(str(len(table[n][1])) for n in names) + " |")
    print("| References (non-formula names) | " + " | ".join(str(sum(len(v['refs']) for v in table[n][0].values())) for n in names) + " |")
    print("| Formula code lines (no docstrings) | " + " | ".join(str(sum(c[3] for c in table[n][1])) for n in names) + " |")
    for f, _ in feats_all.most_common():
        print(f"| {f} | " + " | ".join(str(table[n][2].get(f, 0)) for n in names) + " |")
    if "--detail" in sys.argv:
        want = sys.argv[sys.argv.index("--detail") + 1]
        s, cells, cnt = table[want]
        for sp, v in s.items():
            print(f"\n## {want}.{sp}: formula {v['formula']}, bases {v['bases']}, {len(v['refs'])} references: {', '.join(v['refs'][:60])}")
            for name, args, feats, lines in v["cells"]:
                print(f"{name}({', '.join(args)}) [{lines} lines]")


if __name__ == "__main__":
    main()
