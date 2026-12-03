"""F1: log every derivative buy/sell of a rule decision with the caller and the book's buffer
before/after, and the stage cash/target, to attribute the post-trade cash above floor+buffer."""
import sys, inspect
sys.path.insert(0, '/home/user/alm_build/rev6-scratch')
from common6 import *
from almcore.mandate import rules
ob, os_ = rules._Book.buy, rules._Book.sell
def buy(self, i, u):
    c = self.D.cand
    if c['deriv'][i]:
        b0 = self.margin.buffer()
        ob(self, i, u)
        fr = inspect.currentframe().f_back
        print(f"    BUY  {fr.f_code.co_name}: cand {i} kind {c['kind'][i]} ccy {c['ccy'][i]} units {u:,.1f} notional {u*c['notional'][i]:,.0f} "
              f"dvd {np.round(u*np.array([c[f'dvd{k}'][i] for k in range(self.D.S)]),0)} wcf {u*c['wcf'][i]:,.1f} buffer {b0:,.1f}->{self.margin.buffer():,.1f}")
        return
    return ob(self, i, u)
def sell(self, idx, units, forced=False):
    h = self.D.held
    d = h['deriv'][idx]
    b0 = self.margin.buffer(); c0 = self.cash @ self.fx
    out = os_(self, idx, units, forced)
    if np.any(d):
        fr = inspect.currentframe().f_back
        print(f"    SELL deriv {fr.f_code.co_name}: held {idx} units {np.round(units,1)} notional {np.round(units*h['notional'][idx])} buffer {b0:,.1f}->{self.margin.buffer():,.1f} cash {c0:,.1f}->{self.cash@self.fx:,.1f}")
    return out
rules._Book.buy, rules._Book.sell = buy, sell
for arg in sys.argv[1:]:
    s, r, t = (int(x) for x in arg.split(':'))
    R = m.Path[s].Run[r]
    inp = R.Decision[t].inputs()
    print(f'== path {s} run {r} month {t}')
    pl = R.strategy().decide(inp)
    x = post_req(inp, pl)
    print(f"  post excess vs floor+buf {x['liq']-x['floor']-x['buf']:,.1f}; margin_sales {pl.diagnostics['kr_rebalance']['margin_sales']:,.1f}")
