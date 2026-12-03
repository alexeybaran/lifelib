from common import *
for s in (0, 9003, 1):
    for r in (1, 30, 31, 32):
        tv = m.Path[s].Run[r].decision(23)['plan'].diagnostics['turnover']
        print(s, r, round(tv['forced_need'], 1), round(tv['forced_sales'], 1), round(tv['sales'], 1), round(tv['purchases'], 1), flush=True)
