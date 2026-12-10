# backends/python: the Python-hosted extra entry (frozen)

**Frozen at the earlier schedules.** This entry runs the same kind of generated C bodies as the C/C++ candidate
(`backends/cpp`), under a Python host: Cython drives the CPU loop, and CuPy with NVRTC drives the GPU. It is not a
candidate. It was last brought up to date for stage 1 (MYGA, ULSG, VA), with a DV01 prototype added before the
owner's decision.

It does **not** follow the changes made after the precision study (lifelib 8bd26eb):
- the `expm1` and `log1p` node kinds;
- one-route CS01;
- the f32 reduction (5a) and the f32 rounding (5b);
- the scored 1 bp DV01 checker.

It also predates the native data layer. Its generator stops on the new node kinds, so it runs only on schedules
from before that commit.

Use `backends/cpp` for everything current. `REPORT.md` here describes this entry as it was.
