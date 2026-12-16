"""Experimental, bounded lowering against a trusted pinned graph."""
import ast, hashlib, json, shutil
import numpy as np
from experiment import PILOT, HERE, read, digest, edit as lagged

def edit(case,c):
    if case=='double':
        c['expenses']=lagged(c['expenses'],2).replace('0.01 * premiums','0.02 * premiums')
    if case=='guard':
        c['expenses']=c['expenses'].rstrip()+' + fee_helper(t)\n'
        c['fee_helper']='def fee_helper(t):\n    return partial_fee(t) if t >= 2 else 0.0\n'
        c['partial_fee']='def partial_fee(t):\n    if t < 2:\n        raise ValueError("eager history")\n    return 0.01 * premiums(t - 2)\n'
    if case=='credit':
        c['av_pp']=c['av_pp'].replace('return total','return total + (1.0 if t == 0 and subaccount_count() == 3 else 0.0)')

def fixture(root,book):
    dest=root/'book'
    shutil.copytree(book,dest)
    specs=read(dest/'data.json')
    def data(k):
        spec=specs[k]
        return np.memmap(dest/'data'/(k+'.bin'),dtype=spec['dtype'],mode='r+',shape=tuple(spec['shape']),order='F')
    # Split fund 2 into two positions with identical economics and conserve weights.
    for k in ('fund_sub_count','fund_sub_id_last'): data(k)[1]=3
    data('fund_sub_ids')[1,2]=3
    data('fund_held')[1,3]=1
    data('alloc_array')[1,2:4]=.2
    data('fund_expense_array')[1,3]=data('fund_expense_array')[1,2]
    data('return_array')[:,3,:]=data('return_array')[:,2,:]
    data("return_first_mths")[:,3]=data("return_first_mths")[:,2]
    init=data('sa_pp_init_array')
    init[:,2]/=2
    init[:,3]=init[:,2]
    assert list(init[1,1:4])==[66000.,22000.,22000.]
    return dest

def function(s):
    f,=ast.parse(s).body
    return f

def prepare(root):
    cfg=PILOT/'models/va'
    book=(cfg/read(cfg/'model_config.json')['model_dir']).resolve()
    old=read(book/'formulas.json')['Projection']
    current=read(root/'formulas.json')['Projection']
    path=root/'adjustments.json'
    lock=read(HERE/'bindings.json')
    rules=lock['va']
    if digest(path)!=rules['overlay']: raise ValueError('untrusted overlay')
    overlay=read(path)
    cells=overlay['cells']
    if old.keys()-current.keys(): raise ValueError('missing binding')
    for k,s in current.items():
        if old.get(k)==s: continue
        f=function(s)
        if f.name!=k or f.decorator_list: raise ValueError(k+': invalid definition')
        if k in old and ast.dump(f.args)!=ast.dump(function(old[k]).args):
            raise ValueError(k+': signature')
        if k=='phi_glwb_vix':
            # Derive the whole quarter body. Insert carry on repeated months
            # after the initial-quarter branch and shift the recursive edge.
            original=function(old[k])
            if ast.dump(f.body[1].test)!=ast.dump(original.body[1].test): raise ValueError(k+': domain')
            class Previous(ast.NodeTransformer):
                def visit_Call(self,node):
                    if isinstance(node.func,ast.Name) and node.func.id==k:
                        if ast.unparse(node)!='phi_glwb_vix(k - 1)': raise ValueError(k+': lag')
                        return ast.parse('phi_glwb_vix_at(t - 1)',mode='eval').body
                    return self.generic_visit(node)
            out=function(cells['phi_glwb_vix_at'])
            out.body=out.body[:3]+[f.body[1],out.body[4]]+f.body[2:]
            cells[out.name]=ast.unparse(Previous().visit(out))
        elif k=='is_wd_year':
            # A time-independent predicate applies equally to partial and complete years.
            ret,=f.body
            if not isinstance(ret,ast.Return) or not isinstance(ret.value,ast.Constant) or type(ret.value.value)!=bool:
                raise ValueError(k+': unsupported annual predicate')
            out=function(cells['wd_in_year'])
            out.body=[ret]
            cells[out.name]=ast.unparse(out)
        elif k=='av_pp':
            if ast.dump(ast.Module(body=f.body[:-1],type_ignores=[]))!=ast.dump(ast.Module(body=function(old[k]).body[:-1],type_ignores=[])):
                raise ValueError(k+': unsupported fold')
            out=function(cells[k])
            out.body[-1]=f.body[-1]
            cells[k]=ast.unparse(out)
        elif k!='expenses' and (k in old or k in cells):
            raise ValueError(k+': unsupported graph change')
        if k in rules['sources']:
            rules['sources'][k]=hashlib.sha256(s.encode()).hexdigest()
    from lazy import guarded
    guarded(current,old,cells)
    path.write_text(json.dumps(overlay))
    rules['overlay']=digest(path)
    (root/'bindings.json').write_text(json.dumps(lock))
