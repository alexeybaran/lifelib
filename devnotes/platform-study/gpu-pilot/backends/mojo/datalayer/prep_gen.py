"""Build-time generator of the native data preparation (task P2's data layer, connected to the back end).

From the model's stored Data module (lifelib/libraries/uslib/products/<product>/<MODEL>/Data/__init__.py) and the
schedule's input fields it writes a Mojo program that reads the product's CSVs and writes every input field the
schedule names (data/NAME.bin, data.json, data.kv), with the same names, types and shapes as the prepared inputs
folders. Simple Data formulas are translated (model-point columns, flags, the point_id index, Data References); the
rest calls hand-written per-model Mojo (hand/<model>/data_hand.mojo). Parsing code from the pilot's
tools/frontend.py and tools/frontend2.py (task P2). No CSV is read and no value is computed here.
"""
import ast
import json
import os
import struct
import sys
from pathlib import Path


def module_parts(path):
    """(cells: name -> (source, FunctionDef), refs: name -> literal value) of a stored modelx module."""
    src = Path(path).read_text()
    tree = ast.parse(src)
    cells, refs = {}, {}
    for node in tree.body:
        if isinstance(node, ast.FunctionDef):
            cells[node.name] = (ast.get_source_segment(src, node), node)
        elif isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            name = node.targets[0].id
            if name.startswith('_'):
                continue
            try:
                refs[name] = ast.literal_eval(node.value)
            except ValueError:
                pass
    return src, tree, cells, refs


def names_in(fn):
    return {n.id for n in ast.walk(fn) if isinstance(n, ast.Name)}


def data_uses(fn):
    """Data members a Cell reads: data.NAME() calls and data.NAME attributes."""
    out = set()
    for n in ast.walk(fn):
        if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id == 'data':
            out.add(n.attr)
    return out



def strip(fn):
    body = [s for s in fn.body if not (isinstance(s, ast.Expr) and isinstance(getattr(s, 'value', None), ast.Constant))]
    # input checks: `if bad: raise ...` and the `bad = ...` lines feeding them are not reproduced
    out = []
    for s in body:
        if isinstance(s, ast.If) and any(isinstance(x, ast.Raise) for x in ast.walk(s)):
            continue
        if isinstance(s, ast.Assign) and isinstance(s.targets[0], ast.Name) and s.targets[0].id in ('bad', 'lines'):
            continue
        out.append(s)
    return out


class Sym:
    """Symbolic values of the simple Data formula shapes."""

    def __init__(self, index_col):
        self.env = {}
        self.index_col = index_col

    def ev(self, e):
        if isinstance(e, ast.Name):
            return self.env.get(e.id)
        if isinstance(e, ast.Call):
            f = e.func
            if isinstance(f, ast.Name) and f.id in ('model_point_table', 'model_point_numbers') and not e.args:
                return ('TABLE',)
            if isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name) and f.value.id == 'pd' and f.attr == 'to_numeric':
                return self.ev(e.args[0])
            if isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name) and f.value.id == 'pd' and f.attr == 'Series':
                return self.ev(e.args[0])
            if isinstance(f, ast.Attribute) and f.attr == 'to_numpy':
                d = None
                for k in e.keywords:
                    if k.arg == 'dtype' and isinstance(k.value, ast.Constant):
                        d = k.value.value
                x = self.ev(f.value)
                return ('NP', x, d) if x else None
            return None
        if isinstance(e, ast.Attribute) and e.attr == 'index' and self.ev(e.value) == ('TABLE',):
            return ('COL', self.index_col)
        if isinstance(e, ast.Subscript) and self.ev(e.value) == ('TABLE',) and isinstance(e.slice, ast.Constant):
            return ('COL', e.slice.value)
        if isinstance(e, ast.Compare) and len(e.ops) == 1 and isinstance(e.ops[0], ast.Eq) \
                and isinstance(e.comparators[0], ast.Constant):
            x = self.ev(e.left)
            if x and x[0] == 'COL':
                return ('FLAG', x[1], e.comparators[0].value)
        return None

    def run(self, stmts):
        for s in stmts:
            if isinstance(s, ast.Assign) and len(s.targets) == 1 and isinstance(s.targets[0], ast.Name):
                self.env[s.targets[0].id] = self.ev(s.value)
            elif isinstance(s, ast.Return):
                return self.ev(s.value)
            else:
                return None
        return None


