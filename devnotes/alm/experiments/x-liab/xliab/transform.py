"""Turn the per-shock Valuation Space into ValuationK, with the shock as a Cell argument.

Every Cell whose value can depend on the market (it reaches ``market()`` through calls) gets a
trailing parameter ``j`` (the position of the shock in the item's group, -1 for the base
curve), and every call to such a Cell passes ``j`` on.  The arithmetic of each formula is
unchanged.  Cells that cannot reach the market keep their signature and are computed once per
item, shared by all shocks.  Optionally (Reference ``restart``) a market Cell of month ``t``
returns the base curve's value for ``t < react_month(j)``, the first month in which any quote
the projection can read differs between curve j and the base curve: the projection of curve j
restarts from the base state there.  The restart is exact by construction; the experiment
checks it bit for bit against the per-shock Valuation items.
"""
import ast

SKIP_PREFIXES = ('result_', 'check_', 'collect_outputs')


def _called_names(tree):
    return {n.func.id for n in ast.walk(tree)
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)}


def market_cells(sources, leaf='market'):
    """The Cells that reach ``leaf`` through calls (the leaf included)."""
    calls = {name: _called_names(ast.parse(src)) & set(sources) for name, src in sources.items()}
    found = {leaf}
    changed = True
    while changed:
        changed = False
        for name, callees in calls.items():
            if name not in found and callees & found:
                found.add(name)
                changed = True
    return found


class _AddJ(ast.NodeTransformer):
    def __init__(self, targets, first=False):
        self.targets = targets
        self.first = first

    def visit_Call(self, node):
        self.generic_visit(node)
        if isinstance(node.func, ast.Name) and node.func.id in self.targets:
            arg = ast.Name(id='j', ctx=ast.Load())
            if self.first:
                node.args.insert(0, arg)
            else:
                node.args.append(arg)
        return node


class _PinMarket(ast.NodeTransformer):
    """``market(j)`` -> ``market_<p>()`` (one zero-argument Cell per shock position)."""
    def __init__(self, name):
        self.name = name

    def visit_Call(self, node):
        self.generic_visit(node)
        if (isinstance(node.func, ast.Name) and node.func.id == 'market'):
            return ast.Call(func=ast.Name(id=self.name, ctx=ast.Load()), args=[], keywords=[])
        return node


def _dispatch(func, positions):
    """Rewrite a Cell that reads ``market(j)`` as one branch per shock position, each reading a
    zero-argument market Cell (``market_b``, ``market_0``, ...), so the compiled code holds the
    Market item natively instead of looking it up by ``j`` in a dict on every quote."""
    import copy
    pro = [st for st in func.body if isinstance(st, ast.If) and 'react_month' in ast.unparse(st.test)]
    rest = [st for st in func.body if st not in pro and not (
        isinstance(st, ast.Expr) and isinstance(getattr(st, 'value', None), ast.Constant))]
    doc = [st for st in func.body if isinstance(st, ast.Expr)
           and isinstance(getattr(st, 'value', None), ast.Constant)]
    chain = None
    for p in reversed([-1] + list(range(positions))):
        name = 'market_b' if p == -1 else f'market_{p}'
        body = [_PinMarket(name).visit(copy.deepcopy(st)) for st in rest]
        if chain is None:
            chain = body
        else:
            chain = [ast.If(test=ast.parse(f'j == {p}', mode='eval').body, body=body, orelse=chain)]
    func.body = doc + pro + chain


def transform(sources, leaf='market', guard=True, j_first=False, pin_positions=0):
    """New sources: {name: source}; market Cells take ``j`` last (``j_first``: first)."""
    sources = {k: v for k, v in sources.items() if not k.startswith(SKIP_PREFIXES)}
    dep = market_cells(sources, leaf)
    out = {}
    for name, src in sources.items():
        tree = ast.parse(src)
        func = tree.body[0]
        if isinstance(func, ast.Expr):       # a lambda formula
            raise ValueError(f'lambda formula not supported: {name}')
        _AddJ(dep, j_first).visit(func)
        if name in dep and name != leaf:
            params = [a.arg for a in func.args.args]
            if j_first:
                func.args.args.insert(0, ast.arg(arg='j'))
            else:
                func.args.args.append(ast.arg(arg='j'))
            if guard and params and params[0] == 't':
                call = (f"{name}({', '.join(['-1'] + params)})" if j_first
                        else f"{name}({', '.join(params + ['-1'])})")
                pro = ast.parse(f"if restart and j >= 0 and t < react_month(j):\n"
                                f"    return {call}\n").body[0]
                body = func.body
                start = 1 if (body and isinstance(body[0], ast.Expr)
                              and isinstance(getattr(body[0], 'value', None), ast.Constant)
                              and isinstance(body[0].value.value, str)) else 0
                body.insert(start, pro)
            if pin_positions and any(isinstance(n, ast.Call) and isinstance(n.func, ast.Name)
                                     and n.func.id == 'market' for n in ast.walk(func)):
                _dispatch(func, pin_positions)
        ast.fix_missing_locations(tree)
        out[name] = ast.unparse(tree)
    return out, dep
