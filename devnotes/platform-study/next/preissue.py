"""After-freeze active-domain challenge, independent of the lag guard."""
from regression import *
import repair,acceptance
with tempfile.TemporaryDirectory(dir=e.HERE/'build') as d:
    root=Path(d)
    _,book,s=e.stage(root,'va','base')
    p=root/'formulas.json'
    obj=e.read(p)
    c=obj['Projection']
    c['expenses']=c['expenses'].rstrip()+' + (late_fee(t) if t >= 2 else 0.0)\n'
    c['late_fee']='def late_fee(t):\n    if not is_active(t):\n        raise ValueError("outside contract")\n    return 0.01 * premiums(t - 2)\n'
    p.write_text(json.dumps(obj))
    m=Model(root,book,False)
    raw=m.project(s,[])[0]
    inactive=[]
    for i in range(23):
        ns=m.policy(i)
        if ns['t_entry']()>2:
            try: ns['late_fee'](2)
            except ValueError: inactive.append(ns['point_id']())
    assert inactive
    print('raw succeeded, deliberately partial before issue for IDs',inactive,flush=True)
    try: repair.prepare(root)
    except ValueError as ex:
        print('safe refusal',str(ex))
    else:
        e.RULES['compiler_flags']='-ffp-contract=off -O1 -fno-lto -DPILOT_CPU_NOFORCEINLINE'
        e.build(root,'va')
        dest=root/'quarantine'
        dest.mkdir()
        r=json.loads(e.run(root,root/'cpp/build/va/f64/bin/pilot','loop-run','shipped','1',dest,PILOT_DATA=str(book),PILOT_REPS='1'))
        print('status',r['ok'],r['errors'])
        if r['errors']['flags']: print('caller withheld output')
        else:
            assert r['ok']
            values=np.fromfile(dest/'va_results.bin','<f8').reshape(raw.shape)
            assert not errors(raw,values).any()
            print('match')
