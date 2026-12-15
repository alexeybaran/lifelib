"""Turn the analysed references into a fixed schedule: per-policy constants, one month body in dependency order,
the history each time Cell must keep, and the list of what could not be scheduled, with reasons."""
import ast
from .model import TIME, CONST, KEYED, Model, specialise, TypeInfer, terminates
from .absint import Analyzer, offset_of


class Schedule:
    pass


def _sccs(nodes, edges):
    idx, low, st, on, out, c = {}, {}, [], set(), [], [0]

    def strong(v):
        idx[v] = low[v] = c[0]; c[0] += 1; st.append(v); on.add(v)
        for w in edges.get(v, ()):
            if w not in idx:
                strong(w); low[v] = min(low[v], low[w])
            elif w in on:
                low[v] = min(low[v], idx[w])
        if low[v] == idx[v]:
            comp = []
            while True:
                w = st.pop(); on.discard(w); comp.append(w)
                if w == v: break
            out.append(comp)
    import sys
    sys.setrecursionlimit(max(10000, sys.getrecursionlimit()))
    for v in nodes:
        if v not in idx: strong(v)
    return out


SUPPORTED_STMTS = (ast.Return, ast.Assign, ast.If, ast.Raise, ast.Pass, ast.Expr)
BUILTINS = {"int", "float", "bool", "min", "max", "abs", "round", "expm1", "log1p"}


def unsupported(inst, model):
    """Constructs outside the subset the generator turns into straight-line code: loops and searches inside a
    Cell, comprehensions, lambdas, calls of unknown functions, Cells called without a time argument where one is
    needed, the item parameter used other than as a data index. Each is reported with the Cell's name."""
    out = []
    in_raise = {id(m) for r in ast.walk(inst.fdef) if isinstance(r, ast.Raise) for m in ast.walk(r) if m is not r}
    for n in ast.walk(inst.fdef):
        if id(n) in in_raise:
            continue                                  # the message of a raise: becomes an error flag
        if isinstance(n, ast.stmt) and n is not inst.fdef and not isinstance(n, SUPPORTED_STMTS):
            kind = type(n).__name__
            why = ("loop or search inside a Cell (a for loop whose range is not constant, or a while loop)"
                   if kind in ("While", "For", "AsyncFor") else f"statement {kind}")
            out.append(f"{why} (line {n.lineno} of the formula): not one assignment per month")
        elif isinstance(n, (ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp, ast.Lambda)):
            out.append(f"{type(n).__name__} (an iteration inside the Cell): not supported")
        elif isinstance(n, ast.Call):
            f = n.func
            if isinstance(f, ast.Name) and f.id == "range":
                continue                               # the range of a loop (reported with the loop)
            if isinstance(f, ast.Name) and f.id not in BUILTINS and f.id not in model.cells:
                out.append(f"call of {f.id}(): not a Cell, a data table or a supported built-in")
            elif isinstance(f, ast.Attribute) and not (isinstance(f.value, ast.Name) and f.value.id == "data"):
                out.append(f"method call .{f.attr}(): not supported")
            elif isinstance(f, ast.Name) and f.id in model.cells:
                c = model.cells[f.id]
                if len(n.args) != len(c.params) or n.keywords:
                    out.append(f"call of Cell {f.id} with {len(n.args)} positional arguments for "
                               f"{len(c.params)} parameters")
    for n in ast.walk(inst.fdef):
        if isinstance(n, ast.Assign) and any(isinstance(tg, ast.Name) and tg.id == model.time_param
                                             for tg in n.targets) and inst.kind == TIME:
            out.append(f"assignment to the month parameter {model.time_param} inside a Cell of the month")
    for n in ast.walk(inst.fdef):
        if isinstance(n, ast.Subscript):
            for m in ast.walk(n.value):
                if isinstance(m, ast.Name) and m.id == model.item_param:
                    out.append(f"item parameter {model.item_param} used inside a subscripted expression")
    data_index_uses = set()
    for n in ast.walk(inst.fdef):
        if isinstance(n, ast.Subscript):
            data_index_uses.add(id(n.slice))
            if isinstance(n.slice, ast.Tuple):
                data_index_uses.update(id(e) for e in n.slice.elts)
    for n in ast.walk(inst.fdef):
        if isinstance(n, ast.Name) and n.id == model.item_param and id(n) not in data_index_uses:
            out.append(f"item parameter {model.item_param} used as a value, not only as the policy's data index "
                       "(a reference to another policy is out of scope)")
    return sorted(set(out))


