"""Round 2 copy of review-experiments/sec/py2jl.py, extended (see CHANGES at the end of this docstring).
Original text: translate the formulas of a lifelib *_US_SEC Projection space, mechanically,
into Julia functions memoised in dense typed caches (one function per Cell; order of calculation
by demand, as in modelx). Nothing is rewritten by hand: the Python source of each formula is
parsed and re-emitted statement by statement. Return types and the ranges of non-time arguments
come from a sample run of the live model (dump_va.py), as modelx-cython takes them.

Usage: python py2jl2.py MODEL_DIR DUMP_DIR OUT.jl

CHANGES in round 2 (each was needed by a model other than VA_US_SEC):
  1. expression statements (a call made for its effect: the with-profits warm-up loops);
  2. try/except OverflowError around a float power (Python raises where C returns inf): pypow now
     raises PyOverflow as Python does, and try/except is emitted as try/catch;
  3. `raise float.__pow__(a, b)` and other raises of a non-exception expression;
  4. formulas the sample never evaluated are translated too (the original dropped them): with no
     observed type they get an untyped Dict cache (`U_` prefix in the report), as modelx-cython
     compiles an unsampled cell untyped;
  5. the report lists every formula left out and why;
  6. SIZES=spec: cache sizes for `t` from the environment variable TSIZE instead of the sample.
"""
import os
import ast
import json
import sys

MODEL, DUMP, OUTFILE = sys.argv[1:4]
tree = ast.parse(open(MODEL + "/Projection/__init__.py").read())
fns = {n.name: n for n in tree.body if isinstance(n, ast.FunctionDef)}
T = json.load(open(DUMP + "/types.json")); REF = json.load(open(DUMP + "/ref.json"))
RJ = json.load(open(DUMP + "/refs.json")); refs = RJ["refs"]; DATA = json.load(open(DUMP + "/data.json"))
JT = {"float": "Float64", "int": "Int", "bool": "Bool", "float64": "Float64", "int64": "Int", "bool_": "Bool"}


def jtype(name):
    ts = {JT.get(t) for t in T["types"][name]}
    if None in ts or not ts: return None
    return "Float64" if "Float64" in ts else "Int" if "Int" in ts else "Bool"


cells = {n: jtype(n) for n in fns if jtype(n) and n in REF or (jtype(n) and T["argkinds"].get(n) is not None)}
cells = {n: t for n, t in cells.items() if t}
nonscalar = {n: T["types"][n] for n in fns if T["types"].get(n) and n not in cells}
unexercised = [n for n in fns if not T["types"].get(n)]
for n in unexercised: cells[n] = "Any"
TLO, THI = -2, max(v["hi"][0] for k, v in REF.items() if v["nargs"] >= 1 and fns[k].args.args and fns[k].args.args[0].arg == "t") + 2
BIN = {ast.Add: "+", ast.Sub: "-", ast.Mult: "*", ast.Div: "/"}
CMP = {ast.Eq: "==", ast.NotEq: "!=", ast.Lt: "<", ast.LtE: "<=", ast.Gt: ">", ast.GtE: ">="}
unported = set()


