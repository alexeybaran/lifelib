"""Generated-C audit: Python C-API calls inside the hot functions of the compiled modules.
usage: audit_c.py BUILD_DIR"""
import re, sys
from pathlib import Path

ext = Path(sys.argv[1]).expanduser()
TARGETS = {
    'assetkern.c': ['__pyx_f_9assetkern_npv_months', '__pyx_f_9assetkern_npv_months_interp',
                    '__pyx_f_9assetkern_npv_dates'],
    'marketlib/context.c': ['__pyx_f_9marketlib_7context_13MarketContext_df',
                            '__pyx_f_9marketlib_7context_13MarketContext_df_month',
                            '__pyx_f_9marketlib_7context_13MarketContext__lnp_plain',
                            '__pyx_f_9marketlib_7context_13MarketContext_df_spread',
                            '__pyx_f_9marketlib_7context_13MarketContext__fill_table',
                            '__pyx_f_9marketlib_7context_locate'],
}
PY = re.compile(r'\b(Py[A-Z]\w*|__Pyx_\w*)\s*\(')
ALLOWED = {'__Pyx_INCREF', '__Pyx_DECREF', '__Pyx_XDECREF', '__Pyx_XINCREF', '__Pyx_RefNannySetupContext',
           '__Pyx_RefNannyFinishContext', '__Pyx_RefNannyDeclarations', '__Pyx_GIVEREF', '__Pyx_GOTREF',
           '__Pyx_XGIVEREF', '__Pyx_TraceCall', '__Pyx_TraceReturn'}
for fname, funcs in TARGETS.items():
    src = (ext / fname).read_text()
    for f in funcs:
        m = re.search(r'^static [^;\n]*\b' + re.escape(f) + r'\([^;]*?\)\s*\{', src, re.M)
        if not m:
            print(f'{f}: definition not found'); continue
        end = src.index('\n}\n', m.end())
        body = src[m.end():end]
        body = re.sub(r'/\*.*?\*/', '', body, flags=re.S)
        calls = sorted({c for c in PY.findall(body) if c not in ALLOWED})
        hot = [c for c in calls if not c.startswith(('__Pyx_AddTraceback', '__Pyx_WriteUnraisable',
                                                      '__Pyx_ErrRestore', '__Pyx_ErrFetch', 'PyErr_Occurred',
                                                      '__Pyx_PyErr', '__Pyx_RaiseUnboundLocal'))]
        print(f'{f}: {len(body.splitlines())} C lines; Python API calls (error paths excluded): {hot or "none"}')
