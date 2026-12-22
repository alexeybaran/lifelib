"""Load a model written as relationships (one Python `def` per Cell), fold its References, specialise Cells on
constant extra arguments, and infer the scalar type of every Cell instance.

Generic over models of the family: one Space of Cells, an item parameter (the policy), a time parameter.
Nothing here names a MYGA Cell; the model-specific facts come from the declared configuration."""
import ast, copy, json, os

TIME, CONST, KEYED = "time", "const", "keyed"          # Cell kinds by signature


class Cell:
    def __init__(self, name, src, time_param):
        self.name, self.src = name, src
        mod = ast.parse(src)
        fdefs = [n for n in mod.body if isinstance(n, ast.FunctionDef)]
        if len(fdefs) != 1 or fdefs[0].name != name:
            raise ValueError(f"{name}: source must hold exactly one def {name}(...)")
        self.fdef = fdefs[0]
        self.params = [a.arg for a in self.fdef.args.args]
        if not self.params:
            self.kind = CONST
        elif self.params[0] == time_param:
            self.kind = TIME
        else:
            self.kind = KEYED
        body = self.fdef.body
        if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant) \
                and isinstance(body[0].value.value, str):
            body = body[1:]                                   # drop the docstring
        self.fdef.body = body

    def code_without_doc(self):
        """The formula as the modeller wrote it, docstring removed: used for the comment above generated code."""
        lines = self.src.splitlines()
        out, skip, q = [], False, None
        for i, ln in enumerate(lines):
            s = ln.strip()
            if not out:
                out.append(ln); continue
            if len(out) == 1 and not skip and (s.startswith('"""') or s.startswith("'''")):
                q = s[:3]
                if s.count(q) >= 2 and len(s) > 3:
                    continue
                skip = True; continue
            if skip:
                if q in s:
                    skip = False
                continue
            out.append(ln)
        return "\n".join(l.rstrip() for l in out if l.strip())


class Model:
    def __init__(self, cfg, base_dir):
        self.cfg = cfg
        mdir = os.path.join(base_dir, cfg["model_dir"])
        self.model_dir = mdir
        J = lambda f: json.load(open(os.path.join(mdir, f)))
        f = J(cfg.get("formulas", "formulas.json"))
        space = cfg["space"]
        self.time_param, self.item_param = cfg["time_param"], cfg["item_param"]
        srcs = dict(f[space])
        # adjusted Cells: a file of {cell: new source} beside the configuration, replacing those Cells' formulas
        self.adjusted = {}
        if cfg.get("adjustments"):
            adj = json.load(open(os.path.join(base_dir, cfg["adjustments"])))
            for n, src in adj["cells"].items():
                self.adjusted[n] = {"original": srcs.get(n), "adjusted": src}
                srcs[n] = src
            self.added_refs = adj.get("refs", {})
        self.sources = srcs
        self.cells = {n: Cell(n, s, self.time_param) for n, s in srcs.items()}
        self.order = list(srcs.keys())
        self.refs = {}
        for k, v in J("refs.json")["refs"].items():
            kind, val = v["kind"], v["value"]
            self.refs[k] = {"int": int, "bool": bool, "float": float.fromhex, "inttuple": tuple}[kind](val)
        for k, v in getattr(self, "added_refs", {}).items():           # References added by the adjustments
            self.refs[k] = {"int": int, "bool": bool, "float": float.fromhex, "inttuple": tuple}[v["kind"]](v["value"])
        for k, v in cfg.get("refs_override", {}).items():                 # a model variant (DV01 at 25 bp)
            self.refs[k] = {"int": int, "bool": bool, "float": float.fromhex, "inttuple": tuple}[v["kind"]](v["value"])
        self.data = J("data.json")
        res = J(cfg.get("results", "results.json"))
        self.quantities = res["quantities"]
        self.calls = res.get("calls") or {q: [q] for q in self.quantities}
        self.T = res["T"]
        self.horizon_cell = cfg["horizon_cell"]


# ----------------------------------------------------------------------------------------------- folding
def _truth(v):
    return bool(v)


