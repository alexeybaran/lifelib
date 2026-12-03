import json, sys
rows = [json.loads(l) for l in open(sys.argv[1])]
sel = [(int(a), int(b)) for a, b in (x.split(':') for x in sys.argv[2].split(','))]
for s, r in sel:
    print(f'=== path {s} run {r}')
    for d in rows:
        if d['s'] != s or d['r'] != r: continue
        t = d['t']
        if d['dec']:
            print(f"t{t:2d} DEC liq_pre {d['liq_pre']:9,.0f} floor {d['floor']:8,.0f} buf_cur {d['buf_cur']:8,.0f} buf_after {d['buffer_after']:8,.0f} forced_need {d['forced_need']:9,.0f} sales {d['sales']:9,.0f} purch {d['purchases']:9,.0f} turnover {d['turnover']:8,.0f} ({d['turnover']/d['base']:.2%}) forced {d['forced']:8,.0f} gap {d['floor_gap']:6,.0f} liq_after {d['liq']:9,.0f} cash% {d['liq']/d['value']:.2%}")
        else:
            extra = ''
            if 'target_buffer' in d:
                extra = f"tgt_buf {d['target_buffer']:9,.0f} own {d.get('own_target', float('nan')):9,.0f} k* {d.get('argmax_k', -1):2d}/{d.get('K', -1):2d} minres {d.get('min_reserve_for_nd', float('nan')):9,.0f} cfchk {d.get('cf_vs_buffer_cf', 0):.1e} reinv {d.get('reinvested', 0):8,.0f}"
            print(f"t{t:2d} {d['method']:8s} liq_pre {d['liq_pre']:9,.0f} floor {d['floor']:8,.0f} buf_cur {d['buf_cur']:8,.0f} {extra} liq {d['liq']:9,.0f} cash% {d['liq']/d['value']:.2%}")
