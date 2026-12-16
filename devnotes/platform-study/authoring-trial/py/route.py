"""One resident interpreter, immutable exported revisions and fresh Cell caches."""
import ast
import hashlib
import json
import os
import sys
import time
from pathlib import Path
import numpy as np
from bind import bind
from model import BOOK, definitions

sys.path.insert(0,str(BOOK.parents[1] / "verified"))
from oracle import Model, read


def activate(base, revision):
    cells, refs = revision
    from copy import copy
    session = copy(base)
    session.code = base.code | {name:compile(s,name,"exec") for name,s in cells.items()}
    session.refs = base.refs | refs
    return session


def diagnostics(model, cells, schema):
    """Project the annual definition on a horizon ending at each queried month."""
    labels = read(BOOK.parents[1] / "verified/contract.json")["discrete"]["va"]
    annual = ast.parse(cells["is_wd_year"])
    f = annual.body[0]
    f.name = "wd_in_year"
    for node in ast.walk(f):
        if isinstance(node, ast.For):
            # Leave every original start and end constraint in force.
            stop = node.iter.args[-1]
            node.iter.args[-1] = ast.Call(ast.Name("min",ast.Load()),
                [stop, ast.parse("t + 1",mode="eval").body],[])
    projected = activate(model,({"wd_in_year":ast.unparse(annual)},{}))
    discrete = np.zeros((schema["points"],len(labels),schema["T"]),dtype="<i8")
    ids = np.empty(schema["points"],dtype="<i8")
    for idx, length in enumerate(schema["proj_len"]):
        ns = projected.policy(idx)
        ids[idx] = ns["point_id"]()
        for t in range(length):
            for col,k in enumerate(labels):
                value = ns[k](t)
                if type(value) not in (int,bool):
                    raise TypeError((k,idx,t,value))
                discrete[idx,col,t] = value
        ns.clear()
    return discrete.tobytes(), ids.tobytes()


def run(out, cases):
    book = Path(os.environ.get("POC_BOOK", BOOK))
    base = Model(BOOK,book,False)
    schema = read(BOOK / "results.json")
    out.mkdir(parents=True,exist_ok=True)
    for case in cases:
        started = time.monotonic()
        revision = definitions(case)
        cells, refs = revision
        binding = bind(cells)
        model = activate(base,revision)
        projected, _, memo = model.project(schema,[])
        discrete, ids = diagnostics(model,cells,schema)
        report = projected.astype("<f8").tobytes()
        if not np.isfinite(projected).all():
            raise ValueError(f"{case} nonfinite")
        ns = model.policy(22)
        obs = dict(policy=ns["point_id"](), entry=ns["t_entry"](), expenses2=ns["expenses"](2))
        if case == "preissue":
            try:
                ns["late_fee"](2)
            except ValueError as ex:
                obs["forced_failure"] = str(ex)
            else:
                raise AssertionError("late_fee total")
        ns.clear()
        native = dict(discrete_sha256=hashlib.sha256(discrete).hexdigest(),
                      ids_sha256=hashlib.sha256(ids).hexdigest(), memo=memo, trace=obs, sha256=hashlib.sha256(report).hexdigest(),
                      id6_month2=float(projected[5,schema["quantities"].index("net_cf"),2]),
                      elapsed=time.monotonic()-started)
        (out / f"{case}.i64").write_bytes(discrete)
        (out / f"{case}.ids").write_bytes(ids)
        (out / f"{case}.bin").write_bytes(report)
        (out / f"{case}.json").write_text(json.dumps(dict(
            cells=cells, refs=refs, binding=binding, native=native),indent=2)+"\n")
        print(case,native["sha256"],flush=True)


if __name__ == "__main__":
    run(Path(sys.argv[1]),sys.argv[2:])
