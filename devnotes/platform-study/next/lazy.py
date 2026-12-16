"""Recognize one pure guarded call form before planner hoisting."""
import ast
def guarded(sources,original,overlay):
    new=set(sources)-set(original)
    partial={}
    for name in new:
        f=ast.parse(sources[name]).body[0]
        if len(f.body)==2 and isinstance(f.body[0],ast.If) and isinstance(f.body[1],ast.Return):
            guard=f.body[0]
            if len(guard.body)==1 and isinstance(guard.body[0],ast.Raise) and not guard.orelse:
                partial[name]=(guard.test,f.body[1].value)
    class Inline(ast.NodeTransformer):
        def visit_IfExp(self,node):
            call=node.body
            if isinstance(call,ast.Call) and isinstance(call.func,ast.Name) and call.func.id in partial:
                test,value=partial[call.func.id]
                if not (isinstance(test,ast.Compare) and len(test.ops)==1 and isinstance(test.ops[0],ast.Lt)
                    and ast.unparse(call)=='%s(t)'%call.func.id and ast.unparse(test.left)=='t'
                    and ast.unparse(node.test)=='t >= '+ast.unparse(test.comparators[0])):
                    raise ValueError(f'{call.func.id}:{call.lineno} missing dominating guard')
                node.body=value
            return self.generic_visit(node)
    for name in new|{'expenses'}:
        f=ast.parse(sources[name])
        out=Inline().visit(f)
        if any(isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id in partial for n in ast.walk(out)):
            raise ValueError(name+': partial call outside guard')
        if ast.unparse(out)!=ast.unparse(ast.parse(sources[name])):
            overlay[name]=ast.unparse(out)
