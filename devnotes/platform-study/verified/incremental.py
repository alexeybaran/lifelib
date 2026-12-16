"""Measure a verified edit on a pre-staged source tree. No cached object files."""
import json
from pathlib import Path
import tempfile
from time import perf_counter as clock
from experiment import stage, HERE, RULES, build, read, require, verify, digest


def main():
    root = Path(tempfile.mkdtemp(dir=HERE/"build",prefix="edit"))
    cfg,book,schema = stage(root,"va","lag1")
    old = read(root/"formulas.json")
    RULES["compiler_flags"] += " -O2 -fno-lto -DPILOT_CPU_NOFORCEINLINE"
    # Baseline artifacts are outside the edit tree. Require a second build from the new sources.
    started = clock()
    src = old["Projection"]["expenses"]
    require(src.count("premiums(t - 1)")==1,src)
    old["Projection"]["expenses"] = src.replace("premiums(t - 1)","premiums(t - 2)").replace("t >= 1","t >= 2")
    (root/"formulas.json").write_text(json.dumps(old))
    receipt = build(root,"va")
    receipt["edit_to_binary_s"] = clock()-started
    receipt["schedule"] = digest(root/"schedule/va.json")
    receipt.update(verify(root,cfg,book,schema,"lag2",False))
    receipt["edit_to_verified_s"] = clock()-started
    print(json.dumps(receipt,indent=2))


if __name__=="__main__":
    main()