def build(cfg, base_dir, *, model=None, prepare_types=None):
    m = Model(cfg, base_dir) if model is None else model
    problems = []
    insts, roots = specialise(m, problems)
    type_warnings = (TypeInfer(m, insts).run() if prepare_types is None
                     else prepare_types(m, insts))
    an = Analyzer(m, insts)
    tp = m.time_param
    lookback_bounds = cfg.get("lookback_bounds", {})

    for k, inst in insts.items():
        for what in unsupported(inst, m):
            problems.append({"cell": inst.name, "what": what, "handled": "not schedulable (needs a hand-written rule)"})

    refs = {k: an.analyse(inst) for k, inst in insts.items()}

    # ---- purity: a Cell is "pure" when it cannot reach a cycle of references (it is then a plain function of
    # its month and the policy's data, and can be evaluated at any month on demand)
    edges = {k: {r.callee for r in rs} for k, rs in refs.items()}
    comps = _sccs(list(insts), edges)
    cyclic = set()
    for comp in comps:
        if len(comp) > 1 or comp[0] in edges.get(comp[0], ()):
            cyclic.update(comp)
    pure = {}

    def is_pure(k, seen=()):
        if k in pure: return pure[k]
        if k in cyclic: pure[k] = False; return False
        pure[k] = True
        r = all(is_pure(c) for c in edges.get(k, ()))
        pure[k] = r
        return r
    for k in insts: is_pure(k)

    # ---- stateless Cells that can raise on a condition of the month (directly, or through the stateless Cells they
    # read) are evaluated where they are read, as functions computed once per month on first read, not every month:
    # their checks then fire exactly where the model evaluates them (a check on data that holds only from some
    # month on must not fire in months the model never evaluates)
    def month_raise(inst):
        """A raise whose condition depends on the month (a check that can hold in some months and not in others,
        such as 'no scenario rate before month X'). A check on the data alone fails in every month the model
        evaluates, so evaluating it in more months changes nothing."""
        dep = {tp}
        for _ in range(4):                     # locals computed from the month
            for n in ast.walk(inst.fdef):
                if isinstance(n, ast.Assign) and any(isinstance(m, ast.Name) and m.id in dep for m in ast.walk(n.value)):
                    dep.update(tg.id for tg in n.targets if isinstance(tg, ast.Name))

        def walk(stmts, conds):
            for st in stmts:
                if isinstance(st, ast.Raise):
                    if any(isinstance(m, ast.Name) and m.id in dep for c in conds for m in ast.walk(c)):
                        return True
                elif isinstance(st, ast.If):
                    if walk(st.body, conds + [st.test]) or walk(st.orelse, conds + [st.test]):
                        return True
            return False
        return walk(inst.fdef.body, [])
    raises_own = {k: month_raise(i) for k, i in insts.items()}
    raising = {}

    def can_raise(k, seen=frozenset()):
        if k in raising: return raising[k]
        if k in seen: return False
        r = raises_own[k] or any(can_raise(c, seen | {k}) for c in edges.get(k, ()) if pure.get(c))
        raising[k] = r
        return r
    lazy = {k for k, i in insts.items() if i.kind == TIME and pure[k] and can_raise(k)}

    # ---- classify every reference. A read of a later month of a Cell that carries state is scheduled by DELAYING
    # the reader (retiming): each Cell of the month gets a delay d >= 0 and is computed, in the loop's iteration t0,
    # for its own month t0 - d; a read by X of Y at month t + o needs d(X) >= d(Y) + o (longest path; a cycle
    # with a positive total is a true circularity across months). Its look-back is then d(X) - d(Y) - o months.
    hist_depth = {}                  # time instance -> deepest look-back (months) read through history
    same_month = {k: set() for k in insts}
    func_needed = set()
    timed = []                       # (reader, ref) to place with delays
    for k, rs in refs.items():
        inst = insts[k]
        for r in rs:
            callee = insts[r.callee]
            if callee.kind == CONST:
                r.mode = "const"; continue
            if callee.kind != TIME:
                continue
            if callee.generic:
                if pure[r.callee]:
                    r.mode = "func"; func_needed.add(r.callee)
                else:
                    problems.append({"cell": inst.name, "what": f"calls {callee.cell.name} with a value for "
                                     f"{', '.join(callee.generic)} known only at run time, and {callee.cell.name} "
                                     "carries state", "handled": "not schedulable"})
                    r.mode = "unschedulable"
                continue
            if inst.kind == CONST:
                if pure[r.callee]:
                    r.mode = "func"; func_needed.add(r.callee)
                else:
                    problems.append({"cell": inst.name, "what": f"constant Cell reads time Cell {callee.name}, "
                                     "which carries state", "handled": "not schedulable"})
                continue
            if inst.kind == KEYED:
                # standalone analysis of a keyed Cell: its references are classified at each call site
                r.mode = "keyed-own"; continue
            off = offset_of(r.when, tp)
            if off is not None and off[0] is None and off[1] is not None and \
                    (callee.cell.name in lookback_bounds or callee.name in lookback_bounds):
                # the analysis proves the latest month read; the configuration declares the earliest
                bnd = lookback_bounds.get(callee.name, lookback_bounds.get(callee.cell.name))
                off = (-bnd, off[1])
                r.declared_bound = bnd
            r.offset = off
            bounded = off is not None and off[0] is not None and off[1] is not None
            if r.callee in lazy:
                r.mode = "func"; func_needed.add(r.callee)
            elif bounded and (off[1] <= 0 or not pure[r.callee]):
                timed.append((k, r))
            elif pure[r.callee]:
                r.mode = "func"; func_needed.add(r.callee)
            elif callee.cell.name in lookback_bounds or callee.name in lookback_bounds:
                d = lookback_bounds.get(callee.name, lookback_bounds.get(callee.cell.name))
                r.mode = "hist"; r.declared_bound = d
                hist_depth[r.callee] = max(hist_depth.get(r.callee, 0), d)
                same_month[k].add(r.callee)
            else:
                problems.append({"cell": inst.name, "what": f"reads a month that is not t plus a bounded offset "
                                 f"of {callee.name}, which carries state (month read: {r.when})",
                                 "handled": "not schedulable statically"})
                r.mode = "unschedulable"
    delay = {k: 0 for k, i in insts.items() if i.kind == TIME}
    for it in range(len(delay) + 2):
        changed = False
        for k, r in timed:
            need = delay[r.callee] + r.offset[1]
            if need > delay[k]:
                delay[k] = need; changed = True
        if not changed:
            break
        if it == len(delay) + 1 or max(delay.values()) > 10000:
            cyc = sorted({insts[k].name for k, r in timed if r.offset[1] > 0})
            problems.append({"cell": ", ".join(cyc), "what": "reads a later month on a cycle of references across "
                             "months (no delay of the readers can order it)", "handled": "not schedulable"})
            delay = {k: 0 for k in delay}
            break
    for k, r in timed:
        kmin = delay[k] - delay[r.callee] - r.offset[1]
        kmax = delay[k] - delay[r.callee] - r.offset[0]
        r.k = (kmin, kmax)
        if kmax == 0 and r.via is None:
            r.mode = "cur"; same_month[k].add(r.callee)
        else:
            r.mode = "hist"
            hist_depth[r.callee] = max(hist_depth.get(r.callee, 0), kmax)
            if kmin == 0: same_month[k].add(r.callee)
    delayed = {insts[k].name: d for k, d in delay.items() if d}

    # pure functions needed transitively
    stack = list(func_needed)
    while stack:
        k = stack.pop()
        for r in refs[k]:
            if insts[r.callee].kind == TIME and r.callee not in func_needed:
                func_needed.add(r.callee); stack.append(r.callee)

    # keyed Cells that read time Cells must run inside a month (they read history)
    keyed_reads_time = {k for k, inst in insts.items() if inst.kind == KEYED and
                        any(insts[r.callee].kind == TIME for r in refs[k])}

    # ---- order: constants first (dependency order), then the month body
    order_hint = {n: i for i, n in enumerate(m.order)}
    const_keys = [k for k, i in insts.items() if i.kind == CONST]
    time_keys = [k for k, i in insts.items() if i.kind == TIME]

    def topo(keys, deps):
        keys = sorted(keys, key=lambda k: (order_hint[insts[k].cell.name], insts[k].name))
        done, out, visiting = set(), [], set()
        cycles = []

        def visit(k, path):
            if k in done: return
            if k in visiting:
                cycles.append(path[path.index(k):] + [k]); return
            visiting.add(k)
            for d in sorted(deps.get(k, ()), key=lambda k: (order_hint[insts[k].cell.name], insts[k].name)):
                if d in deps or d in keys:
                    visit(d, path + [k])
            visiting.discard(k); done.add(k); out.append(k)
        for k in keys: visit(k, [])
        return out, cycles

    cdeps = {k: {r.callee for r in refs[k] if insts[r.callee].kind == CONST} for k in const_keys}
    const_order, ccyc = topo(const_keys, cdeps)
    month_order, mcyc = topo(time_keys, {k: same_month[k] for k in time_keys})
    for cyc in ccyc + mcyc:
        problems.append({"cell": insts[cyc[0]].name, "what": "cycle within one month: " +
                         " -> ".join(insts[c].name for c in cyc), "handled": "not schedulable"})

    S = Schedule()
    S.model, S.insts, S.roots, S.refs = m, insts, roots, refs
    S.pure, S.cyclic, S.hist_depth = pure, cyclic, hist_depth
    S.const_order, S.month_order = const_order, month_order
    S.func_needed = func_needed
    S.keyed = [k for k, i in insts.items() if i.kind == KEYED]
    S.keyed_reads_time = keyed_reads_time
    S.problems = problems
    S.type_warnings = type_warnings
    S.horizon = (m.horizon_cell, ())
    S.same_month = same_month
    S.delay = delay
    S.lazy = lazy
    S.delayed = delayed
    return S


