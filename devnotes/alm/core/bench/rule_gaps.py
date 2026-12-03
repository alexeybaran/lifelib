"""Seventh check M1: the key-rate gap the rule leaves beyond the band, every rule decision of the
T = 36 fixture (paths 0, 1, 9003, 9004; every rule run), on the code tree CORE.

usage: python bench/rule_gaps.py CORE OUT.jsonl

CORE is a checkout's devnotes/alm/core (this tree, or a worktree of an earlier commit, run with
ALMCORE_PURE=1 and its own ALM_BUILD so the two fixtures do not share a folder).  One JSON line
per decision: path, run, month, gap_left (by 'ccy:key') and its sum, margin sales, purchases
held back, bond purchases, swap notional, turnover share."""
import json
import sys

CORE = sys.argv[1]
sys.path[:0] = [CORE, CORE + '/tests']
import almcore_path  # noqa: E402
almcore_path.setup()
import model_fixture as F  # noqa: E402

PATHS = (0, 1, 9003, 9004)


def main():
    m = F.get()
    specs = F.specs()
    runs = [r for r, sp in sorted(specs.items()) if sp.strategy.kind == 'rule']
    with open(sys.argv[2], 'w') as out:
        for s in PATHS:
            for r in runs:
                R = m.Path[s].Run[r]
                for t in range(R.v0(), R.last() + 1):
                    if not R.is_decision(t) or R.decision(t)['plan'].method != 'rule':
                        continue
                    d = R.decision(t)['plan'].diagnostics
                    k, tv = d.get('kr_rebalance', {}), d['turnover']
                    gl = k.get('gap_left', {})
                    out.write(json.dumps(dict(
                        s=s, run=r, t=t, mode=k.get('mode'), gap_left=gl,
                        gap_left_sum=float(sum(gl.values())), gap_cause=k.get('gap_cause', {}),
                        ladder_short=float(k.get('ladder_short', 0.0)),
                        bond_purchases_kept=float(k.get('bond_purchases_kept', 0.0)),
                        margin_sales=float(k.get('margin_sales', 0.0)),
                        purchases_held_back=float(k.get('purchases_held_back', 0.0)),
                        purchases=float(tv['purchases']), sales=float(tv['sales']),
                        swap_notional=float(k.get('swap_notional', 0.0)),
                        turnover_share=float(tv['turnover_share']))) + '\n')
    print('done', sys.argv[2])


if __name__ == '__main__':
    main()
