"""Apply the fixture repair only in an isolated copy."""
from checks import probe,ledger,Path,shutil,tempfile,subprocess
import importlib.util
with tempfile.TemporaryDirectory() as tmp:
    path=Path(tmp)/'risk'
    shutil.copytree(probe.HERE,path,ignore=shutil.ignore_patterns('__pycache__'))
    p=path/'probe.py'
    s=p.read_text().replace('    # First annual payment','    if close+13 > leg.end:\n        return 0.0\n    # First annual payment').replace('coupon + (close+13 == leg.end)',"coupon + (leg.kind != 'swap' and close+13 == leg.end)")
    p.write_text(s)
    spec=importlib.util.spec_from_file_location('fixed',p)
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    ledger(module)
    subprocess.run(['python',p],check=True)
