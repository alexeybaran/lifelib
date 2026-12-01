"""Reproducer (modelx, owner's branch): assigning an input *Cells* of another model from inside
a formula is refused, and the refusal is masked: ``set_value_from_key`` formats the message
with ``"... %s" % key`` where key is the empty tuple, so a TypeError ("not enough arguments
for format string") is raised instead of the intended KeyError.

BondPortfolio's ``Data.input_path`` is such a Cells, so a Cell of the ALM model cannot generate
flows for instruments it creates during a run (X-DERIV hit this in Portfolio.cohort)."""
import traceback

import modelx as mx

b = mx.new_model("B")
sb = b.new_space("Data")
sb.new_cells("input_path", formula=lambda: "default")      # an input Cells with no argument
sb.new_cells("use", formula=lambda: input_path() + "!")

a = mx.new_model("A")
sa = a.new_space("S")
sa.data = sb


def make(x):
    data.input_path = x            # what a cohort-creating Cell would do
    return data.use()


sa.new_cells("make", formula=make)
sb.input_path = "outside a formula: fine"
print(sb.use())
try:
    sa.make("inside a formula")
except Exception as e:
    cause = e.__cause__ or e.__context__
    print(type(e).__name__, "->", type(cause).__name__ if cause else None, ":", cause)
    traceback.print_exc(limit=-3)
