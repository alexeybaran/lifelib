"""Small strict expression checker for the trusted exported VA dialect."""
import ast
from model import RAW, TYPES, ARGS, REFS, OWNED

# External Projection calls in this slice take integer keys. Their output
# tags originate in the pinned export. point_id has no sampled tag there.
EXTERNAL = {k: (ARGS.get(k, []),
                TYPES[k][0] if TYPES.get(k) else "unknown") for k in RAW}
EXTERNAL["point_id"] = ([], "int")
DOMAIN = {"k":"contract quarter >= initial quarter", "t":"projection month [0, proj_len)",
          "x":"scalar", "j":"position [0, subaccount_count())"}


def bind(cells):
    functions = {}
    signatures = EXTERNAL.copy()
    for name, src in cells.items():
        f, = ast.parse(src, filename=name).body
        if f.name != name or f.decorator_list:
            raise ValueError(f"{name}:1 invalid binding")
        args = f.args.args
        sig = ([ast.unparse(a.annotation) for a in args], ast.unparse(f.returns))
        if (name in OWNED and sig != EXTERNAL[name]) or not set(sig[0]+[sig[1]]) <= {"int","float","bool"}:
            raise ValueError(f"{name}:1 invalid signature")
        signatures[name] = sig
        functions[name] = f

    def check(f):
        params, result = signatures[f.name]
        names = {a.arg:p for a,p in zip(f.args.args,params)}
        info = dict(parameters=dict(names), returns=result, edges=[], guards=[], refs={}, loops=[],
                    domains={n:DOMAIN.get(n,"scalar") for n in names})

        def reject(n, msg):
            raise ValueError(f"{f.name}:{n.lineno}:{n.col_offset+1} {msg}")

        def infer(n):
            if isinstance(n, ast.Name):
                if n.id in names:
                    return names[n.id]
                if n.id in REFS:
                    info["refs"][n.id] = REFS[n.id]["kind"]
                    return info["refs"][n.id]
            if isinstance(n, ast.Constant):
                return type(n.value).__name__
            if isinstance(n, ast.Call):
                k = n.func.id
                inputs = [infer(a) for a in n.args]
                if k in ("min","max"):
                    return "float" if "float" in inputs else "int"
                if k not in signatures or n.keywords:
                    reject(n,"unresolved call "+k)
                expected, output = signatures[k]
                if inputs != expected:
                    reject(n,f"{k} expected {expected}, got {inputs}")
                keys = [ast.unparse(a) for a in n.args]
                bounds = None
                if keys:
                    key = keys[0]
                    if key in ("t","k"):
                        bounds = [0,0]
                    elif key in ("anniv_mth(t)", "u"):
                        bounds = [0,11] if key != "u" else [-11,11]
                    elif key.startswith(("t - ","k - ")) and key[4:].isdigit():
                        lag = int(key[4:])
                        bounds = [-lag,-lag]
                info["edges"].append(dict(symbol=k, arguments=inputs, returns=output, keys=keys,
                                         relative_bounds=bounds, line=n.lineno, column=n.col_offset+1))
                return output
            if isinstance(n, ast.BinOp):
                types = {infer(n.left),infer(n.right)}
                if types <= {"int","float"}:
                    return "float" if "float" in types or isinstance(n.op,ast.Div) else "int"
            if isinstance(n, ast.IfExp):
                guard(n.test)
                a,b = infer(n.body),infer(n.orelse)
                if a == b:
                    return a
            if isinstance(n, ast.Compare):
                infer(n.left)
                for c in n.comparators:
                    infer(c)
                return "bool"
            if isinstance(n, ast.BoolOp) and all(infer(v) == "bool" for v in n.values):
                return "bool"
            if isinstance(n, ast.UnaryOp) and isinstance(n.op,ast.Not) and infer(n.operand)=="bool":
                return "bool"
            reject(n,"unsupported expression " + ast.unparse(n))

        def guard(n):
            if infer(n) != "bool":
                reject(n,"non-Boolean guard")
            info["guards"].append(dict(line=n.lineno, expression=ast.unparse(n)))

        def block(stmts):
            for n in stmts:
                if isinstance(n,ast.If):
                    guard(n.test)
                    block(n.body)
                    block(n.orelse)
                elif isinstance(n, ast.For):
                    if n.iter.func.id != "range" or any(infer(a)!="int" for a in n.iter.args):
                        reject(n,"loop domain")
                    names[n.target.id] = "int"
                    info["loops"].append(dict(index=n.target.id, domain=ast.unparse(n.iter)))
                    block(n.body)
                elif isinstance(n,ast.Assign):
                    target, = n.targets
                    names[target.id] = infer(n.value)
                elif isinstance(n,ast.Return):
                    if infer(n.value) != result:
                        reject(n,"return type")
                elif not isinstance(n,ast.Raise):
                    reject(n,"unsupported statement")
        block(f.body[int(ast.get_docstring(f) is not None):])
        return info
    return {k:check(f) for k,f in functions.items()}