def translate(fn, index_col):
    r = Sym(index_col).run(strip(fn))
    if not r or r[0] != 'NP' or not r[1]:
        return None
    x, dtype = r[1], r[2]
    if x[0] == 'COL' and dtype in ('int64', 'float64'):
        return ('arr_i(mp.i("%s"))' if dtype == 'int64' else 'arr_f(mp.f("%s"))') % x[1]
    if x[0] == 'FLAG' and dtype == 'int64':
        return 'flag_eq(mp.s("%s"), "%s")' % (x[1], x[2])
    return None



def main():
    """prep_gen.py MODEL_DIR SCHEDULE WORK HAND_DIR: the native preparation program for the schedule's input fields."""
    model_dir, sched, work, hand_dir = sys.argv[1:5]
    work = Path(work)
    os.makedirs(work, exist_ok=True)
    S = json.load(open(sched))
    wanted = {f["name"] for f in S["inputs"]["fields"] if f["role"] in ("scalar", "policy", "table")}
    _, _, dcells, drefs = module_parts(Path(model_dir) / "Data" / "__init__.py")
    index_col = "point_id"
    lines = ["# GENERATED by datalayer/prep_gen.py from %s/Data/__init__.py: the Data References" % Path(model_dir).name]
    for k, v in drefs.items():
        if isinstance(v, str):
            lines.append('comptime %s = "%s"' % (k, v))
        elif isinstance(v, bool):
            lines.append("comptime %s = %s" % (k, "True" if v else "False"))
        elif isinstance(v, int):
            lines.append("comptime %s = %d" % (k, v))
        elif isinstance(v, float):
            lines.append("comptime %s = Float64(%r)" % (k, v))
    open(work / "dataref.mojo", "w").write("\n".join(lines) + "\n")
    hand_src = Path(hand_dir) / "data_hand.mojo"
    hand_names = set()
    if hand_src.exists():
        for line in hand_src.read_text().splitlines():
            if line.startswith("def hand_"):
                hand_names.add(line[len("def hand_"):].split("(")[0])
    plan, body = {}, []
    for name in sorted(wanted):
        if name in hand_names:
            plan[name] = "hand"
            body.append('    w.put("%s", hand_%s(dir, mp))' % (name, name))
        elif name in dcells and translate(dcells[name][1], index_col):
            plan[name] = "translated"
            body.append('    w.put("%s", %s)' % (name, translate(dcells[name][1], index_col)))
        elif name in drefs and isinstance(drefs[name], (int, float)) and not isinstance(drefs[name], bool):
            plan[name] = "reference"
            body.append('    w.put("%s", %s(%s))' % (name, "scalar_i" if isinstance(drefs[name], int) else "scalar_f", name))
        else:
            plan[name] = "MISSING"
    missing = sorted(k for k, v in plan.items() if v == "MISSING")
    if missing:
        sys.exit("no native preparation for: " + ", ".join(missing))
    out = ["# GENERATED by datalayer/prep_gen.py: native data preparation of %s (no Python at prepare time)" % Path(model_dir).name,
           "from std.sys import argv", "from pio import *", "from dl import *", "from dataref import *"]
    if hand_names:
        out.append("from data_hand import *")
    out += ["", "", "def main() raises:", "    var args = argv()",
            "    var dir = String(args[1])      # the folder holding the CSVs (the model folder's parent)",
            "    var work = String(args[2])", '    var mp = Csv(dir + "/" + model_point_file)',
            "    var w = DataWriter(work)"] + body + ["    w.close()"]
    open(work / "prep_main.mojo", "w").write("\n".join(out) + "\n")
    json.dump(plan, open(work / "plan.json", "w"), indent=1)
    n = {k: sum(1 for v in plan.values() if v == k) for k in ("translated", "reference", "hand")}
    print(json.dumps({"fields": len(plan), **n}))


if __name__ == "__main__":
    main()
