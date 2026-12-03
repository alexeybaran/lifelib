"""Tests that can fail: apply one mutation at a time to the code, run the test meant to catch
it, record whether it failed, restore the file.  usage: python bench/mutations.py [OUT.jsonl]

Each mutation is (name, file, old, new, tests): ``old`` must occur exactly once."""
import json
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
CORE = ROOT.parent / 'core'

M = [
    ('view reads the realised rows ahead (no forward view)', ROOT / 'abslib/market.py',
     '    if a < nw:\n', '    if False:\n',
     'tests/test_lookahead.py::test_supplied_rows_as_of_each_node'),
    ('node state read one month ahead on the path', ROOT / 'absmodel/cells_deal.py',
     "    _, est, bst = run()\n    return (np.ascontiguousarray(est[:, a, 0]), np.ascontiguousarray(est[:, a, 1]),\n            np.ascontiguousarray(bst[:, a]), np.ascontiguousarray(est[:, a, 2:]))",
     "    _, est, bst = run()\n    a = min(a + 1, est.shape[1] - 1)\n    return (np.ascontiguousarray(est[:, a, 0]), np.ascontiguousarray(est[:, a, 1]),\n            np.ascontiguousarray(bst[:, a]), np.ascontiguousarray(est[:, a, 2:]))",
     # (the path pair cannot see one month: month m's flows are fixed by the rates observed
     # at node m - 1, so the state after month 30 is the same on both paths)
     'tests/test_lookahead.py::test_expectation_is_realised_on_the_forward_path'),
    ('z-spread dropped from the tranche legs', ROOT / 'abslib/tranches.py',
     'lzs.append(float(zs[j]))', 'lzs.append(0.0)',
     'tests/test_known_answer.py::test_level_pool_value_is_the_quantlib_npv'),
    ('flows paid one month late', ROOT / 'abslib/tranches.py',
     'info.node_date(N0 + int(x))', 'info.node_date(N0 + int(x) + 1)',
     'tests/test_known_answer.py::test_level_pool_value_is_the_quantlib_npv'),
    ('waterfall: no pro-rata branch', ROOT / 'absmodel/cells_waterfall.py',
     '    return stepped(w) and not call(w) and notes(w - 1) > 0.0',
     '    return False',
     'tests/test_known_answer.py::test_waterfall_on_the_path_reproduces_abs2_oracle'),
    ('rate risk zeroed', ROOT / 'absmodel/cells_node.py',
     '    cols = [value(x) - V0 for x in range(1, len(shocks()))]',
     '    cols = [0.0 * V0 for x in range(1, len(shocks()))]',
     'tests/test_known_answer.py::test_risk_is_the_oracle_revaluation'),
    ('rate risk on the flows held (no re-projection)', ROOT / 'absmodel/cells_node.py',
     '    cols = [value(x) - V0 for x in range(1, len(shocks()))]',
     '    cols = [atr.value(book(0), S.info(), ctx(x)) - V0 for x in range(1, len(shocks()))]',
     'tests/test_known_answer.py::test_risk_is_the_oracle_revaluation tests/test_hedge.py'),
    ('expected receipts one month late', ROOT / 'absmodel/cells_node.py',
     '    for w in range(a + 1, nw):\n        m = D.N0() + w - 1',
     '    for w in range(a + 1, nw):\n        m = D.N0() + w',
     'tests/test_lookahead.py::test_expectation_is_realised_on_the_forward_path'),
    ('bid-offer by rating dropped', ROOT / 'abslib/tranches.py',
     " half_spread=tp['half_spread'][r],", '',
     'tests/test_portfolio.py::test_what_a_decision_sees_of_a_tranche'),
    ('CORE: stated maturity ignored (realised end)', CORE / 'almcore/assetlib/flowbook.py',
     '            if stated is not None:\n', '            if False:\n',
     # (since change 3 a decision's tenor comes from E; the stated maturity is the row's life)
     'core:tests/test_supplier_contract.py::test_flowbook_maturity_is_not_read_from_the_realised_path'),
    ('CORE: tenor at a node not from E', CORE / 'almcore/portfoliolib/decision.py',
     '    if b.kind == \'flows\' and n:\n        last = b.expected_last(int(ctx.as_of))',
     '    if False:\n        last = b.expected_last(int(ctx.as_of))',
     'tests/test_portfolio.py::test_candidates_bought_by_both_strategies'),
    ('CORE: carried rows not re-supplied on another path', CORE / 'model/cells_run.py',
     "    if any(k is None for k in keys):\n        return b\n",
     "    if True:\n        return b\n",
     'tests/test_forward_view.py'),
    ('L cut at the horizon (as E is)', ROOT / 'absmodel/cells_node.py',
     '            out[j] = float(D.N0() + int(w[-1]) - 1)',
     '            out[j] = float(min(D.N0() + int(w[-1]) - 1, horizon))',
     'tests/test_portfolio.py::test_tenor_is_the_supplier_L_beyond_the_horizon'),
    ('opening z-spread re-calibrated on each path', ROOT / 'absmodel/cells_deal.py',
     "    if spec().get('zs') is not None:", "    if False:",
     'tests/test_opening_spread.py'),
]


def main(out):
    res = []
    only = [int(x) for x in sys.argv[2:]] if len(sys.argv) > 2 else range(len(M))
    for n, (name, f, old, new, tests) in enumerate(M):
        if n not in only:
            continue
        src = f.read_text()
        assert src.count(old) == 1, (name, src.count(old))
        f.write_text(src.replace(old, new))
        t0 = time.perf_counter()
        try:
            cwd = CORE if tests.startswith('core:') else ROOT
            r = subprocess.run([sys.executable, '-m', 'pytest', '-q', '-x',
                                *tests.replace('core:', '').split()],
                               cwd=cwd, capture_output=True, text=True)
        finally:
            f.write_text(src)
        last = (r.stdout.strip().splitlines() or [''])[-1]
        row = dict(mutation=name, file=str(f.relative_to(ROOT.parent)), tests=tests,
                   caught=r.returncode != 0, result=last, seconds=round(time.perf_counter() - t0, 1))
        res.append(row)
        print(json.dumps(row), flush=True)
    with open(out, 'w') as fh:
        for row in res:
            fh.write(json.dumps(row) + '\n')
    return 0 if all(x['caught'] for x in res) else 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else ROOT / 'results' / 'mutations.jsonl'))
