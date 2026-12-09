"""Task V (coordinator): mechanical scan of the formula constructs VA_US_SEC's kept Cells use that none of the earlier
tasks' formulas used (DV01 subset of task A, all Spaces; full MYGA_US_SEC, task M; ULSG_US_SEC, task U).
Docstrings are removed before the scan; f-string parts and `raise` messages are scanned like other code.
Usage: python3 scan_constructs.py ROUND2_DIR [VA_INPUTS]"""
import ast, json, sys, collections
R = sys.argv[1]; VA = sys.argv[2] if len(sys.argv) > 2 else R + "/va-inputs"
SETS = {"dv01": R + "/launch/pilot-package/inputs/dv01/formulas.json", "myga": R + "/myga-inputs/formulas.json",
        "ulsg": R + "/unseen-inputs/formulas.json", "va": VA + "/formulas.json"}
BUILTINS = set(dir(__builtins__)) if isinstance(__builtins__, type(sys)) else set(__builtins__)

def strip_doc(fn):
    b = fn.body
    if b and isinstance(b[0], ast.Expr) and isinstance(b[0].value, ast.Constant) and isinstance(b[0].value.value, str): fn.body = b[1:] or [ast.Pass()]
    return fn

def features(cells):
    """cells: {name: source} of one model (all Spaces; names may be Space-prefixed). Returns {feature: [example cells]}."""
    F = collections.defaultdict(list); names = {c.split(".")[-1] for c in cells}
    for name, src in cells.items():
        fn = strip_doc(ast.parse(src).body[0])
        args = [a.arg for a in fn.args.args]
        F[f"cell arity {len(args)}"].append(name)
        if args and args[0] != "t": F[f"cell keyed first by `{args[0]}` (not t)"].append(name)
        for a in args[1:]: F[f"cell argument `{a}` after the first"].append(name)
        if fn.args.defaults: F["argument default values"].append(name)
        if fn.decorator_list: F["decorator"].append(name)
        for n in ast.walk(fn):
            k = type(n).__name__
            if isinstance(n, (ast.stmt, ast.expr, ast.comprehension, ast.excepthandler)) and k not in ("Name", "Load", "Store", "Constant", "Call", "Attribute", "Subscript", "Tuple"):
                F[f"node {k}"].append(name)
            if isinstance(n, ast.BinOp): F[f"operator {type(n.op).__name__}"].append(name)
            if isinstance(n, ast.UnaryOp): F[f"unary {type(n.op).__name__}"].append(name)
            if isinstance(n, ast.BoolOp): F[f"bool {type(n.op).__name__}" + (" (3+ operands)" if len(n.values) > 2 else "")].append(name)
            if isinstance(n, ast.Compare):
                for o in n.ops: F[f"compare {type(o).__name__}"].append(name)
                if len(n.ops) > 1: F["chained comparison"].append(name)
            if isinstance(n, ast.Compare) and isinstance(n.left, ast.Name) and len(n.comparators) == 1 and isinstance(n.comparators[0], ast.Name) and n.left.id == n.comparators[0].id:
                F["self-comparison x != x (NaN test)"].append(name)
            if isinstance(n, ast.BinOp) and isinstance(n.op, (ast.FloorDiv, ast.Mod)) and isinstance(n.right, ast.Constant) and isinstance(n.right.value, float):
                F[f"float {type(n.op).__name__} by a float literal"].append(name)
            if isinstance(n, ast.Raise) and isinstance(n.exc, ast.Call) and isinstance(n.exc.func, ast.Attribute):
                F["raise of a method call's result (the call itself raises)"].append(name)
            if isinstance(n, ast.For) and isinstance(n.iter, ast.Call) and isinstance(n.iter.func, ast.Name) and n.iter.func.id == "range":
                F["for loop over range(...)" + (" of a Cell value" if any(isinstance(c, ast.Call) and isinstance(c.func, ast.Name) and c.func.id in names for a in n.iter.args for c in ast.walk(a)) else "")].append(name)
            if isinstance(n, ast.AugAssign):F[f"augmented assignment {type(n.op).__name__}="].append(name)
            if isinstance(n, ast.Assign) and any(isinstance(t, (ast.Tuple, ast.List)) for t in n.targets): F["tuple unpacking assignment"].append(name)
            if isinstance(n, ast.Constant) and not isinstance(n.value, str):
                F[f"literal {type(n.value).__name__}"].append(name)
            if isinstance(n, ast.Call):
                f = n.func
                if n.keywords: F["keyword arguments in a call"].append(name)
                if isinstance(f, ast.Name):
                    if f.id in names:
                        if n.args and isinstance(n.args[0], ast.Call): F["cell called at a month computed by a call (e.g. f(g(t)))"].append(name)
                        if n.args and isinstance(n.args[0], ast.BinOp) and isinstance(n.args[0].right, ast.Constant) and isinstance(n.args[0].op, ast.Sub) and n.args[0].right.value not in (1,):
                            F[f"cell called at t - constant other than 1"].append(name)
                        for a in n.args[1:]:
                            if isinstance(a, ast.Constant): F["cell called with a literal non-first argument"].append(name)
                            elif not isinstance(a, ast.Name): F["cell called with a computed non-first argument"].append(name)
                    elif f.id in BUILTINS: F[f"builtin {f.id}()"].append(name)
                    else: F[f"other function {f.id}()"].append(name)
                elif isinstance(f, ast.Attribute):
                    if isinstance(f.value, ast.Name) and f.value.id == "data": pass
                    elif isinstance(f.value, ast.Name): F[f"module/object call {f.value.id}.{f.attr}()"].append(name)
                    else: F[f"method call .{f.attr}()"].append(name)
            if isinstance(n, ast.Subscript):
                v = n.value
                if isinstance(v, ast.Call) and isinstance(v.func, ast.Attribute) and isinstance(v.func.value, ast.Name) and v.func.value.id == "data":
                    rank = len(n.slice.elts) if isinstance(n.slice, ast.Tuple) else 1
                    F[f"data array read with {rank} subscript(s)"].append(name)
                    if any(isinstance(e, ast.Slice) for e in (n.slice.elts if isinstance(n.slice, ast.Tuple) else [n.slice])): F["data array slice"].append(name)
                elif not (isinstance(v, ast.Call)):
                    F["subscript of a non-data value"].append(name)
        # data attribute read bare (a Data Reference, not a Cell call)
        calls = {id(c.func) for c in ast.walk(fn) if isinstance(c, ast.Call)}
        for n in ast.walk(fn):
            if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id == "data" and id(n) not in calls:
                F["data Reference read as an attribute (data.NAME, no call)"].append(name)
        # recursion: a cell calling itself, or calling itself at a computed month
        for n in ast.walk(fn):
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == name:
                F["direct self-call"].append(name)
                if n.args and not (isinstance(n.args[0], ast.BinOp) and isinstance(n.args[0].left, ast.Name) and n.args[0].left.id == args[0]):
                    F["self-call at a non-offset argument"].append(name)
                if len(args) > 1 and any(not (isinstance(a, ast.Name) and a.id == b) for a, b in zip(n.args[1:], args[1:])):
                    F["self-call with a different non-first argument"].append(name)
        F["(cells)"].append(name)
    return F

