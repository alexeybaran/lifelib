# J · native expense and premium slice

Use Julia 1.13.4 on PATH and Python with NumPy. From this directory run

    julia --startup-file=no semantic.jl | diff -u semantic.json -
    julia --startup-file=no reject.jl
    python run.py

The two native VA @cell definitions come from native-study/julia/models/va.jl.
fee.txt is the sole edit template. The semantic export binds both lags and
serializes only the added term after checking its exact supported form.
The surrounding active guard remains in the expense body. The export can
test interoperability of an edit with another planner. It cannot certify
an entire Julia-to-C++ model translation.

For the two-month edit compiler.jl captures syntax before macro expansion,
binds two Float64 roots, three scalar references and six explicit monthly
inputs, and derives guarded lag, tight-edge order and ring sizes before
loading any policies. Four FP64 slots per row suffice because all offsets
are nonpositive and current-month reads follow their producers. This
prototype uses trusted pinned source. It recognizes direct monthly calls
and integer lower-bound guards. It lacks general Julia symbol resolution,
a solver, dynamic-key support and independent verification of arbitrary
helper effects. The negative tests cover unsafe history, leads, a changed
fee outside the export contract and an unknown call.

slice.jl then loads the pinned recursive implementation on the same edit.
It supplies monthly boundary values (including Bool and Int converted to
exactly representable FP64 on this fixture), and independently computes
both expected series. The native worker must agree exactly with recursion.
The Python harness additionally checks the shipped base plus guarded fee
with the same activity mask. The first shipped comparator used column 13
(net_cf) as expense, revealing a 99,717-unit error despite equality with
recursion. The regression fix resolves both columns from results.json.

receipt.txt records process launch through verification and seven exploratory
isolated kernel measurements. The latter exclude recursive boundary production,
input/output storage, export and verification. The boundary has 6 × 735 × 23
values, and both output series include padded months. This is a feasibility
probe without a comparable whole-product throughput or edit-time ranking.
