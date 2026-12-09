"""N3: the liability results the link reads, from the compiled liability model, saved as hex.

usage: python liab_vectors.py [BUILD]   -> results/sec_liab_<P>_<build>.json for P = 7, 14
In a fresh process per book: load the compiled ``dv01_sec_lite`` (cf_horizon 600), collect
``Valuation.collect(-1, 1, -1)`` and record ``sum.pv`` and ``sum.cf[k]`` for k = 0 .. 599.
"""
import json
import subprocess
import sys
import threading
from pathlib import Path

import nenv  # noqa: F401

HERE = Path(__file__).resolve().parent


def one(build, pol, out):
    import nlink
    m = nlink.load_sec(build, nenv.BOOKS[pol])
    s = m.Valuation.collect(-1, 1, -1).sum
    cf = [s.cf[k] for k in range(600)]
    out.update(policies=pol, build=str(build), pv=s.pv.hex(), cf=[x.hex() for x in cf],
               n_points=len(m.Valuation.point_indices()),
               book_projection_end=int(m.Data.book_projection_end()),
               cf_keys=len(s.cf))


if __name__ == '__main__':
    build = Path(sys.argv[1] if len(sys.argv) > 1 and not sys.argv[1].isdigit() else nenv.LIAB_BUILD)
    if len(sys.argv) > 2:                # child: one book
        sys.setrecursionlimit(20_000)
        threading.stack_size(268_435_455)
        out = {}
        th = threading.Thread(target=one, args=(build, int(sys.argv[2]), out))
        th.start()
        th.join()
        p = HERE / 'results' / f'sec_liab_{sys.argv[2]}_{build.name}.json'
        p.write_text(json.dumps(out))
        print(p, out['pv'], out['n_points'], out['book_projection_end'], out['cf_keys'])
    else:
        for pol in (7, 14):
            subprocess.run([sys.executable, __file__, str(build), str(pol)], check=True)
