# pilot-package

The material for the platform pilot. Each agent reads:

1. `PILOT-BRIEF.md`: the tasks, the rules, the interface and the references (the same for every platform);
2. its own addendum, `PILOT-ADDENDUM-<platform>.md` (julia, incumbent, rust, dotnet, codon, mojo):
   installation from the allowed hosts and what is particular to the platform;
3. `inputs/README.md`: every input and reference file, with its exact format.

| Path | Content |
|---|---|
| `inputs/dv01/` | The nested DV01 model (reduced scope): formulas, data, references from live modelx (tasks A, C1, C2, F) |
| `inputs/asset/` | The asset step: the plain-Python reference `w6ref.py`, its tables and its reference results (task B) |
| `check_outputs.py` | The comparison the evaluator runs on every prototype: `python3 pilot-package/check_outputs.py asset|shipped|twins1050|change|rerun OUT_DIR` (NumPy only) |
| `toolchains/codon/` | Added by the coordinator: `install-codon.sh` and `CODON-BUILD.md` for the Codon pilot |

The inputs of task U (the unseen model) are not here: they are published with its message.
