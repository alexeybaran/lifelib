"""Conservative front end for the existing bounded P4 lowerer."""
import ast


def normalize(sources):
    predicate = ast.parse(sources['is_wd_year']).body[0]
    # annual_split validates the bounded scan before lowering to a prefix.
    scan = any(isinstance(stmt, ast.For) for stmt in predicate.body)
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
        # Only the continuation after a terminating guard is dominated
        # by its false edge. The test and both arms still need traversal.
        if scan:
            for stmt in f.body:
                for node in ast.walk(stmt):
                    match node:
                        case ast.Call(ast.Name('is_wd_year'), [ast.Name('t')], []):
                            node.args = [ast.Call(ast.Name('anniv_mth', ast.Load()), node.args, [])]
                match stmt:
                    case ast.If(ast.BoolOp(ast.Or(), terms), [ast.Return()], _):
                        if any(is_non_anniversary(term) for term in terms):
                            break
        result[name] = ast.unparse(f)
    return result


def is_non_anniversary(term):
    match term:
        case ast.UnaryOp(ast.Not(), ast.Call(ast.Name('is_anniv'), [ast.Name('t')], [])):
            return True
    return False