class Folder(ast.NodeTransformer):
    """Substitute References and bound parameters by constants, fold constant tests and arithmetic that IEEE
    double arithmetic gives identically everywhere (+ - * / and comparisons; ** is left to the run-time pow),
    and prune branches whose test is constant."""

    def __init__(self, refs, bindings, params_shadow):
        self.refs, self.bind, self.shadow = refs, bindings, params_shadow

    @staticmethod
    def const(v, label=None):
        c = ast.Constant(value=v)
        c._label = label
        return c

    def visit_Name(self, node):
        if isinstance(node.ctx, ast.Load):
            if node.id in self.bind:
                v, lab = self.bind[node.id]
                return ast.copy_location(self.const(v, lab), node)
            if node.id in self.refs and node.id not in self.shadow:
                return ast.copy_location(self.const(self.refs[node.id], node.id), node)
        return node

    def visit_UnaryOp(self, node):
        self.generic_visit(node)
        o = node.operand
        if isinstance(o, ast.Constant) and not isinstance(o.value, str):
            if isinstance(node.op, ast.Not):
                return ast.copy_location(self.const(not o.value), node)
            if isinstance(node.op, ast.USub):
                return ast.copy_location(self.const(-o.value), node)
        return node

    def visit_BinOp(self, node):
        self.generic_visit(node)
        a, b = node.left, node.right
        if isinstance(a, ast.Constant) and isinstance(b, ast.Constant) and \
                type(node.op) in (ast.Add, ast.Sub, ast.Mult, ast.Div) and \
                not isinstance(a.value, str) and not isinstance(b.value, str):
            try:
                v = {ast.Add: lambda x, y: x + y, ast.Sub: lambda x, y: x - y, ast.Mult: lambda x, y: x * y,
                     ast.Div: lambda x, y: x / y}[type(node.op)](a.value, b.value)
            except ZeroDivisionError:
                return node
            return ast.copy_location(self.const(v), node)
        return node

    def visit_Compare(self, node):
        self.generic_visit(node)
        vals = [node.left] + node.comparators
        if all(isinstance(v, ast.Constant) for v in vals):
            ops = {ast.Eq: lambda x, y: x == y, ast.NotEq: lambda x, y: x != y, ast.Lt: lambda x, y: x < y,
                   ast.LtE: lambda x, y: x <= y, ast.Gt: lambda x, y: x > y, ast.GtE: lambda x, y: x >= y}
            r = True
            for op, x, y in zip(node.ops, vals, vals[1:]):
                if type(op) not in ops:
                    return node
                r = r and ops[type(op)](x.value, y.value)
            return ast.copy_location(self.const(r), node)
        return node

    def visit_BoolOp(self, node):
        self.generic_visit(node)
        is_and = isinstance(node.op, ast.And)
        vals = []
        for v in node.values:
            if isinstance(v, ast.Constant):
                if is_and and not _truth(v.value) or (not is_and) and _truth(v.value):
                    if not vals:
                        return v                         # short-circuits on a constant
                    vals.append(v); break
                if v is node.values[-1]:
                    vals.append(v)
                continue                                 # truthy (and) / falsy (or) constant: drop
            vals.append(v)
        if len(vals) == 1:
            return vals[0]
        node.values = vals
        return node

    def visit_IfExp(self, node):
        self.generic_visit(node)
        if isinstance(node.test, ast.Constant):
            return node.body if _truth(node.test.value) else node.orelse
        return node

    def unroll(self, s):
        """A `for v in range(...)` whose range folds to constants: the body once per value, v bound to it.
        Returns the statements, or None when the loop is not of that form (left for the diagnostics)."""
        it = s.iter
        if not (isinstance(it, ast.Call) and isinstance(it.func, ast.Name) and it.func.id == "range"
                and isinstance(s.target, ast.Name) and not s.orelse and 1 <= len(it.args) <= 3):
            return None
        if any(isinstance(n, (ast.Break, ast.Continue)) for n in ast.walk(s)):
            return None
        args = [self.visit(a) for a in it.args]
        if not all(isinstance(a, ast.Constant) and isinstance(a.value, int) and not isinstance(a.value, bool)
                   for a in args):
            return None
        rng = range(*[a.value for a in args])
        if len(rng) > 64:
            return None
        out = []
        for v in rng:
            sub = Folder(self.refs, dict(self.bind, **{s.target.id: (v, str(v))}), self.shadow - {s.target.id})
            body = sub.fold_block(copy.deepcopy(s.body))
            out.extend(body)
            if body and terminates(body[-1:]):
                break
        return out

    def fold_block(self, stmts):
        out = []
        for s in stmts:
            if isinstance(s, ast.For) and (u := self.unroll(s)) is not None:
                out.extend(u)
            elif isinstance(s, ast.If):
                s.test = self.visit(s.test)
                if isinstance(s.test, ast.Constant):
                    out.extend(self.fold_block(s.body if _truth(s.test.value) else s.orelse))
                else:
                    s.body = self.fold_block(s.body) or [ast.Pass()]
                    s.orelse = self.fold_block(s.orelse)
                    out.append(s)
            else:
                out.append(self.visit(s))
            if out and terminates(out[-1:]):
                break                                    # what follows is unreachable
        return out


def terminates(stmts):
    """True when every path through `stmts` ends in return or raise."""
    if not stmts:
        return False
    s = stmts[-1]
    if isinstance(s, (ast.Return, ast.Raise)):
        return True
    if isinstance(s, ast.If):
        return terminates(s.body) and terminates(s.orelse)
    return False


