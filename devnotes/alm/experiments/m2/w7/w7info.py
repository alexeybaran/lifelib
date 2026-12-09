"""W7: where each package was loaded from, compilers on PATH, and a compiled model's kernel ABI
against the installed kernels.  No sys.path changes (usable from any environment)."""
import sys
from pathlib import Path


def where():
    import importlib
    out = {}
    for name in ('almcore', 'almcore.marketlib.context', 'nkern', 'nkern.kbook', 'nkern.kbookb', 'k17.vkern',
                 'modelx', 'numpy'):
        try:
            out[name] = getattr(importlib.import_module(name), '__file__', None)
        except ImportError as e:
            out[name] = 'ImportError: %s' % e
    import shutil
    out['compilers_on_PATH'] = {c: shutil.which(c) for c in ('cc', 'gcc', 'clang', 'c++')}
    out['python'] = sys.version
    out['model_kernels'] = model_kernels()
    return out


def model_kernels(pkg='W6K_nomx_cy'):
    """The kernel ABI a compiled model was built against (its ``_w7_kernels.json``) against
    the installed ``nkern._abi``: equal, different, or not recorded."""
    import importlib.util
    import json
    spec = importlib.util.find_spec(pkg)
    if spec is None or spec.origin is None:
        return None
    f = Path(spec.origin).parent / '_w7_kernels.json'
    try:
        import nkern._abi as abi
        inst = dict(nkern=abi.VERSION, abi=abi.ABI, variant=abi.VARIANT)
    except ImportError:
        inst = None
    rec = json.loads(f.read_text()) if f.exists() else None
    return dict(model=str(Path(spec.origin).parent), built_against=rec, installed=inst,
                same_abi=None if rec is None or inst is None else rec['abi'] == inst['abi'])