class Tr:
    def __init__(self, f):
        self.f = f
        self.args = [a.arg for a in f.args.args]
        self.locals = {t.id for n in ast.walk(f) for t in ([n.target] if isinstance(n, (ast.For, ast.AugAssign)) else n.targets if isinstance(n, ast.Assign) else [])
                       for t in ast.walk(t) if isinstance(t, ast.Name)} - set(self.args)

    def e(self, n):
        if isinstance(n, ast.Constant):
            v = n.value
            if v is True: return "true"
            if v is False: return "false"
            if isinstance(v, float): return repr(v) if v == v and abs(v) != float("inf") else ("NaN" if v != v else ("Inf" if v > 0 else "-Inf"))
            if isinstance(v, int): return str(v)
            if isinstance(v, str): return json.dumps(v)
            raise NotImplementedError(repr(v))
        if isinstance(n, ast.Name):
            if n.id in self.args or n.id in self.locals: return "v_" + n.id
            if n.id == "idx": return "p.idx"
            if n.id in refs:
                return "R_" + n.id
            raise NotImplementedError("name " + n.id)
        if isinstance(n, ast.BinOp):
            a, b = self.e(n.left), self.e(n.right)
            if type(n.op) in BIN: return f"({a} {BIN[type(n.op)]} {b})"
            if isinstance(n.op, ast.FloorDiv): return f"pyfloordiv({a}, {b})"
            if isinstance(n.op, ast.Mod): return f"mod({a}, {b})"
            if isinstance(n.op, ast.Pow): return f"pypow({a}, {b})"
            raise NotImplementedError(ast.dump(n.op))
        if isinstance(n, ast.UnaryOp):
            if isinstance(n.op, ast.Not): return f"!tb({self.e(n.operand)})"
            if isinstance(n.op, ast.USub): return f"(-{self.e(n.operand)})"
            raise NotImplementedError(ast.dump(n.op))
        if isinstance(n, ast.BoolOp):
            return "(" + (" && " if isinstance(n.op, ast.And) else " || ").join(f"tb({self.e(v)})" for v in n.values) + ")"
        if isinstance(n, ast.Compare) and len(n.ops) == 1 and isinstance(n.ops[0], (ast.In, ast.NotIn)):
            c = n.comparators[0]
            if not isinstance(c, (ast.Tuple, ast.List, ast.Set)): raise NotImplementedError("in <non-literal>")
            test = "(" + self.e(n.left) + " in (" + "".join(self.e(x) + ", " for x in c.elts) + "))"
            return test if isinstance(n.ops[0], ast.In) else "!" + test
        if isinstance(n, ast.Compare):
            parts = [self.e(n.left)]
            for op, c in zip(n.ops, n.comparators):
                parts += [CMP[type(op)], self.e(c)]
            return "(" + " ".join(parts) + ")"
        if isinstance(n, ast.IfExp):
            return f"(tb({self.e(n.test)}) ? {self.e(n.body)} : {self.e(n.orelse)})"
        if isinstance(n, ast.Subscript):
            idx = n.slice.elts if isinstance(n.slice, ast.Tuple) else [n.slice]
            return f"z({self.e(n.value)}, {', '.join(self.e(i) for i in idx)})"
        if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id == "data":
            return "D_" + n.attr
        if isinstance(n, ast.Call):
            f = n.func
            if isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name) and f.value.id == "data":
                if DATA[f.attr]["kind"] == "skipped": raise NotImplementedError("data." + f.attr)
                return "D_" + f.attr
            if isinstance(f, ast.Attribute) and ast.unparse(f) in ("math.floor", "math.ceil"):
                return f"py{f.attr}({self.e(n.args[0])})"
            if isinstance(f, ast.Attribute) and ast.unparse(f) == "float.__pow__":
                return f"pypow({self.e(n.args[0])}, {self.e(n.args[1])})"
            if isinstance(f, ast.Name):
                a = [self.e(x) for x in n.args]
                if f.id in fns and f.id not in self.locals:
                    if f.id not in cells:
                        unported.add(f.id)
                        return f'error("cell {f.id} was not exercised by the sample and is not ported")'
                    return f"C_{f.id}(" + ", ".join(["p"] + a) + ")"
                if f.id in ("max", "min"):
                    out = a[0]
                    for x in a[1:]: out = f"py{f.id}({out}, {x})"
                    return out
                if f.id == "float": return f"Float64({a[0]})"
                if f.id == "int": return f"pyint({a[0]})"
                if f.id == "bool": return f"tb({a[0]})"
                if f.id == "abs": return f"abs({a[0]})"
                if f.id == "range": return f"(0:({a[0]} - 1))" if len(a) == 1 else f"({a[0]}:({a[1]} - 1))"
                if f.id in ("ValueError", "ZeroDivisionError", "OverflowError"): return json.dumps(f.id)
            raise NotImplementedError("call " + ast.unparse(f))
        raise NotImplementedError(type(n).__name__)

    def s(self, stmts, ind):
        out = []
        pad = "    " * ind
        for n in stmts:
            if isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant): continue
            if isinstance(n, ast.Return): out.append(f"{pad}return {self.e(n.value)}")
            elif isinstance(n, ast.Assign):
                tgt = n.targets[0]
                lhs = "v_" + tgt.id if isinstance(tgt, ast.Name) else "(" + ", ".join("v_" + x.id for x in tgt.elts) + ")"
                out.append(f"{pad}{lhs} = {self.e(n.value)}")
            elif isinstance(n, ast.AugAssign): out.append(f"{pad}v_{n.target.id} = v_{n.target.id} {BIN[type(n.op)]} {self.e(n.value)}")
            elif isinstance(n, ast.If):
                out.append(f"{pad}if tb({self.e(n.test)})"); out += self.s(n.body, ind + 1)
                rest = n.orelse
                while len(rest) == 1 and isinstance(rest[0], ast.If):
                    out.append(f"{pad}elseif tb({self.e(rest[0].test)})"); out += self.s(rest[0].body, ind + 1); rest = rest[0].orelse
                if rest: out.append(f"{pad}else"); out += self.s(rest, ind + 1)
                out.append(f"{pad}end")
            elif isinstance(n, ast.For):
                out.append(f"{pad}for v_{n.target.id} in {self.e(n.iter)}"); out += self.s(n.body, ind + 1); out.append(f"{pad}end")
            elif isinstance(n, ast.Raise):
                if isinstance(n.exc, ast.Call) and isinstance(n.exc.func, ast.Name):
                    out.append(f'{pad}throw(PyRaised("{n.exc.func.id}", "{self.f.name}"))')
                else:                      # e.g. `raise float.__pow__(a, b)`: evaluate (it raises), then raise
                    out.append(f'{pad}{self.e(n.exc)}; throw(PyRaised("raise", "{self.f.name}"))')
            elif isinstance(n, ast.Expr):
                out.append(f"{pad}{self.e(n.value)}")
            elif isinstance(n, ast.Try):
                if n.orelse or n.finalbody: raise NotImplementedError("try with else/finally")
                out.append(f"{pad}try"); out += self.s(n.body, ind + 1); out.append(f"{pad}catch v_exc")
                first = True
                for h in n.handlers:
                    names = [h.type.id] if isinstance(h.type, ast.Name) else [x.id for x in h.type.elts]
                    cond = " || ".join(f'pyisa(v_exc, "{x}")' for x in names)
                    out.append(f"{pad}    {'if' if first else 'elseif'} {cond}"); out += self.s(h.body, ind + 2); first = False
                out.append(f"{pad}    else"); out.append(f"{pad}        rethrow()"); out.append(f"{pad}    end"); out.append(f"{pad}end")
            elif isinstance(n, ast.Pass): pass
            elif isinstance(n, ast.Continue): out.append(pad + 'continue')
            elif isinstance(n, ast.Break): out.append(pad + 'break')
            else: raise NotImplementedError(type(n).__name__)
        return out


