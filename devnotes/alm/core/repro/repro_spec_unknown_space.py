"""modelx-cython: a spec entry for a Space that does not exist at that level is ignored silently.

The model has Outer.Inner.  A spec that declares 'Inner' at the top level (instead of inside
Outer's 'spaces') is accepted; Inner's Cells then get no declared size for 'd', which is sized
from the trace instead, and a compiled run fails later with "argument index out of range".
Expected: an error (or warning) naming the unknown Space.  Run: python repro_spec_unknown_space.py"""
from modelx_cython.config import TransSpec

wrong = TransSpec({'spaces': {'Outer': {'cells_param_size': {'t': 10}},
                              'Inner': {'cells_param_size': {'d': 2147483647}}}})
right = TransSpec({'spaces': {'Outer': {'cells_param_size': {'t': 10},
                                        'spaces': {'Inner': {'cells_param_size': {'d': 2147483647}}}}}})
path = 'model._m_Outer._m_Inner'
print('top-level Inner entry   ->', wrong.get_declared_sizes(path)[1])   # no 'd', no warning
print('nested Inner entry      ->', right.get_declared_sizes(path)[1])   # 'd' declared