def ring_size(depth):
    n = 1
    while n < depth + 1: n *= 2
    return n


# ------------------------------------------------------------------------------------------- report
def constructs(S):
    """Per instance: which constructs its formula contains and how each was handled."""
    m, insts = S.model, S.insts
    rows = []
    for k in S.const_order + S.month_order + S.keyed:
        inst = insts[k]
        c = inst.cell
        feats = []
        nif = sum(isinstance(n, (ast.If, ast.IfExp)) for n in ast.walk(inst.fdef))
        if nif: feats.append(f"{nif} branch(es) -> C if/else or ?: inside the Cell's block (only the taken side runs)")
        if any(isinstance(n, ast.Raise) for n in ast.walk(inst.fdef)):
            feats.append("raise -> error flag for the policy (value 0), reported by the driver")
        subs = sorted({n.value.func.attr for n in ast.walk(inst.fdef) if isinstance(n, ast.Subscript)
                       and isinstance(n.value, ast.Call) and isinstance(n.value.func, ast.Attribute)})
        if subs: feats.append("table lookup " + ", ".join(subs) + " -> bounds-checked array read")
        if any(isinstance(n, ast.BinOp) and isinstance(n.op, ast.Pow) for n in ast.walk(inst.fdef)):
            feats.append("** -> C pow")
        for r in S.refs[k]:
            ci = insts[r.callee]
            if r.mode == "hist":
                lag = f"t{r.offset[0]:+d}" if r.offset[0] == r.offset[1] else f"t+[{r.offset[0]},{r.offset[1]}]"
                feats.append(f"reads {ci.name}({lag})" + (f" via {insts[r.via].name}" if r.via else "") +
                             f" -> ring buffer of {ring_size(S.hist_depth[r.callee])}")
            elif r.mode == "func":
                feats.append(f"reads {ci.name} at a data-dependent month ({r.when}) -> {ci.name} is pure "
                             "(no state), evaluated on demand as a function")
        if inst.bind:
            feats.append("specialised on " + ", ".join(f"{p}={v[1]}" for p, v in inst.bind.items()) +
                         " (constant argument folded, dead branches removed)")
        kind = {CONST: "constant per policy", TIME: "function of the month", KEYED: "keyed by " +
                ", ".join(c.params)}[inst.kind]
        if inst.kind == TIME and k in S.cyclic: kind += " (state chain)"
        elif inst.kind == TIME and S.pure.get(k): kind += " (pure)"
        rows.append({"instance": inst.name, "cell": c.name, "kind": kind, "type": inst.type,
                     "history": ring_size(S.hist_depth[k]) if k in S.hist_depth else 0,
                     "constructs": feats})
    return rows