def memo_range(name):
    """Ranges of the non-time arguments, from the sample (as the compiled incumbent sizes its caches)."""
    r = REF.get(name)
    return list(zip(r["lo"], r["hi"])) if r else []


out, fields, ctor, reset, failed = [], [], [], [], {}
for name, ty in cells.items():
    f = fns[name]; tr = Tr(f)
    try:
        body = tr.s(f.body, 1)
    except NotImplementedError as ex:
        failed[name] = str(ex); continue
    args = tr.args
    if ty == "Any":
        sig = ", ".join(["p::Proj"] + [f"v_{a}" for a in args]); call = ", ".join(["p"] + ["v_" + a for a in args])
        loc = f"    local {', '.join('v_' + x for x in sorted(tr.locals))}\n" if tr.locals else ""
        out.append(f"function B_{name}({sig})\n{loc}" + "\n".join(body) + "\nend")
        key = "(" + "".join(f"v_{a}, " for a in args) + ")"
        fields.append(f"    u_{name}::Dict{{Any,Any}}"); ctor.append("Dict{Any,Any}()"); reset.append(f"empty!(p.u_{name})")
        out.append(f"function C_{name}({sig})\n    k = {key}\n    haskey(p.u_{name}, k) && return p.u_{name}[k]\n    v = B_{name}({call})\n    p.u_{name}[k] = v\n    return v\nend")
        continue
    kinds = T["argkinds"].get(name) or []
    sig = ", ".join(["p::Proj"] + [f"v_{a}::Int" for a in args]) if "float" not in kinds else ", ".join(["p::Proj"] + [f"v_{a}" for a in args])
    loc = f"    local {', '.join('v_' + x for x in sorted(tr.locals))}\n" if tr.locals else ""
    out.append(f"function B_{name}({sig})\n{loc}" + "\n".join(body) + "\nend")
    call = ", ".join(["p"] + ["v_" + a for a in args])
    if "float" in kinds:                       # a pure helper with real arguments: not memoised
        out.append(f"@inline C_{name}({sig})::{ty} = B_{name}({call})")
        continue
    if not args:
        fields += [f"    c_{name}::{ty}", f"    h_{name}::Bool"]; ctor += [f"zero({ty})", "false"]; reset.append(f"p.h_{name} = false")
        out.append(f"function C_{name}(p::Proj)::{ty}\n    p.h_{name} && return p.c_{name}\n    v::{ty} = B_{name}(p)\n    p.c_{name} = v; p.h_{name} = true\n    return v\nend")
        continue
    rng = memo_range(name)
    dims, offs = [], []
    for a, (lo, hi) in zip(args, rng):
        lo, hi = (TLO, THI) if a == "t" else (min(lo, 0) - 1, hi + 2)
        if os.environ.get("SIZES") == "spec": lo, hi = (TLO, int(os.environ["TSIZE"])) if a == "t" else (-1, max(hi + 2, 10))
        dims.append(hi - lo + 1); offs.append(1 - lo)
    nd = len(dims)
    fields += [f"    c_{name}::Array{{{ty},{nd}}}", f"    h_{name}::Array{{Bool,{nd}}}"]
    ctor += [f"zeros({ty}, {', '.join(map(str, dims))})", f"fill(false, {', '.join(map(str, dims))})"]
    reset.append(f"fill!(p.h_{name}, false)")
    ix = ", ".join(f"v_{a} + {o}" for a, o in zip(args, offs))
    out.append(f"function C_{name}({sig})::{ty}\n    p.h_{name}[{ix}] && return @inbounds p.c_{name}[{ix}]\n    v::{ty} = B_{name}({call})\n"
               f"    @inbounds p.c_{name}[{ix}] = v; @inbounds p.h_{name}[{ix}] = true\n    return v\nend")

