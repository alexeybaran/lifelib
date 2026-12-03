# Runs: the commands behind the tables-only figures

The scripts that produced the figures in `sech/CASE-ALL.md`, `sech/BLOCKS.md` section 0 and `CASE-MYGA.md`, as they
were run. They call the harness one level up (`sech.py`, `blocks*.py`, `cellcost.py`, `domaingrid.py`,
`coldstack.py`) and read and write a work directory, `$SECH_WORK`. Results summarised from that directory are in
`sech/results/`; raw logs and builds are not kept in the repository.

## Environment

`$SECH_WORK/env.sh` sets the variables; `env.example.sh` here is the template:

| variable | what |
|---|---|
| `SECH_REPO` | this repository's checkout |
| `SECH_PRODUCTS` | lifelib-products main `4de4d352`, its `lifelib/libraries` (the released `X_SEC` models) |
| `SECH_BRANCH` | `$SECH_REPO/lifelib/libraries` (the `X_SECH` texts) |
| `SECH_SE` | the SE texts (`c^` of each compile step), only for `sech.py count`'s SE columns |
| `SECH_PY` | free-threaded CPython 3.14 with Cython 3.3, pandas, numpy, valgrind on the path |
| `SECH_PROBE` | a scratch directory for the probe library `sech.py` builds |
| `SECH_TREES` | compiler trees, each a directory with `modelx-cython/` and `modelx/` checkouts |
| `REFERENCE` | tree: modelx-cython `eb7fcc4`, modelx `fec516d` (the released text's reference compiler) |
| `TABLES2` | tree: modelx-cython `ea86cae` (`r5/tables-only`), modelx `f83a55a` |
| `TABLES` | tree: modelx-cython `d4f15ac`, modelx `f83a55a` (generates sources byte-identical to `ea86cae`'s for the models measured there) |
| `COLLECT` | tree: modelx-cython `0cb1cb7` (the Collect pull request), modelx `f83a55a` |
| `DV01_SEC_SRC` | a checkout of `alexeybaran/lifelib` branch `pr/sec-dv01-collect-6` at `58dab1ac` (`dv01_sec`) |
| `H` | `$SECH_REPO/sech/harness/sech.py` |

## Scripts

Acceptance of a text, on `ea86cae`:
- `final_one.sh MODEL`: values, build, check, ir of the tables-only text and build, ir of the released text, and
  the per-cell site comparison (`$SECH_WORK/tc2/`); `final_read.py MODEL ...` prints the result line.
- `accept.sh MODEL RELEASED_BUILD [--far]`: the same for a changed text against an existing released build, then the
  domain grid (`$SECH_WORK/tc3/`); `accept_read.py MODEL ...` prints the result with the ratio before and after.
- `srcdiff.sh MODEL ...`: translates each accepted build again on another compiler tree and compares every generated
  `.py`, `.pyx` and `.pxd` file (the "translate-only" comparisons; the tree is set at the top).

Tables of the pages:
- `final_table.py MODEL ...` (values, checks, three instruction figures and the two ratios), `sizes.py MODEL ...`
  (lines, cells and lines changed against the released text), `mdtable.py` (the CASE-ALL model table from both);
  `blocks_md.py` one level up gives the bucket tables and the override list.
- `helpers.py`: the table-helper cost by function, from two callgrind dumps.
- `edges.py MODEL ...`: released call edges the tables-only text no longer has (the scope of the kept helpers);
  `celldiff.py MODEL NAME ...`: one cell's released and tables-only text side by side; `restore.py MODEL SPACE NAME
  ...`: takes named items from the released text into `X_SECH`.

Cold stack: `coldstack_reference.sh` (released on `eb7fcc4` against tables-only on `ea86cae`) and
`coldstack_same.sh` (both on `ea86cae`).

DV01 (`dv01_sech` against `dv01_sec`):
- `dv01_timing.sh`: 1,050 policies, Direct and Collect, 1 and 4 workers, five rounds with the run order rotated, for
  `dv01_sec` on `0cb1cb7` and on `ea86cae` and `dv01_sech` on `ea86cae`.
- `dv01_values.sh`: the per-entry reports of the same runs, one fresh process each, for the 1-versus-4-worker
  differences.
- `dv01_phases.py`, `dv01_callgrind.sh`, `dv01_cachegrind.sh`, `rusage.py`: the Direct route's phases, instruction
  counts, simulated cache misses and page faults.

Compiler evaluations: `dia_power_kinds.sh` (DIA's inline-bound text on the power-kinds branch, a measurement only)
and `pass.sh HASH [MODEL ...]` with `pass_table.py` (a pass of the tables-only and released texts on one commit of
the fast-reads branch, `REL=0` to skip the released builds).
