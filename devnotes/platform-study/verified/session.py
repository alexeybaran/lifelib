"""Small immutable revision library for lazy Python evaluation, per-user cache ownership."""
from copy import copy
from functools import lru_cache
import hashlib
import json
from pathlib import Path
import tempfile
from time import perf_counter as clock
from experiment import stage, HERE, require, read, digest
from oracle import Model


class Session:
    def __init__(self, base, inputs, idx):
        self.base = base
        self.inputs = inputs
        self.idx = idx
        self.cache = lru_cache(maxsize=2)(self.bind)

    def bind(self, code_id, assumption, source):
        view = copy(self.base)
        view.refs = dict(self.base.refs, expense_maint=assumption)
        view.code = dict(self.base.code, expenses=compile(source,"expenses","exec"))
        return view.policy(self.idx)

    def answer(self, source, assumption):
        key = hashlib.sha256(source.encode()).hexdigest()
        ns = self.cache(key,assumption,source)
        return ns["expenses"](2)


def main():
    with tempfile.TemporaryDirectory(dir=HERE/"build") as directory:
        root = Path(directory)
        _,book,_ = stage(root,"va","lag2")
        base = Model(root,book)
        source = read(root/"formulas.json")["Projection"]["expenses"]
        a,b = [Session(base,book,0) for _ in range(2)]
        anchor = a.answer(source,100.)
        changed = b.answer(source,75.)
        require(anchor!=changed and a.answer(source,100.)==anchor,"cross-user contamination")
        unit = base.policy(0)["premiums"](0)
        times = []
        for i in range(100):
            rate = .01 + i*.0001
            text = source.replace("0.01 * premiums",f"{rate} * premiums")
            tick = clock()
            value = a.answer(text,100.)
            require(abs(value-anchor-(rate-.01)*unit)<1e-8,"wrong variant")
            times.append(clock()-tick)
            if i in (9,99):
                require(b.answer(source,75.)==changed,"stale user B")
                print(json.dumps(dict(variants=i+1,source=digest(root/"formulas.json"),
                                      seconds=times,cache=a.cache.cache_info()._asdict())))
        require(a.answer(source,100.)==anchor,"restore after eviction")


if __name__=="__main__":
    main()