def report_md(S):
    m, insts = S.model, S.insts
    L = []
    L.append("# Schedule report (generated by looptool)\n")
    L.append(f"Cells in formulas: {len(m.cells)}; instances after specialisation: {len(insts)} "
             f"({len(S.const_order)} constant per policy, {len(S.month_order)} per month, {len(S.keyed)} keyed).\n")
    L.append("## Problems (not schedulable / hand-written rules)\n")
    L.append("None.\n" if not S.problems else "\n".join(f"- {p['cell']}: {p['what']} ({p['handled']})"
                                                         for p in S.problems) + "\n")
    if S.type_warnings:
        L.append("## Type warnings\n")
        for k, v in S.type_warnings.items(): L.append(f"- {k}: {'; '.join(v)}")
        L.append("")
    L.append("## Carried state (history kept between months)\n")
    L.append("| time Cell | deepest look-back (months) | ring size | why |\n|---|---|---|---|")
    for k in S.month_order:
        if k in S.hist_depth:
            readers = sorted({insts[c].name + (f" via {insts[r.via].name}" if r.via else "")
                              for c, rs in S.refs.items() for r in rs if r.callee == k and r.mode == "hist"})
            L.append(f"| {insts[k].name} | {S.hist_depth[k]} | {ring_size(S.hist_depth[k])} | read by "
                     f"{', '.join(readers)} |")
    L.append("\n## State chains (Cells on a cycle of references across months)\n")
    L.append(", ".join(sorted(insts[k].name for k in S.cyclic)) + "\n")
    L.append("## Evaluated on demand (pure Cells read at data-dependent months)\n")
    L.append(", ".join(sorted(insts[k].name for k in S.func_needed)) + "\n")
    L.append("## Order: constants per policy\n")
    L.append(" -> ".join(insts[k].name for k in S.const_order) + "\n")
    L.append("## Order: one month\n")
    L.append(" -> ".join(insts[k].name for k in S.month_order) + "\n")
    L.append("## Per instance\n")
    L.append("| instance | kind | type | ring | constructs and handling |\n|---|---|---|---|---|")
    for r in constructs(S):
        L.append(f"| {r['instance']} | {r['kind']} | {r['type']} | {r['history'] or ''} | "
                 f"{'<br>'.join(r['constructs'])} |")
    return "\n".join(L) + "\n"
