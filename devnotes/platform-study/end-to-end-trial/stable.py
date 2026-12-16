"""One-factor follow-up. Turn on the existing stable-forms pass in a new ULSG stage."""
from pathlib import Path
import tempfile,sys,json,subprocess,os
import precision_run as checks
sys.path.insert(0,'py')
from compiler import stage,patch,e
with tempfile.TemporaryDirectory() as tmp:
    checks.home=Path(tmp)
    root=checks.home/'src'
    root.mkdir()
    model,_,_,_,_=stage(root,'ulsg-base')
    patch(root/'derive.py','plan = export("model_config.json", "runtime", False)','plan = export("model_config.json", "runtime", True)')
    e.RULES['compiler_flags']=''
    build=e.build(root,model)
    print(json.dumps(dict(build=build,derive=e.digest(root/'derive.py'),source=e.digest(root/'formulas.json'),plan=e.digest(root/'schedule/ulsg.json'))),flush=True)
    (checks.home/'release').mkdir()
    (checks.home/'release/ulsg').symlink_to(root/'cpp/build/ulsg')
    checks.job('ulsg-base','py',False,checks.home)
