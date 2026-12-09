"""What each recorded reference run exercises (from the tapes).  -> results/tape_stats.json"""
import json
from pathlib import Path

import numpy as np
import wenv  # noqa: F401
import nalm_w1 as nw

HERE = Path(__file__).resolve().parent
TAPES = ('0_replay_5000', 'run2_replay_5000', 'run2x_replay_5000', 'run3_replay_5000',
         'run4_replay_5000', 'runberm_replay_5000', 'runenc_replay_5000', 'rungm_replay_5000',
         '0_rule_5000', '0_fixed_5000', '0_fixed_100', '0_rule_100', '0_fixedm_5000', '0_fixedm_100')


def stats(name):
    rec = nw.load_tape(name)
    m, ref, tape = rec['meta'], rec['ref'], rec['tape']
    meth = [r['method'] for r in ref]
    decs = set(m['decisions'])
    new_rows = sum(len(u) for t in tape for _, _, u in tape[t]['new'])
    return dict(
        run=m['run'], mode=m['mode'], n=m['n'], C=m['C'], NS=m['NS'],
        params={k: m['params'][k] for k in ('sale_mode', 'operating_base', 'buffer_use',
                                            'between')},
        merge=m['merge'], haircut_clock=None if m['haircuts'] is None else m['haircuts'].clock,
        opening=rec['opening']['kind'],
        decisions=len(decs), funding_months=sum(1 for t, x in enumerate(meth)
                                                if x == 'fund' and t not in decs),
        reinvest_months=sum(1 for x in meth if x == 'reinvest'),
        merges=sum(1 for r in ref if r['merge_ids']),
        cohorts_bought=sum(len(tape[t]['new']) for t in tape),
        rows_bought=new_rows,
        rows_max=max(r['nrows'] for r in ref), rows_held_max=max(r['nheld'] for r in ref),
        rows_at=[ref[t]['nrows'] for t in (0, 120, 240, 360, 480, 599)],
        cohorts_max=max(len(r['order']) for r in ref),
        months_receipt_haircut=sum(1 for r in ref if np.any(r['rec_lost'] != 0)),
        months_sale_haircut=sum(1 for r in ref if np.any(r['haircut'] != 0)),
        months_encumbered=sum(1 for r in ref if r['enc']),
        months_fx_conversions=sum(1 for r in ref if np.any(r['conv'] != 0)),
        months_ccy1_trade_cash=sum(1 for r in ref if r['trade_cash'][1] != 0),
        months_ccy1_receipts=sum(1 for r in ref if r['receipts'][1] != 0),
        months_ccy1_sweep=sum(1 for r in ref if r['sweep'][1] != 0),
        step_loop_s_while_recording=m['loop_s'])


out = {n: stats(n) for n in TAPES}
(HERE / 'results' / 'tape_stats.json').write_text(json.dumps(out, indent=1, default=str))
for n, s in out.items():
    print(n, {k: s[k] for k in ('decisions', 'funding_months', 'reinvest_months', 'merges',
                                'rows_max', 'cohorts_max', 'months_receipt_haircut',
                                'months_sale_haircut', 'months_encumbered',
                                'months_fx_conversions')})
