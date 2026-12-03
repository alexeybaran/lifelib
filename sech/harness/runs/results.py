"""Collect the summaries behind the pages from $SECH_WORK into sech/results/ (JSON only; no logs, no builds).

    results.py

Writes, under sech/results/:
  final_table.json   per model: values, checks, instructions per projection (tables-only on ea86cae, released on
                     ea86cae, released on eb7fcc4), ratios (a) and (b)      (from runs/final_table.py)
  sizes.json         per model and Space: code lines and cells, released and tables-only, lines changed (sizes.py)
  blocks.json        the bucket tables and the override list (blocks_md.py)
  grid/MODEL.json    per model: the grid summary, per-cell counts, both-raise pairs, skipped cells, declared and
                     array-accident calls (domaingrid.py's JSON without the per-call lists)
  cellwise/MODEL.json per model: the per-cell compiled = live counts (cellwise.py)
  walltime/MODEL.json per model: wall time per projection, both texts (walltime.py)
  dv01.json          the DV01 timing summary and the per-entry 1-versus-4-worker differences
"""
import json
import os
import shutil
from pathlib import Path

WORK = Path(os.environ["SECH_WORK"])
OUT = Path(__file__).resolve().parents[2] / "results"


def copy_json(src, dst, keep=None):
    if not src.exists():
        return False
    d = json.loads(src.read_text())
    if keep:
        d = {k: d[k] for k in keep if k in d}
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(json.dumps(d, indent=1, default=str) + "\n")
    return True


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for name in ("table.json", "sizes.json", "blocks.json", "grid.json"):
        src = WORK / "final" / name
        if src.exists():
            shutil.copyfile(src, OUT / ("final_table.json" if name == "table.json" else
                                        "grid_summary.json" if name == "grid.json" else name))
    for f in sorted((WORK / "grid").glob("*_SEC.json")):
        copy_json(f, OUT / "grid" / f.name, keep=("model", "points", "cap", "summary", "per_cell", "skipped",
                                                  "array_accidents", "variants", "cells"))
    for f in sorted((WORK / "cellwise").glob("*_SEC.json")):
        copy_json(f, OUT / "cellwise" / f.name)
    for f in sorted((WORK / "wall").glob("*_SEC.json")):
        copy_json(f, OUT / "walltime" / f.name)
    dv = {}
    for name, key in (("timing/summary.json", "timing"), ("vals/compare.json", "one_vs_four"),
                      ("phases.json", "phases")):
        p = WORK / "dv01" / name
        if p.exists():
            dv[key] = json.loads(p.read_text())
    if dv:
        (OUT / "dv01.json").write_text(json.dumps(dv, indent=1) + "\n")
    print(f"written {OUT}")


if __name__ == "__main__":
    main()
