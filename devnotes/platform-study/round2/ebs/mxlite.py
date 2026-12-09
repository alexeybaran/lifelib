"""Plain-Python reader and evaluator of a stored modelx Space source (no modelx).

Used by ebs_reference.py and make_ebs_inputs.py. It reads a Space's ``__init__.py`` as text:
every top-level ``def`` is a Cell (its source kept verbatim), every top-level plain assignment
after the Cells is a Reference. ``("Module", "x")`` References become the module ``x``;
``("Interface", ...)`` References (``data``) are left for the caller to bind. The line
``from modelx.serialize.jsonvalues import *`` is never executed.

``Space(cells, refs)`` makes one memoised item: each Cell is compiled once (per process) and
bound to the item's own namespace with its own cache, as modelx does for an ItemSpace.
"""
import ast
import importlib
import types


def read_space(path):
    """Return (cells, refs, order): {name: source}, {name: value or marker}, Cell names in file order."""
    src = open(path).read()
    tree = ast.parse(src)
    lines = src.splitlines(keepends=True)
    cells, refs, order = {}, {}, []
    for node in tree.body:
        if isinstance(node, ast.FunctionDef):
            start = (node.decorator_list[0].lineno if node.decorator_list else node.lineno) - 1
            cells[node.name] = "".join(lines[start:node.end_lineno])
            order.append(node.name)
        elif isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            name = node.targets[0].id
            if name.startswith("_"):
                continue                     # _formula, _bases, _allow_none, _spaces: Space metadata
            value = ast.literal_eval(node.value)
            if isinstance(value, tuple) and len(value) >= 2 and value[0] == "Module":
                value = importlib.import_module(value[1])
            elif isinstance(value, tuple) and len(value) >= 2 and value[0] == "Interface":
                value = ("Interface",) + tuple(value[1:])
            refs[name] = value
    return cells, refs, order


_CODE = {}


def _code(name, src):
    key = (name, src)
    c = _CODE.get(key)
    if c is None:
        mod = compile(src, f"<cell {name}>", "exec")
        c = next(k for k in mod.co_consts if isinstance(k, types.CodeType) and k.co_name == name)
        _CODE[key] = c
    return c


class Space:
    """One memoised item of a Space: attribute access returns the memoised Cell."""

    def __init__(self, cells, refs, extra=None):
        ns = {"__builtins__": __builtins__}
        ns.update(refs)
        if extra:
            ns.update(extra)
        self._ns = ns
        self._caches = {}
        for name, src in cells.items():
            f = types.FunctionType(_code(name, src), ns, name)
            cache = {}
            self._caches[name] = cache

            def memo(*a, _f=f, _c=cache):
                try:
                    return _c[a]
                except KeyError:
                    v = _f(*a)
                    _c[a] = v
                    return v
            memo.cache = cache
            ns[name] = memo

    def __getattr__(self, name):
        try:
            return self._ns[name]
        except KeyError:
            raise AttributeError(name)

    def set_ref(self, name, value):
        self._ns[name] = value

    def n_values(self):
        return sum(len(c) for c in self._caches.values())
