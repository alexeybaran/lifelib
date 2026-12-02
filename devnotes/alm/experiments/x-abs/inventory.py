"""What each level leaves cached after Val.flowbook (30 dates x 6 views), live modelx, rep a."""
import json
import sys

import env

env.use_kernel(True)
import absparams as P     # noqa: E402
import absmodel as MD     # noqa: E402
import pool as L          # noqa: E402

n = int(sys.argv[1]) if len(sys.argv) > 1 else 200
m = MD.build_model('a', L.make_pool(n), name='Inv')
m.Val.flowbook(1)


def cells_entries(space):
    return {name: len(c._impl.data) for name, c in space.cells.items() if len(c._impl.data)}


runner = m.Loan._impl.collect_runner
out = {
    'n_loans': n,
    'Loan.collect results cached (path + 180 conditional views)': len(runner.data),
    'Loan ItemSpaces alive (collect items released)': len(m.Loan.itemspaces),
    'WF ItemSpaces (1 path + 180 views)': len(m.WF.itemspaces),
    'WF cached values, all items': sum(sum(cells_entries(w).values()) for w in m.WF.itemspaces.values()),
    'Hist entries': cells_entries(m.Hist),
    'Pool entries': cells_entries(m.Pool),
    'Mkt entries': cells_entries(m.Mkt),
    'Data entries': sum(cells_entries(m.Data).values()),
    'Val entries': cells_entries(m.Val),
}
print(json.dumps(out, indent=1))
(env.HERE / 'results' / 'inventory.json').write_text(json.dumps(out, indent=1) + '\n')
m.close()