ALL = {}
for k, p in SETS.items():
    f = json.load(open(p)); cells = {}
    for sp, d in f.items():
        if sp.startswith("_"): continue
        for c, s in d.items(): cells[f"{sp}.{c}" if k == "dv01" else c] = s
    ALL[k] = features(cells)
old = set(ALL["dv01"]) | set(ALL["myga"]) | set(ALL["ulsg"])
print(f"cells: " + ", ".join(f"{k} {len(v['(cells)'])}" for k, v in ALL.items()))
print("\nConstructs in VA_US_SEC's kept Cells that no earlier task's formulas use:")
for feat in sorted(set(ALL["va"]) - old):
    ex = sorted(set(ALL["va"][feat]))
    print(f"  {feat}: {len(ex)} cells: {', '.join(ex[:8])}{' ...' if len(ex) > 8 else ''}")
print("\nConstructs used much more by VA (count of cells, va vs max of earlier):")
for feat in sorted(set(ALL["va"]) & old):
    a = len(set(ALL["va"][feat])); b = max(len(set(ALL[k].get(feat, []))) for k in ("dv01", "myga", "ulsg"))
    if feat != "(cells)" and a >= 3 * max(b, 1) and a >= 5: print(f"  {feat}: {a} vs {b}")
print("\nConstructs earlier tasks used that VA does not (information):")
for feat in sorted(old - set(ALL["va"])): print(f"  {feat}")
