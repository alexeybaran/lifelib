# Sample for mx2cy: 40 months forward, then re-reads of dropped months (exercises every branch).
from W12_nomx import mx_model as m
r = m.Run
for t in range(41):
    r.state(t)
    r.total(t)
for t in (5, 30, 13, 3):
    r.state(t)
