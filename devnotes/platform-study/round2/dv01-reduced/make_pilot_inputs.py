"""Round 2: assemble the DV01 pilot inputs (small enough for the repository) from the live-modelx dump made by
dump_dv01.py and dump_formulas.py.
  formulas.json            the source of every Cell of Actual, Valuation and Market, by Space and Cell name
  refs.json, data.json, data/*.bin, types.json, esg_P.bin        the inputs (see dump_dv01.py)
  report.json, report_dv01.bin, report_cs01.bin                    the report on the 14 shipped policies, and every item's liability_pv
  cells_SPACE.bin + cells.json   cached Cell values of a few items, for debugging a port: float64 rows
                           [cell id, key1, key2, key3, key4, arg1, arg2, value]; keys and Cell names in cells.json
Usage: python make_pilot_inputs.py DUMP_DIR FORMULAS.json OUT_DIR"""
import json, os, shutil, sys
import numpy as np
D, FJ, OUT = sys.argv[1:4]
os.makedirs(OUT, exist_ok=True)
for f in ("refs.json", "data.json", "types.json", "esg_P.bin", "report.json", "report_dv01.bin", "report_cs01.bin"): shutil.copy(f"{D}/{f}", OUT)
shutil.copytree(f"{D}/data", f"{OUT}/data", dirs_exist_ok=True); shutil.copy(FJ, f"{OUT}/formulas.json")
meta = json.load(open(f"{D}/ref.json"))
KEEP = {"Valuation": {(-1, 0, 1, -1), (11, 7, 1, 4), (23, 12, 1, 11)}, "Actual": {(0, 1, -9, -9), (7, 1, -9, -9), (12, 1, -9, -9)},
        "Market": {(0, 1, -1, -9), (12, 1, -1, -9), (12, 1, 4, -9), (24, 1, 11, -9)}}
out = {}
for sp, keep in KEEP.items():
    names = sorted(k.split("__", 1)[1] for k in meta if k.startswith(sp + "__")); rows = []
    for cid, c in enumerate(names):
        r = np.fromfile(f"{D}/ref/{sp}__{c}.bin").reshape(-1, 7)
        sel = np.array([tuple(int(x) for x in k) in keep for k in r[:, :4]])
        if sel.any(): rows.append(np.column_stack([np.full(int(sel.sum()), float(cid)), r[sel]]))
    a = np.vstack(rows); a.tofile(f"{OUT}/cells_{sp}.bin")
    out[sp] = dict(cells=names, nargs={c: meta[f"{sp}__{c}"]["nargs"] for c in names}, rows=int(len(a)), items=sorted(keep),
                   key=dict(Valuation="valuation_month, idx, scen_id, shock", Actual="idx, scen_id, -9, -9", Market="as_of_month, scen_id, shock, -9")[sp])
json.dump(out, open(f"{OUT}/cells.json", "w"), indent=1)
print({sp: v["rows"] for sp, v in out.items()})
