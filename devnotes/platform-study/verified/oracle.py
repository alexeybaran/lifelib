"""Trusted pinned formula input only. No generated functions or compiled plans."""
import functools
import json
from pathlib import Path
from types import SimpleNamespace
import numpy as np


def read(path):
    return json.loads(path.read_text())


class Table:
    def __init__(self, path, spec):
        self.a = np.fromfile(path, dtype=spec["dtype"]).reshape(spec["shape"], order="F")

    def __getitem__(self, index):
        return self.a[index].item()


class Model:
    def __init__(self, root, book, adjusted=True):
        self.data = SimpleNamespace()
        for k, spec in read(book / "data.json").items():
            v = spec["value"] if spec["kind"] == "scalar" else Table(book / "data" / (k+".bin"), spec)
            setattr(self.data, k, v if spec.get("access") == "attribute" else lambda x=v: x)
        src = read(root / "formulas.json")["Projection"]
        refs = read(root / "refs.json")["refs"]
        if adjusted and (root / "adjustments.json").exists():
            adj = read(root / "adjustments.json")
            src.update(adj["cells"])
            refs.update(adj.get("refs", {}))
        self.refs = {k: {"float":float.fromhex, "int":int, "bool":bool, "inttuple":tuple}
                     [v["kind"]](v["value"]) for k,v in refs.items()}
        self.code = {k: compile(s, k, "exec") for k,s in src.items()}

    def policy(self, idx):
        ns = dict(self.refs, data=self.data, idx=idx)
        for k, code in self.code.items():
            exec(code, ns)
            ns[k] = functools.cache(ns[k])
        return ns

    def project(self, schema, discrete):
        q = schema["quantities"]
        calls = schema.get("calls") or {k:[k] for k in q}
        roots = [(calls[k][0], tuple(self.refs.get(a,a) for a in calls[k][1:])) for k in q]
        p, h = schema["points"], schema["T"]
        out = np.zeros((p,len(q),h))
        disc = np.zeros((p,len(discrete),h), dtype="<i8")
        misses = hits = 0
        for i in range(p):
            ns = self.policy(i)
            length = ns["proj_len"]()
            if length != schema["proj_len"][i]:
                raise ValueError(f"horizon mismatch policy {i}")
            for t in range(length):
                for j,(k,args) in enumerate(roots):
                    out[i,j,t] = ns[k](t,*args)
                for j,k in enumerate(discrete):
                    disc[i,j,t] = ns[k](t)
            for k in self.code:
                info = ns[k].cache_info()
                misses += info.misses
                hits += info.hits
            ns.clear()
        return out, disc, dict(hits=hits, misses=misses)
