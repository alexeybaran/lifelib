"""Bounded AST transformations for a staged, immutable VA graph."""
import ast
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'next'))
from regression import e
import acceptance

ROOTS=set('expenses phi_glwb phi_glwb_vix av_pp is_wd_year bonus_pp lapse_wd_factor'.split())
EXTRA=['lapse_wd_factor','bonus_pp']
FLAGS='-ffp-contract=off -O1 -fno-lto -DPILOT_CPU_NOFORCEINLINE'
e.RULES['compiler_flags']=FLAGS

def save(path,obj):
    path.write_text(json.dumps(obj,sort_keys=False))

def patch(path,old,new):
    s=path.read_text()
    if s.count(old)!=1:
        raise ValueError(old)
    path.write_text(s.replace(old,new))

def typed_keys(root):
    # Preserve the fixed-point inference result through the JSON ABI.
    p=root/'looptool/export_schedule.py'
    patch(p,'cast(node("param", I, name=nm), I, pt), pt          # passed as i64 (as emit_cs\'s long)',
          'node("param", pt, name=nm), pt')
    patch(p,'args=[cast(c, t, I) for c, t in args]',
          'args=[cast(c,t,p or I) for (c,t),p in zip(args,callee.param_types)]')
    patch(p,'"params": list(i.cell.params),','"params": list(i.cell.params), "abi":[TY[t or I] for t in i.param_types],')
    patch(root/'cpp/gen.py',"f', i64 p_{p}' for p in f['params'])",
          '''f', {dict(i64="i64", f64="double", bool="bool")[ty]} p_{p}' for p,ty in zip(f['params'],f['abi']))''')

def fn(src):
    f,=ast.parse(src).body
    if ast.get_docstring(f) is not None:
        f.body.pop(0)
    return f

def expr(s):
    return ast.parse(s,mode='eval').body

def render(n):
    return ast.unparse(ast.fix_missing_locations(n))+'\n'

def annual(f):
    """Prefix fusion for a bounded existential scan. Only consumed at year close."""
    f.name='wd_in_year'
    loops=[n for n in f.body if isinstance(n,ast.For)]
    if not loops:
        if len(f.body)!=1 or not isinstance(f.body[0],ast.Return):
            raise ValueError('unsupported non-scan')
        return f
    loop,=loops
    if ast.unparse(loop.iter)!='range(max(t_entry(), first), min(first + 12, proj_len()))':
        raise ValueError(render(loop))
    test,=loop.body
    if (not isinstance(test,ast.If) or ast.unparse(test.body[0])!='return True'
        or test.orelse or loop.orelse or ast.unparse(f.body[-1])!='return False'):
        raise ValueError('expected existential reduction')
    class Index(ast.NodeTransformer):
        def visit_Name(self,n):
            return expr('t') if n.id==loop.target.id else n
    event=ast.unparse(Index().visit(test.test))
    start=ast.unparse(loop.iter.args[0])
    f.body=f.body[:f.body.index(loop)]+ast.parse(
        f'return ({event}) or (t > {start} and {f.name}(t - 1))').body
    return f

class Lower(ast.NodeTransformer):
    def visit_Call(self,n):
        n=self.generic_visit(n)
        name=ast.unparse(n.func)
        if name=='is_wd_year':
            key=ast.unparse(n.args[0])
            if key=='anniv_mth(t)': key=f'min({key}, proj_len() - 1)'
            elif key!='t': raise ValueError(key)
            return expr(f'wd_in_year({key})')
        if name=='phi_glwb_vix':
            key=ast.unparse(n.args[0])
            return expr('phi_glwb_vix_at('+{'k - 1':'t - 1','contract_quarter(t)':'t'}[key]+')')
        if name=='sa_pp' and ast.unparse(n.args[1]).startswith('subaccount_id('):
            return ast.Call(expr('sa_pos'),[n.args[0],n.args[1].args[0]],[])
        return n

    def visit_For(self,n):
        if ast.unparse(n.iter)!='range(subaccount_count())': raise ValueError(render(n))
        body=self.generic_visit(n).body
        n.body=[ast.If(expr(ast.unparse(n.target)+' < subaccount_count()'),body,[])]
        n.iter=expr('range(subaccount_positions)')
        return n

def inline_partial(defs):
    partial={}
    for name,f in defs.items():
        if name in ROOTS or len(f.body)!=2: continue
        guard,ret=f.body
        if isinstance(guard,ast.If) and isinstance(guard.body[0],ast.Raise) and isinstance(ret,ast.Return):
            partial[name]=(ast.unparse(guard.test),ret.value)
    for name,f in defs.items():
        if name in partial: continue
        class Inline(ast.NodeTransformer):
            def visit_IfExp(self,n):
                call=n.body
                if isinstance(call,ast.Call) and ast.unparse(call.func) in partial:
                    bad,value=partial[ast.unparse(call.func)]
                    active=ast.unparse(f.body[0])=='if not is_active(t):\n    return 0.0'
                    if (ast.unparse(n.test)!='t >= 2' or ast.unparse(call.args[0])!='t'
                        or not (bad=='t < 2' or bad=='not is_active(t)' and active)):
                        raise ValueError(f'{name}:{call.lineno} missing dominating guard')
                    n.body=value
                return self.generic_visit(n)
        Inline().visit(f)
        for n in ast.walk(f):
            if isinstance(n,ast.Call) and ast.unparse(n.func) in partial:
                raise ValueError(f'{name}:{n.lineno} unguarded partial call')
    for name in partial: del defs[name]

def prepare(root,cells,override=None):
    p=root/'formulas.json'
    obj=e.read(p)
    raw=obj['Projection']
    if not ROOTS<=cells.keys() or (cells.keys() & raw.keys())-ROOTS:
        raise ValueError('wrong ownership')
    if override:
        refs=e.read(root/'refs.json')
        for name,value in override.items():
            if refs['refs'][name]['kind']!='float' or type(value)!=float: raise TypeError(name)
            refs['refs'][name]['value']=value.hex()
        save(root/'refs.json',refs)
    path=root/'adjustments.json'
    overlay=e.read(path)
    lock=e.read(root/'bindings.json')
    rules=lock['va']
    if e.digest(path)!=rules['overlay']: raise ValueError('overlay')
    defs={k:fn(v) for k,v in cells.items()}
    for k,f in defs.items():
        if f.name!=k or f.decorator_list: raise ValueError(k)
    raw.update(cells)
    save(p,obj)
    inline_partial(defs)
    # Discard the pinned replacements for every target. Keep the surrounding graph locked.
    out=overlay['cells']
    for k in ROOTS|{'wd_in_year','phi_glwb_vix_at'}:
        out.pop(k,None)
        rules['sources'].pop(k,None)
    annual(defs['is_wd_year'])
    q=defs['phi_glwb_vix']
    q.name='phi_glwb_vix_at'
    q.args=fn('def a(t): pass').args
    q.body=ast.parse('''if not is_active(t) or not is_fee_reset_vix():
    return 0.0
k = contract_quarter(t)
if t > t_entry() and contract_quarter(t - 1) == k:
    return phi_glwb_vix_at(t - 1)''').body+q.body
    for f in defs.values():
        out[f.name]=render(Lower().visit(f))
    save(path,overlay)
    rules['overlay']=e.digest(path)
    save(root/'bindings.json',lock)
    results=e.read(root/'results.json')
    for k in EXTRA:
        results['quantities'].append(k)
        results['calls'][k]=[k]
    save(root/'results.json',results)
    typed_keys(root)
    patch(root/"precision.py",'if op == "local": return bp','if op in ("local","param"): return bp')
    acceptance.instrument(root)
