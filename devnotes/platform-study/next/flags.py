from regression import *
import subprocess,os
root=Path(tempfile.mkdtemp(dir=e.HERE/'build'))
cfg,b,s=e.stage(root,'myga','base')
p=root/'formulas.json'
obj=e.read(p)
c=obj['Projection']
c['expenses']=c['expenses'].replace('maintenance * pols_if(t)','(maintenance + expense_year_load(t)) * pols_if(t)')
c['expense_year_load']='''def expense_year_load(t):
    if not is_active(t):
        return 0.0
    return 0.25 * min(policy_year(t), 10) * 30.0 / (duration_mth_init() - 30)
'''
p.write_text(json.dumps(obj))
e.RULES['compiler_flags']='-ffp-contract=off -O1 -fno-lto -DPILOT_CPU_NOFORCEINLINE'
e.build(root,'myga')
dest=root/'quarantine'
dest.mkdir()
proc=subprocess.run([root/'cpp/build/myga/f64/bin/pilot','loop-run','shipped','1',dest],env=dict(os.environ,PILOT_DATA=str(b),PILOT_REPS='1'),capture_output=True,text=True)
r=json.loads(proc.stdout)
print(proc.returncode,r)
if proc.returncode==0 and r['ok'] and r['errors']['flags']==0: raise AssertionError('would publish')
bad=[]
m=Model(root,b,False)
for i in range(s['points']):
    ns=m.policy(i)
    for t in range(ns['proj_len']()):
        try: ns['expense_year_load'](t)
        except ZeroDivisionError as ex:
            bad.append(i)
            print('quarantined',i,ns['point_id'](),t,ex.__traceback__.tb_next.tb_frame.f_code.co_filename,ex.__traceback__.tb_next.tb_lineno,c['expense_year_load'].splitlines()[3])
            break
assert bad==[8,9] and r['errors']['policies']==2 and r['errors']['flags']
