"""Review experiment: can a *_SEC Projection space be scheduled statically within a month?
A "trace once" design fixes the order of calculation before any data is seen, so it needs the
same-month dependency graph, taken over every branch a formula has, to be free of cycles.
modelx orders by demand, per policy and per month, so the models never had to satisfy that.

Each node is a formula specialised by its constant stage arguments, e.g. av_pp_at[BEF_FEE].
An edge A -> B means: some branch of A reads B in the same month t. Reads at t-1 or earlier are
state and give no edge. Reported per model: nodes, reads at a month computed from data,
reads of the future (t+k), calls whose non-time argument is computed from data, and the
strongly connected components (cycles) of the same-month graph.
Usage: python static_schedule.py [--uksec]
"""
import ast, glob, os, sys

LIB = __file__.rsplit("/devnotes/", 1)[0] + "/lifelib/libraries"
UP = "/root/alm_build/upstream-lifelib/x/lifelib/libraries"
models = sorted(glob.glob(UP + "/uklib/products/*/*_UK_SEC")) if "--uksec" in sys.argv else sorted(glob.glob(LIB + "/uslib/products/*/*_US_SEC"))


def analyse(model):
    tree = ast.parse(open(model + "/Projection/__init__.py").read())
    fns = {n.name: n for n in tree.body if isinstance(n, ast.FunctionDef)}
    consts = {n.targets[0].id for n in tree.body if isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Name)}
    edges, dyn_month, future, dyn_arg, loop_arg = {}, set(), set(), set(), set()
    nodes = set()

    def offset(a):
        if isinstance(a, ast.Name) and a.id == "t": return 0
        if isinstance(a, ast.BinOp) and isinstance(a.left, ast.Name) and a.left.id == "t" and isinstance(a.right, ast.Constant) and isinstance(a.op, (ast.Add, ast.Sub)):
            return a.right.value if isinstance(a.op, ast.Add) else -a.right.value
        return "dyn"

    def visit(name, stage):                      # stage: tuple of constant names bound to the non-t parameters
        node = (name,) + stage
        if node in nodes: return
        nodes.add(node); edges[node] = set()
        f = fns[name]
        params = [a.arg for a in f.args.args]
        nont = [p for p in params if p != "t"]
        bound = dict(zip(nont, stage))
        loopvars = {n.target.id for n in ast.walk(f) if isinstance(n, ast.For) and isinstance(n.target, ast.Name)}
        # the calls this specialisation can make: branches that test a stage argument against a
        # constant are resolved here (as a tracer would resolve them), every other branch is kept
        calls = []

        def static(test):
            if isinstance(test, ast.Compare) and len(test.ops) == 1 and isinstance(test.left, ast.Name) and test.left.id in bound:
                c0 = test.comparators[0]
                if isinstance(test.ops[0], (ast.Eq, ast.NotEq)) and isinstance(c0, (ast.Name, ast.Constant)):
                    other = c0.id if isinstance(c0, ast.Name) else repr(c0.value)
                    if bound[test.left.id].startswith("<"): return None
                    return (bound[test.left.id] == other) == isinstance(test.ops[0], ast.Eq)
                if isinstance(test.ops[0], (ast.In, ast.NotIn)) and isinstance(c0, (ast.Tuple, ast.List)) and all(isinstance(e, ast.Name) for e in c0.elts):
                    if bound[test.left.id].startswith("<"): return None
                    return (bound[test.left.id] in [e.id for e in c0.elts]) == isinstance(test.ops[0], ast.In)
            if isinstance(test, ast.UnaryOp) and isinstance(test.op, ast.Not):
                v = static(test.operand)
                return None if v is None else not v
            return None

        def expr_calls(node):
            if isinstance(node, ast.IfExp):
                v = static(node.test)
                if v is None: expr_calls(node.test); expr_calls(node.body); expr_calls(node.orelse)
                else: expr_calls(node.body if v else node.orelse)
                return
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in fns: calls.append(node)
            for ch in ast.iter_child_nodes(node): expr_calls(ch)

        def walk(stmts):                      # returns True when every path through stmts has returned
            for st in stmts:
                if isinstance(st, ast.If):
                    v = static(st.test)
                    if v is None:
                        expr_calls(st.test)
                        a, b = walk(st.body), walk(st.orelse)
                        if a and b: return True
                    elif walk(st.body if v else st.orelse): return True
                elif isinstance(st, (ast.Return, ast.Raise)):
                    if getattr(st, "value", None) is not None: expr_calls(st.value)
                    return True
                elif isinstance(st, (ast.For, ast.While)):
                    expr_calls(st.iter if isinstance(st, ast.For) else st.test); walk(st.body)
                else: expr_calls(st)
            return False

        walk(f.body)
        for c in calls:
            callee = fns[c.func.id]; cparams = [a.arg for a in callee.args.args]
            off, st = None, []
            for p, a in zip(cparams, c.args):
                if p == "t":
                    off = offset(a)
                else:
                    if isinstance(a, ast.Name) and a.id in consts: st.append(a.id)
                    elif isinstance(a, ast.Name) and a.id in bound: st.append(bound[a.id])
                    elif isinstance(a, ast.Constant): st.append(repr(a.value))
                    elif isinstance(a, ast.Name) and a.id in loopvars: st.append("<loop>"); loop_arg.add((name, c.func.id))
                    else: st.append("<data>"); dyn_arg.add((name, c.func.id))
            if "t" in cparams and "t" not in params and off is not None and off != "dyn": off = "dyn"
            if "t" not in cparams: off = 0                       # a value without a time argument: needed now
            if off == "dyn": dyn_month.add((name, c.func.id)); continue
            if off is None: off = 0
            if off > 0: future.add((name, c.func.id)); continue
            target = (c.func.id,) + tuple(st)
            if off == 0: edges[node].add(target)
            visit(c.func.id, tuple(st))                           # reached, whether read now or as state

    roots = [n for n in ("result_cf", "result_pols", "result_av", "result_bases", "result_payout", "net_cf") if n in fns]
    for r in roots: visit(r, ())
    # strongly connected components (Tarjan, iterative)
    index, low, on, stack, sccs, counter = {}, {}, set(), [], [], [0]
    for root in list(edges):
        if root in index: continue
        work = [(root, iter(edges[root]))]
        index[root] = low[root] = counter[0]; counter[0] += 1; stack.append(root); on.add(root)
        while work:
            v, it = work[-1]
            for w in it:
                if w not in edges: continue
                if w not in index:
                    index[w] = low[w] = counter[0]; counter[0] += 1; stack.append(w); on.add(w); work.append((w, iter(edges[w]))); break
                elif w in on: low[v] = min(low[v], index[w])
            else:
                work.pop()
                if work: low[work[-1][0]] = min(low[work[-1][0]], low[v])
                if low[v] == index[v]:
                    comp = []
                    while True:
                        w = stack.pop(); on.discard(w); comp.append(w)
                        if w == v: break
                    if len(comp) > 1 or v in edges[v]: sccs.append(comp)
    return len(fns), len(nodes), dyn_month, future, dyn_arg, loop_arg, sccs


print("| Model | Formulas | Nodes reached (stage arguments specialised) | Reads at a month computed from data | Reads of the future (t+k) | Calls with a data-computed argument | Calls with a loop index | Same-month cycles: number, sizes |")
print("|---|---|---|---|---|---|---|---|")
detail = []
for m in models:
    nf, nn, dm, fu, da, la, sccs = analyse(m)
    name = os.path.basename(m)
    print(f"| {name} | {nf} | {nn} | {len(dm)} | {len(fu)} | {len(da)} | {len(la)} | {len(sccs)}: {sorted((len(c) for c in sccs), reverse=True)[:6]} |")
    detail.append((name, dm, fu, da, sccs))
for name, dm, fu, da, sccs in detail:
    if name.startswith(("VA_", "WP_", "FIA_")):
        print(f"\n{name}\n  reads at a computed month: {sorted(dm)[:12]}\n  future reads: {sorted(fu)}\n  data-computed arguments: {sorted(da)[:12]}")
        for c in sorted(sccs, key=len, reverse=True)[:3]:
            print(f"  cycle of {len(c)}: {[' '.join(x) for x in c[:14]]}")
