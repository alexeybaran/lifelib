"""Use the pilot scheduler with native expressions and explicit storage boundary types."""
from __future__ import annotations

import ast
from hashlib import sha256
import json
from pathlib import Path
import sys
import time

from poc import PILOT, inputs

sys.path.insert(0, str(PILOT))
from looptool.export_schedule import Exporter, JTrans, TY, lit, node
from looptool.model import B, F, I, CONST, KEYED, TIME, Cell, Model
from looptool.schedule import build


def native(julia, codon, *args):
    return node("native", "native", julia=julia, codon=codon, args=list(args))


class NativeExpressions(JTrans):
    """Emit language syntax for operations and use the pilot nodes for scheduled reads.

    Only cell results and backing data have a fixed storage type here. The language
    compiler infers expression and local-variable types as it compiles each body.
    """

    def ex(self, expr):
        if isinstance(expr, ast.Constant):
            return lit(expr.value)
        if isinstance(expr, ast.Name):
            name = expr.id
            if name == self.m.time_param and self.inst.kind == TIME:
                return node("month", I), I
            if name in self.inst.generic or name in self.inst.cell.params:
                return node("param", I, name=name), I
            if name in self.assigned:
                return node("local", "native", name=name), None
            raise ValueError(f"{self.inst.name}: unknown name {name}")
        if isinstance(expr, ast.Attribute):
            return super().ex(expr)
        if isinstance(expr, ast.Subscript):
            return self.subscript(expr)
        if isinstance(expr, ast.Call):
            return self.call(expr)
        if isinstance(expr, ast.BinOp):
            left, right = (self.ex(x)[0] for x in (expr.left, expr.right))
            op = expr.op
            for kind, j, c in (
                (ast.Add, "({0} + {1})", "({0} + {1})"),
                (ast.Sub, "({0} - {1})", "({0} - {1})"),
                (ast.Mult, "({0} * {1})", "({0} * {1})"),
                (ast.Div, "poc_div(ctx, {0}, {1})", "poc_div(st, {0}, {1})"),
                (ast.FloorDiv, "poc_fld(ctx, {0}, {1})", "poc_fld(st, {0}, {1})"),
                (ast.Mod, "poc_mod(ctx, {0}, {1})", "poc_mod(st, {0}, {1})"),
                (ast.Pow, "poc_pow(ctx, {0}, {1})", "poc_pow(st, {0}, {1})"),
            ):
                if isinstance(op, kind):
                    return native(j, c, left, right), None
        if isinstance(expr, ast.UnaryOp):
            value = self.ex(expr.operand)[0]
            if isinstance(expr.op, ast.Not):
                return native("(!poc_truth({0}))", "(not bool({0}))", value), B
            if isinstance(expr.op, ast.USub):
                return native("(-{0})", "(-{0})", value), None
            if isinstance(expr.op, ast.UAdd):
                return value, None
        if isinstance(expr, ast.BoolOp):
            args = [self.ex(value)[0] for value in expr.values]
            julia = " && " if isinstance(expr.op, ast.And) else " || "
            codon = " and " if isinstance(expr.op, ast.And) else " or "
            return native("(" + julia.join(f"poc_truth({{{i}}})" for i in range(len(args))) + ")",
                          "(" + codon.join(f"bool({{{i}}})" for i in range(len(args))) + ")",
                          *args), B
        if isinstance(expr, ast.Compare):
            ops = {ast.Eq: "==", ast.NotEq: "!=", ast.Lt: "<", ast.LtE: "<=",
                   ast.Gt: ">", ast.GtE: ">="}
            fmt = "({0}" + "".join(f" {ops[type(op)]} {{{i}}}" for i, op in enumerate(expr.ops, 1)) + ")"
            return native(fmt, fmt, *(self.ex(x)[0] for x in [expr.left, *expr.comparators])), B
        if isinstance(expr, ast.IfExp):
            return native("(poc_truth({0}) ? {1} : {2})", "({1} if bool({0}) else {2})",
                          *(self.ex(x)[0] for x in (expr.test, expr.body, expr.orelse))), None
        raise ValueError(f"{self.inst.name}: unsupported expression {ast.dump(expr)}")

    def index(self, expr):
        return native("poc_int({0})", "int({0})", self.ex(expr)[0])

    def subscript(self, expr):
        base = expr.value.func if isinstance(expr.value, ast.Call) else expr.value
        name = base.attr
        role = self.g.data.kind[name]
        dtype = self.g.data.dtype(name)
        if role == "policy":
            return node("data_policy", dtype, name=name), dtype
        indices = expr.slice.elts if isinstance(expr.slice, ast.Tuple) else [expr.slice]
        per_policy = name in self.g.data.ptables
        return node("data_table", dtype, name=name, per_policy=per_policy,
                    idx=[self.index(x) for x in indices[int(per_policy):]]), dtype

    def call(self, expr):
        if isinstance(expr.func, ast.Attribute):
            return super().call(expr)
        name = expr.func.id
        args = [self.ex(arg)[0] for arg in expr.args]
        if name in self.m.cells:
            # The scheduler establishes which reads need current values, rings or a call.
            return self.cell_ref(expr, name, [(arg, I) for arg in args])
        if name in ("bool", "int", "float"):
            return {
                "bool": native("poc_truth({0})", "bool({0})", *args),
                "int": native("poc_int({0})", "int({0})", *args),
                "float": native("poc_float({0})", "poc_float({0})", *args),
            }[name], None
        if name in ("min", "max", "abs"):
            jname = f"py{name}" if name in ("min", "max") else name
            cname = f"{name}_" if name in ("min", "max") else name
            if name == "abs":
                return native("abs({0})", "abs({0})", *args), None
            acc = args[0]
            for arg in args[1:]:
                acc = native(jname + "({0}, {1})", cname + "({0}, {1})", acc, arg)
            return acc, None
        if name in ("log1p", "expm1"):
            return native("pylog1p(ctx, poc_float({0}))" if name == "log1p" else "pyexpm1(poc_float({0}))",
                          "log1p_(st, poc_float({0}))" if name == "log1p" else "expm1_(poc_float({0}))",
                          *args), None
        if name == "round":
            func = "round_n" if len(args) == 2 else "round_i"
            fmt = "(%s, poc_float({0}), {1})" if len(args) == 2 else "(%s, poc_float({0}))"
            codon_func = "poc_round_n" if len(args) == 2 else func
            return native(func + fmt % "ctx", codon_func + fmt % "st", *args), None
        raise ValueError(f"{self.inst.name}: unsupported call {name}")

    def statements(self, stmts):
        out = []
        for stmt in stmts:
            if isinstance(stmt, ast.Return):
                value = self.ex(stmt.value)[0] if stmt.value is not None else lit(0)[0]
                j, c = {F: ("poc_float", "poc_float"), I: ("poc_int", "int"),
                        B: ("poc_truth", "bool")}[self.inst.type]
                out.append({"s": "return", "x": native(j + "({0})", c + "({0})", value)})
            elif isinstance(stmt, ast.Assign):
                name = stmt.targets[0].id
                out.append({"s": "set_param" if name in self.inst.cell.params else "native_assign",
                            "name": name, "x": self.ex(stmt.value)[0]})
            elif isinstance(stmt, ast.If):
                out.append({"s": "if", "c": native("poc_truth({0})", "bool({0})", self.ex(stmt.test)[0]),
                            "then": self.statements(stmt.body), "else": self.statements(stmt.orelse)})
            elif isinstance(stmt, ast.Raise):
                out.append({"s": "raise", "cell_id": self.X.cell_id(self.inst)})
            elif not isinstance(stmt, (ast.Pass, ast.Expr)):
                raise ValueError(f"{self.inst.name}: unsupported statement {ast.dump(stmt)}")
        return out

    def body(self, _):
        self.assigned = {n.id for n in ast.walk(self.inst.fdef) if isinstance(n, ast.Name)
                         and isinstance(n.ctx, ast.Store)}
        return {"locals": [], "stmts": self.statements(self.inst.fdef.body)}