def fold_cell(cell, refs, bindings, stable=None):
    """The instance's formula: References and bound parameters folded; then, unless `stable` is None, the stable
    single-precision forms (looptool/stable_forms.py; `stable` is the model's Cell names)."""
    fdef = copy.deepcopy(cell.fdef)
    locals_ = {n.id for n in ast.walk(fdef) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)}
    f = Folder(refs, bindings, locals_ | set(cell.params))
    fdef.body = f.fold_block(fdef.body)
    fdef._rewrites = []
    if stable is not None:
        from .stable_forms import apply
        apply(fdef, stable)
    return fdef


# ----------------------------------------------------------------------------------------------- instances
class Instance:
    """A Cell with its extra (non-time) arguments bound to constants: claims(t, DEATH) -> claims_DEATH(t)."""

    def __init__(self, key, cell, name, bindings, fdef):
        self.key, self.cell, self.name, self.bind, self.fdef = key, cell, name, bindings, fdef
        self.kind = cell.kind
        self.type = None
        self.calls = []                      # (ast.Call node, callee key)
        self.generic = []                    # extra parameters kept (values known only at run time)


def cell_calls(fdef, cells):
    for n in ast.walk(fdef):
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in cells:
            yield n


class _Generic:
    def __repr__(self): return "*"
    def __lt__(self, o): return False
    def __gt__(self, o): return True


GENERIC = _Generic()


def specialise(model, problems):
    """Instances reachable from the result calls. Extra arguments of time Cells must fold to constants; keyed
    and constant Cells get one instance each."""
    cells, refs = model.cells, (model.refs if model.cfg.get("fold_references", True) else {})
    insts, work = {}, []

    def key_for(callee, argnodes, where):
        c = cells[callee]
        if c.kind == TIME and len(c.params) > 1:
            vals, labels = [], []
            for p, a in zip(c.params[1:], argnodes[1:]):
                if p == model.cfg.get("dense_phases", {}).get(callee, {}).get("name"):
                    vals.append(GENERIC); labels.append("dense")
                    continue
                if not isinstance(a, ast.Constant):
                    # a value known only at run time: a generic instance, which keeps the parameter; the
                    # schedule accepts it only where the Cell carries no state (evaluated as a function)
                    vals.append(GENERIC); labels.append("any")
                    continue
                vals.append(a.value); labels.append(getattr(a, "_label", None) or str(a.value))
            return (callee, tuple(vals), tuple(labels))
        return (callee, (), ())

    def ensure(k):
        callee, vals, labels = k
        kk = (callee, vals)
        if kk not in insts:
            c = cells[callee]
            bind = {p: (v, l) for p, v, l in zip(c.params[1:], vals, labels) if v is not GENERIC}
            name = callee + "".join("_" + l for l in labels)
            fdef = fold_cell(c, refs, bind, cells if model.cfg.get("stable_forms", True) else None)
            insts[kk] = Instance(kk, c, name, bind, fdef)
            insts[kk].generic = [p for p, v in zip(c.params[1:], vals) if v is GENERIC]
            dense = model.cfg.get("dense_phases", {}).get(callee)
            if dense and insts[kk].generic != [dense["name"]]:
                raise ValueError(f"{callee}: unresolved additional coordinates of a dense Cell")
            work.append(kk)
        return kk

    roots = {}
    for q in model.quantities:
        call = model.calls[q]
        callee, extra = call[0], call[1:]
        nodes = [None] + [Folder.const(model.refs[e], e) if isinstance(e, str) else Folder.const(e, str(e))
                          for e in extra]
        k = key_for(callee, nodes, "results")
        roots[q] = ensure(k)
    ensure((model.horizon_cell, (), ()))
    if model.cfg.get("start_cell"):                  # the first month of the month loop (a constant)
        ensure((model.cfg["start_cell"], (), ()))
    while work:
        inst = insts[work.pop()]
        for n in cell_calls(inst.fdef, cells):
            k = key_for(n.func.id, n.args if n.args else [], inst.name)
            if k is None:
                continue
            kk = ensure(k)
            n._inst = kk
            inst.calls.append((n, kk))
    return insts, roots


# ----------------------------------------------------------------------------------------------- types
F, I, B = "f", "i", "b"


def join(a, b, warn=None):
    if a is None: return b
    if b is None or a == b: return a
    s = {a, b}
    if s == {I, B}: return I
    if F in s:
        if warn is not None: warn.append(f"mixes {a} and {b}")
        return F
    return F


def arith(a, b):
    if F in (a, b): return F
    if a is None or b is None: return None
    return I


