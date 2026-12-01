# mx2cy trace for the X-COST probe model: exercises every Cell with the types used later.
from xcost_nomx import mx_model as m

B = m.Boundary
for rep in range(2):
    B.loop_base(rep); B.loop_dd(rep); B.loop_mv(rep); B.loop_meth(rep); B.loop_attr(rep); B.loop_make(rep)
    B.loop_dd_f(rep); B.loop_mv_f(rep); B.loop_meth_f(rep); B.loop_attr_f(rep); B.loop_make_f(rep)
for i in range(100):
    B.cell_dd(i); B.cell_base(i)
K = m.Kernel
for rep in range(2):
    K.values(rep); K.risk(rep); K.values_tab(rep); K.risk_tab(rep)
for rep in range(2):
    m.Trivial.collect(rep)
    m.TrivialInd.collect(rep)
for b in range(3):
    m.Trial.collect(b + 0.5)
I = m.Inner
for b in (0.5, 1.0, 2.0):
    I.min_cash(b)