class RuntimeAssumption(ast.NodeTransformer):
    def visit_Name(self, expr):
        if expr.id != "expense_maint":
            return expr
        return ast.parse("data.expense_maint()[idx]", mode="eval").body


def body_signature(cell):
    body = [ast.dump(stmt) for stmt in cell.fdef.body
            if not (isinstance(stmt, ast.Expr) and isinstance(stmt.value, ast.Constant)
                    and isinstance(stmt.value.value, str))]
    return sha256("\n".join(body).encode()).hexdigest()


def schedule(model_name, formula_sources):
    start = time.perf_counter()
    cfgdir = PILOT / "models" / model_name
    config = json.loads((cfgdir / "model_config.json").read_text())
    model = Model(config, str(cfgdir))
    baseline = json.loads((inputs(model_name) / "formulas.json").read_text())["Projection"]
    # Preserve the pilot's proved lowering adjustments. If edited, require an equivalent
    # adjustment explicitly instead of overwriting the user's executable cell.
    adjusted_abi = json.loads((Path(__file__).parent / "adjusted-julia.json").read_text())
    for name, source in formula_sources.items():
        cell = Cell(name, source, model.time_param)
        if name in model.adjusted:
            original = Cell(name, baseline[name], model.time_param)
            allowed = (body_signature(original), adjusted_abi[model_name].get(name))
            if body_signature(cell) not in allowed:
                raise ValueError(f"{name} has a pilot lowering adjustment. Update and verify that adjustment.")
            continue
        model.cells[name] = cell
    model.order = list(model.cells)
    # A homogeneous per-policy column is read at runtime. It is not a specialization constant.
    model.refs.pop("expense_maint")
    model.data["expense_maint"] = {"kind": "array", "dtype": "float64",
                                   "shape": [json.loads((inputs(model_name) / "results.json").read_text())["points"]]}
    for cell in model.cells.values():
        RuntimeAssumption().visit(cell.fdef)

    # Results from the pinned live model provide the storage ABI. Newly scheduled
    # instances introduced by the pilot adjustments use the pilot's published schema.
    fixture_types = json.loads((inputs(model_name) / "types.json").read_text())["types"]
    schema = json.loads((PILOT / "backends/schedule" / f"{model_name}.json").read_text())
    storage = {f["name"]: {"f64": F, "i64": I, "bool": B}[f["type"]]
               for f in [*schema["month"]["cells"], *schema["constants"],
                         *schema["pure_functions"], *schema["keyed_functions"]]}
    explicit = {"int": I, "bool": B, "float": F, "Int": I, "Bool": B, "Float64": F}
    annotations = {name: ast.parse(text).body[0].returns for name, text in formula_sources.items()}

    def supply_storage_types(_, instances):
        for inst in instances.values():
            kinds = fixture_types.get(inst.cell.name, [])
            annotation = annotations.get(inst.cell.name)
            declared = explicit.get(ast.unparse(annotation)) if annotation else None
            kind = declared or storage.get(inst.name) or (explicit.get(kinds[0]) if kinds else None)
            if kind is None:
                raise ValueError(f"Declare a storage type for cell {inst.cell.name}")
            inst.type = kind
        return {}

    analyzed = build(config, str(cfgdir), model=model, prepare_types=supply_storage_types)
    if analyzed.problems:
        raise ValueError("; ".join(f"{p['cell']}: {p['what']}" for p in analyzed.problems))
    analysis_s = time.perf_counter() - start
    start = time.perf_counter()
    results = json.loads((inputs(model_name) / "results.json").read_text())
    result = Exporter(analyzed).export(results, translator=NativeExpressions)
    result["shipped_horizons"] = results["proj_len"]
    result["check"] = config["checker"]
    result["inputs"]["dir"] = str(inputs(model_name))
    return result, dict(analysis_s=analysis_s, lowering_s=time.perf_counter() - start)