class TypeInfer:
    def __init__(self, model, insts):
        self.m, self.insts = model, insts
        self.key_param_types = {}                # keyed Cell name -> type of its parameter(s)
        self.warnings = {}

    def data_type(self, name, indexed):
        meta = self.m.data[name]
        if meta["kind"] == "scalar":
            v = meta["value"]
            return F if isinstance(v, float) else (B if isinstance(v, bool) else I)
        return F if meta["dtype"].startswith("float") else I

    def expr(self, n, env, inst):
        T = lambda x: self.expr(x, env, inst)
        if isinstance(n, ast.Constant):
            v = n.value
            return B if isinstance(v, bool) else I if isinstance(v, int) else F if isinstance(v, float) else "s"
        if isinstance(n, ast.Name):
            if n.id in env: return env[n.id]
            if n.id == self.m.time_param: return I
            if n.id == self.m.item_param: return I
            if n.id in self.m.refs:
                v = self.m.refs[n.id]
                return B if isinstance(v, bool) else I if isinstance(v, int) else F
            return None
        if isinstance(n, ast.BinOp):
            a, b = T(n.left), T(n.right)
            if isinstance(n.op, ast.Div): return F
            if isinstance(n.op, ast.Pow): return F if F in (a, b) else I
            return arith(a, b)
        if isinstance(n, ast.UnaryOp):
            if isinstance(n.op, ast.Not): return B
            t = T(n.operand)
            return I if t == B else t
        if isinstance(n, ast.BoolOp):
            ts = [T(v) for v in n.values]
            r = None
            for t in ts: r = join(r, t)
            return B if all(t == B for t in ts) else r
        if isinstance(n, ast.Compare): return B
        if isinstance(n, ast.IfExp): return join(T(n.body), T(n.orelse))
        if isinstance(n, ast.Subscript):
            base = n.value
            if isinstance(base, ast.Call) and isinstance(base.func, ast.Attribute):
                return self.data_type(base.func.attr, True)
            return None
        if isinstance(n, ast.JoinedStr): return "s"
        if isinstance(n, ast.Call):
            f = n.func
            if isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name) and f.value.id == "data":
                return self.data_type(f.attr, False)
            if isinstance(f, ast.Name):
                if f.id == "int": return I
                if f.id == "float": return F
                if f.id == "bool": return B
                if f.id in ("min", "max"):
                    r = None
                    for a in n.args: r = join(r, T(a))
                    return r
                if f.id == "abs": return T(n.args[0])
                if f.id in ("expm1", "log1p"): return F
                if f.id == "round": return F if len(n.args) == 2 else I
                if f.id in self.m.cells:
                    k = getattr(n, "_inst", None)
                    if k is not None and k in self.insts:
                        callee = self.insts[k]
                        if callee.kind == KEYED:
                            pt = [T(a) for a in n.args]
                            old = self.key_param_types.get(callee.cell.name)
                            new = tuple(join(o, p) for o, p in zip(old or [None] * len(pt), pt))
                            if new != old:
                                self.key_param_types[callee.cell.name] = new
                                self.changed = True
                        return callee.type
            return None
        return None

    def block(self, stmts, env, inst, rets):
        for s in stmts:
            if isinstance(s, ast.Return):
                rets.append(self.expr(s.value, env, inst) if s.value is not None else None)
            elif isinstance(s, ast.Assign):
                t = self.expr(s.value, env, inst)
                for tg in s.targets:
                    w = []
                    env[tg.id] = join(env.get(tg.id), t, w)
                    if w: self.warnings.setdefault(inst.name, []).append(f"local {tg.id} " + w[0])
            elif isinstance(s, ast.If):
                self.expr(s.test, env, inst)
                self.block(s.body, env, inst, rets)
                self.block(s.orelse, env, inst, rets)
            elif isinstance(s, ast.Expr):
                self.expr(s.value, env, inst)

    def run(self):
        for it in range(52):
            self.changed = False
            self.warnings = {}                   # kept from the last (stable) pass only
            for inst in self.insts.values():
                env = {}
                if inst.kind == KEYED:
                    pts = self.key_param_types.get(inst.cell.name) or [I] * len(inst.cell.params)
                    env = {p: t for p, t in zip(inst.cell.params, pts)}
                    inst.param_types = pts
                elif inst.generic:
                    env = {p: I for p in inst.generic}
                rets = []
                self.block(inst.fdef.body, env, inst, rets)
                inst.locals = {k: v for k, v in env.items() if k not in inst.cell.params}
                r = None
                w = []
                for t in rets:
                    if t is not None: r = join(r, t, w)
                if w: self.warnings.setdefault(inst.name, []).append("returns " + w[0])
                if r != inst.type:
                    inst.type = r; self.changed = True
            if not self.changed:
                break
        for inst in self.insts.values():
            if inst.type is None:
                self.warnings.setdefault(inst.name, []).append("type unknown, taken as float")
                inst.type = F
            for k, v in list(inst.locals.items()):
                if v is None: inst.locals[k] = F
        return self.warnings