hdr = ['# Generated by py2jl.py from ' + MODEL.split("/libraries/")[-1] + '. Do not edit.',
       'const DUMP = ' + json.dumps(DUMP),
       'struct Z{T,N}; a::Array{T,N}; end                      # the model\'s arrays are indexed from 0',
       '@inline z(x::Z, i::Vararg{Integer}) = x.a[(i .+ 1)...]',
       'load(name, ::Type{T}, dims...) where {T} = Z(collect(reshape(reinterpret(T, read(joinpath(DUMP, "data", name * ".bin"))), dims...)))',
       '@inline tb(x::Bool) = x', '@inline tb(x::Number) = x != 0',
       '@inline pymax(a, b) = ((x, y) = promote(a, b); ifelse(y > x, y, x))      # Python: the first argument unless the second is greater',
       '@inline pymin(a, b) = ((x, y) = promote(a, b); ifelse(y < x, y, x))',
       '@inline pyfloor(x) = floor(Int, x)', '@inline pyceil(x) = ceil(Int, x)',
       '@inline pyint(x::Integer) = Int(x)', '@inline pyint(x::AbstractFloat) = trunc(Int, x)',
       '@inline pyfloordiv(a::Integer, b::Integer) = fld(a, b)', '@inline pyfloordiv(a, b) = floor(a / b)',
       '@inline pypow(a::Integer, b::Integer) = b >= 0 ? a^b : Float64(a)^b',
       'struct PyRaised <: Exception; kind::String; cell::String; end',
       '@noinline pyoverflow() = throw(PyRaised("OverflowError", "pow"))',
       'pyisa(e, name) = e isa PyRaised && e.kind == name',
       '@inline function pypow(a, b)     # the C library, as Python uses; Python raises OverflowError where C returns inf from finite arguments',
       '    r = ccall((:pow, "libm.so.6"), Float64, (Float64, Float64), a, b)',
       '    (isinf(r) && isfinite(a) && isfinite(b) && a != 0) && pyoverflow()',
       '    return r',
       'end']
for k, v in refs.items():
    val = {"str": lambda: str(v["value"]), "bool": lambda: "true" if v["value"] else "false", "int": lambda: str(v["value"]),
           "float": lambda: repr(float.fromhex(v["value"]))}[v["kind"]]()
    hdr.append(f"const R_{k} = {val}")
for k, v in DATA.items():
    if v["kind"] == "scalar": hdr.append(f"const D_{k} = {v['value']}")
    elif v["kind"] == "array":
        jt = {"float64": "Float64", "int64": "Int64", "uint8": "Bool"}[v["dtype"]]
        hdr.append(f'const D_{k} = load("{k}", {jt}, {", ".join(map(str, v["shape"]))})')
hdr.append("mutable struct Proj\n    idx::Int\n" + "\n".join(fields) + "\nend")
hdr.append("Proj() = Proj(0, " + ", ".join(ctor) + ")")
hdr.append("function reset!(p::Proj, idx)\n    p.idx = idx\n    " + "\n    ".join(reset) + "\n    return p\nend")
names = [n for n in cells if n not in failed]
hdr.append("const CELLS = Dict{String,Function}(" + ", ".join(f'"{n}" => C_{n}' for n in names if n in REF) + ")")
open(OUTFILE, "w").write("\n".join(hdr[:-1]) + "\n\n" + "\n\n".join(out) + "\n\n" + hdr[-1] + "\n")
src_lines = sum(len(ast.unparse(b).splitlines()) for n in names for b in fns[n].body if not (isinstance(b, ast.Expr) and isinstance(b.value, ast.Constant)))
nun = [n for n in unexercised if n not in failed]
print(f"{len(fns)} formulas in the space; {len(cells) - len(unexercised)} exercised by the sample with a scalar type, {len([n for n in names if n not in unexercised])} of them translated")
print(f"  never evaluated by the sample: {len(unexercised)}; translated untyped: {len(nun)}: {sorted(nun)}")
print(f"  not translated, non-scalar result ({len(nonscalar)}): " + ", ".join(f"{k} [{'/'.join(v)}]" for k, v in sorted(nonscalar.items())))
print(f"  failed ({len(failed)}): {failed}")
print(f"called but not ported (never evaluated in the sample): {sorted(unported)}")
print(f"{src_lines} Python formula lines -> {sum(len(o.splitlines()) for o in out)} Julia lines; t cache range {TLO}..{THI}")
