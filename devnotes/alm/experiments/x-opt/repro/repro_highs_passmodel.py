"""highspy 1.16 traps met while passing an LP from arrays (no modelling layer).

1. passModel(...) with an *empty* integrality array returns kError and the model stays empty;
   run() then reports 'Empty' as if solved.  The array must have num_col entries (zeros for LP).
2. A warning status (kWarning, e.g. infinite bounds given as +-inf) is not an error.
3. HiGHS presolve on the X-OPT decision LP costs about as much as the simplex itself
   (see results: 70 vs 24 ms at 6,093 columns; 185 vs 82 ms at 15,093)."""
import highspy
import numpy as np

h = highspy.Highs(); h.setOptionValue('output_flag', False)
st = h.passModel(2, 1, 2, 1, 1, 0.0, np.array([1., 1.]), np.zeros(2), np.full(2, 1e30),
                 np.array([1.]), np.array([1e30]), np.array([0, 1], np.int32),
                 np.array([0, 0], np.int32), np.array([1., 1.]), np.zeros(0, np.int32))
h.run()
print('empty integrality:', st, h.modelStatusToString(h.getModelStatus()))
h = highspy.Highs(); h.setOptionValue('output_flag', False)
st = h.passModel(2, 1, 2, 1, 1, 0.0, np.array([1., 1.]), np.zeros(2), np.full(2, 1e30),
                 np.array([1.]), np.array([1e30]), np.array([0, 1], np.int32),
                 np.array([0, 0], np.int32), np.array([1., 1.]), np.zeros(2, np.int32))
h.run()
print('num_col zeros:    ', st, h.modelStatusToString(h.getModelStatus()), h.getSolution().col_value)
