# devnotes/alm/m2

Milestone II working code: the step harness (Python), the native-execution lines N1–N3 and W1, and
the base model W0 that merges them. Nothing has been removed; this page says which files are the
base and which are kept as superseded references.

## Base model (W0) and superseded references

**The base** (W0, `experiments/m2/w0/RECORD.md`): one asset model on the real-state kernel.

| file | what it is |
|---|---|
| `w0alm.py` | assembly with ordinary modelx: model `W0`, ItemSpaces `Book[k]`, `Path[p]` and `Run[p, b]`, `build`, `attach(m, inputs, books)`, `spec` |
| `w0path.py` | the set-up: `BookData` (a `Book[k]` item's scenario-independent data, shared read only by its path items), `ScenarioArrays` and `shifted` (a scenario from plain arrays), `make` (a `Path[p]` item: the scenario's contexts, value table and lists on its book; or W1's tape replay whole), the liability source (captured or the compiled SEC model), `fill` |
| `w0pathf.py` | the `Path[p]` Cells: the liability link (N3's `Liab`, now per path item), `target0` |
| `w0form.py` | the `Run[p, b]` Cells: W1's month on the real state, plus the simple policy deciding natively and the liabilities read through the link |
| `native/nkern/kreal.pyx`, `.pxd` | the kernel: W1's real-state book keyed by (path, key), with N2's decision, pro-rata funding and threaded table fill ported in |
| `native/nkern/nstep.pyx`, `nlegkern.pyx` | books and the leg kernel the base still uses |

Shared support (current, used by the base and the earlier lines): `env.py`, `nhost.py`, `pathdata.py`,
`fixedprop2.py`, `step.py`, `wtape.py` (records W1's tapes), `universe.py`.

**Superseded references** (kept; they ran and were proven in their own records):

| files | line | status |
|---|---|---|
| `nform_k.py`, `nform_c.py`, `nalm.py` | N1 forms K and C | superseded by W0; runs on its own native build |
| `nform_k2.py`, `nalm2.py`, `native/nkern/kbook.pyx` | N2 (form K2, kernel `kbook`) | superseded by W0 (`kbook`'s decision, funding and fill are in `kreal`); `kbook` is unchanged and still builds; W0 uses its `sparse_rows` and `dot2` helpers |
| `nform_kl.py`, `nlink.py`, `nliab.py` | N3 (form K linked) | superseded by W0 (`w0pathf.py`, `w0path.py`) |
| `nform_w1.py`, `nalm_w1.py` | W1 | superseded by W0. `kreal`'s entries now take the path key as well, so these two run only at commit 91e76c72 with W1's native build (`/root/alm_build/m2/w1/native`) |

The step harness and its experiments (`a2c.py`, `a2w.py`, `decide.py`, `dectab.py`, `reinvest.py`,
`selection.py`, `valuers.py`, `outputs.py`, `compare.py`, `fixedprop.py`, `kern17/`) are not part of
the native line. They are unchanged.
