"""Boundary tests beyond the freeze. No lowerer patches."""
from regression import *
import repair,acceptance
with tempfile.TemporaryDirectory(dir=e.HERE/'build') as d:
    root=Path(d)
    _,book,s=e.stage(root,'va','base')
    obj=e.read(root/'formulas.json')
    src=obj['Projection']
    src['is_wd_year']='def is_wd_year(t): return is_active(t) and is_wd_taken(t)\n'
    (root/'formulas.json').write_text(json.dumps(obj))
    m=Model(root,book,False)
    raw=m.project(s,[])[0]
    print('valid raw change',int(errors(np.fromfile(book/'results_shipped.bin','<f8').reshape(raw.shape),raw).sum()))
    try: repair.prepare(root)
    except ValueError as ex:
        assert 'unsupported annual predicate' in str(ex)
        print('safe refusal',str(ex))
    else: raise AssertionError('unexpected acceptance')
with tempfile.TemporaryDirectory(dir=e.HERE/'build') as d:
    root=Path(d)
    _,book,s=e.stage(root,'va','base')
    other=repair.fixture(root,book)
    model=Model(root,other,False)
    ns=model.policy(1)
    balances=[ns['sa_pp'](0,i) for i in [1,2,3]]
    assert min(balances)>0
    before=ns['av_pp'](0)
    p=root/'formulas.json'
    obj=e.read(p)
    repair.edit('credit',obj['Projection'])
    p.write_text(json.dumps(obj))
    after=Model(root,other,False).policy(1)['av_pp'](0)
    assert after-before==1 and before==sum(balances)
    print('ID',ns['point_id'](),'EOM',balances,'before',before,'after',after)
    print('two positions',Model(root,book,False).policy(1)['av_pp'](0))
