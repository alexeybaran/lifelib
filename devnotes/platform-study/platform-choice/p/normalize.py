"""Conservative front end for the existing bounded P4 lowerer."""
import ast


def normalize(sources):
    result = {}
    for name, source in sources.items():
        f, = ast.parse(source).body
        # Flatten a partial function's guarded tail to a lazy conditional.
        # P4 recognizes only a raising guard followed by one return and
        # otherwise can drop the guard's else branch during inlining.
        if (f.body and isinstance(f.body[0], ast.If)
                and len(f.body[0].body) == 1 and isinstance(f.body[0].body[0], ast.Raise)):
            guard = f.body[0]
            tail = guard.orelse + f.body[1:]
            guard.orelse = []
            if not tail or not isinstance(tail[-1], ast.Return):
                raise ValueError(f'{name}: unsupported partial function')
            value = tail[-1].value
            for branch in reversed(tail[:-1]):
                if not (isinstance(branch, ast.If) and not branch.orelse
                        and len(branch.body) == 1 and isinstance(branch.body[0], ast.Return)):
                    raise ValueError(f'{name}: unsupported partial branch')
                value = ast.IfExp(branch.test, branch.body[0].value, value)
            f.body = [guard, ast.Return(value)]
        # A running prefix equals the year predicate only at year close.
        # Keep calls already dominated by an anniversary guard in place.
        anniversary = False
        for stmt in f.body:
            if ast.unparse(stmt).startswith('if not is_anniv(t) or ') and isinstance(stmt.body[0], ast.Return):
                anniversary = True
                continue
            if not anniversary:
                for n in ast.walk(stmt):
                    if isinstance(n, ast.Call) and ast.unparse(n) == 'is_wd_year(t)':
                        n.args = [ast.parse('anniv_mth(t)', mode='eval').body]
        result[name] = ast.unparse(f)
    return result
