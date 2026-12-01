"""Build the compiled dv01_sec model into a directory (wraps dv01_sec.compiled.build)."""
import sys, time
from lifelib.libraries.uslib.products.fixed_deferred_annuity.dv01_sec import compiled
folder = sys.argv[1]
if compiled.is_built(folder):
    print('already built', folder)
else:
    print('built in', compiled.build(folder), 's', flush=True)
