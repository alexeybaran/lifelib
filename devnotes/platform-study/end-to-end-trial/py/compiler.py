"""Compile a typed model via a fresh private staging directory."""
import ast
import copy
import json
import sys
from pathlib import Path
from time import perf_counter

ROOT = Path(__file__).resolve().parents[2]
A = ROOT / "authoring-trial"
sys.path.extend(map(str, (A, A / "py")))
import lower
from lower import e, fn, expr, save, patch
from models import revision, product


def annual_split(cells):
    """Keep the original event prefix separate from year-close predicates.

    Require the original scan header, guards and event. Append only year-
    invariant Boolean conditions evaluated after a false prefix, at consumers.
    """
    base = fn(revision("base")[0]["is_wd_year"])
    f = fn(cells["is_wd_year"])
    if not any(isinstance(n, ast.For) for n in f.body):
        return cells
    cut = len(base.body) - 1
    if (list(map(ast.dump, f.body[:cut])) != list(map(ast.dump, base.body[:cut]))
            or ast.dump(f.body[-1]) != ast.dump(base.body[-1])):
        raise ValueError(f"{f.name}:{f.lineno} unsupported scan structure")
    clauses = []
    for stmt in f.body[cut:-1]:
        def safe(n):
            if isinstance(n, ast.BoolOp):
                return all(map(safe, n.values))
            if isinstance(n, ast.Compare):
                terms = [n.left, *n.comparators]
                return all((isinstance(x, ast.Constant) and type(x.value) is int)
                           or ast.unparse(x) in {"policy_year(t)", "subaccount_count()"} for x in terms)
            return False
        if not (isinstance(stmt, ast.If) and not stmt.orelse and len(stmt.body) == 1
                and ast.unparse(stmt.body[0]) == "return True" and safe(stmt.test)):
            raise ValueError(f"{f.name}:{stmt.lineno} expected year-invariant true clause")
        clauses.append(stmt.test)
    if not clauses:
        return cells
    class AtClose(ast.NodeTransformer):
        def visit_Call(self, n):
            if ast.unparse(n.func) == f.name:
                if ast.unparse(n.args[0]) not in {"t", "anniv_mth(t)"}:
                    raise ValueError(f"{f.name}:{n.lineno} unproved consumer")
                return ast.BoolOp(ast.Or(), [n, *copy.deepcopy(clauses)])
            return self.generic_visit(n)
    out = {k: ast.unparse(AtClose().visit(fn(v))) for k, v in cells.items()}
    out[f.name] = ast.unparse(base)
    return out


def typed(root):
    lower.typed_keys(root)
    patch(root / "precision.py", 'if op == "local": return bp',
          'if op in ("local","param"): return bp')
    lower.acceptance.instrument(root)


def stage(root, case):
    model = case.split("-")[0] if "-" in case else "va"
    cfg, book, schema = e.stage(root, model, "base")
    raw = e.read(root / "formulas.json")
    if model == "va":
        cells, refs = revision(case)
        lower.prepare(root, annual_split(cells), refs)
        schema["quantities"].extend(lower.EXTRA)
        schema["calls"].update({k:[k] for k in lower.EXTRA})
    else:
        cells, refs = product(case, raw["Projection"])
        typed(root)
    raw["Projection"].update(cells)
    save(root / "formulas.json", raw)
    strict_types(root)
    return model, cfg, book, schema, cells


def strict_types(root):
    """Reuse the scheduler's single inference pass. No separate py/bind.py."""
    model = root / "looptool/model.py"
    export = root / "looptool/export_schedule.py"
    patch(model, 'inst.type = F\n            for k, v',
          'raise TypeError(f"{inst.name}:1 unresolved result")\n            for k, v')
    patch(model, 'if v is None: inst.locals[k] = F', '''if v is None: raise TypeError(f"{inst.name}:1 unresolved {k}")
            if inst.kind == KEYED and (inst.cell.name not in self.key_param_types
                                       or None in inst.param_types):
                raise TypeError(f"{inst.name}:1 unresolved key")
            f = inst.cell.fdef
            declared = {"float": F, "int": I, "bool": B}
            def check(node, actual):
                if node is not None and declared.get(ast.unparse(node)) != actual:
                    raise TypeError(f"{inst.name}:{node.lineno} expected {ast.unparse(node)}, inferred {actual}")
            check(f.returns, inst.type)
            if inst.kind == KEYED:
                for a, t in zip(f.args.args, inst.param_types):
                    check(a.annotation, t)
            elif inst.kind == TIME:
                check(f.args.args[0].annotation, I)''')
    patch(export, 'callee = g.S.insts[key]\n        ty = callee.type',
          '''callee = g.S.insts[key]
        if callee.kind == KEYED and [t for _, t in args] != list(callee.param_types):
            raise TypeError(f"{self.inst.name}:{n.lineno} inconsistent keys for {nm}")
        ty = callee.type''')
    # TypeInfer.expr can stop at a comparison without seeing its operands.
    # Visit reachable calls directly after the local environment is populated.
    patch(model, "self.block(inst.fdef.body, env, inst, rets)",
          """self.block(inst.fdef.body, env, inst, rets)
                for call, _ in inst.calls:
                    self.expr(call, env, inst)""")
    # Raw unsupported schedules are diagnostic only. The effective export
    # (after checked annual/position lowering) must always succeed.
    patch(root/"derive.py", "except RuntimeError as exc:", "except (RuntimeError, TypeError) as exc:")
