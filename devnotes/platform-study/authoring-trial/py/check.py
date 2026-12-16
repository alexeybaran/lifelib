"""Public tests at the native boundary. No generated worker needed."""
import json
import threading
from concurrent.futures import ThreadPoolExecutor
from route import activate, Model, BOOK
from model import definitions
from bind import bind


def typed():
    cells, _ = definitions("amount1")
    cells.update(identity="def identity(x: int) -> int: return x",
                 truth="def truth(x: bool) -> bool: return x")
    graph = bind(cells)
    ns = activate(Model(BOOK,BOOK,False),(cells,{})).policy(0)
    amount = 19324.641075617797
    ident = 2**53 + 1
    assert ns["identity"](ident) == ident and type(ns["identity"](ident)) is int
    assert ns["truth"](True) is True and ns["truth"](False) is False
    assert ns["fee_by_amount"](amount) == amount * 0.01
    failed = []
    for bad in ("identity(1.5)", "identity(True)", "truth(1)", "fee_by_amount()"):
        try:
            bind(cells | {"probe":f"def probe(t: int) -> int:\n    return {bad}"})
        except ValueError as ex:
            assert "probe:2:12" in str(ex)
            failed.append(str(ex))
        else:
            raise AssertionError(bad)
    return dict(bound={k:graph[k] for k in ("fee_by_amount","truth","identity")},
                rejected=failed, id=ns["identity"](ident), fee=ns["fee_by_amount"](amount),
                booleans=[ns["truth"](x) for x in (True,False)])


def weak():
    import traceback
    cells, refs = definitions("guard")
    cells["fee_helper"] = cells["fee_helper"].replace(">= 2",">= 1")
    ns = activate(Model(BOOK,BOOK,False),(cells,refs)).policy(5)
    try:
        ns["expenses"](1)
    except ValueError as ex:
        frame = traceback.extract_tb(ex.__traceback__)[-1]
        assert frame.filename=="partial_fee" and str(ex)=="eager history"
        return dict(cell=frame.filename, line=frame.lineno, id=ns["point_id"](), month=1, error=str(ex))
    raise AssertionError("unsafe call accepted")


def concurrent():
    barrier = threading.Barrier(2)
    base = Model(BOOK,BOOK,False)
    parent = definitions("month1")
    saved = json.dumps(parent)
    modified, refs = definitions("override")
    # Simulate inheritance as dictionary overlay; inherit expense caller unchanged.
    child = (parent[0] | {"fee_by_month":modified["fee_by_month"]}, parent[1] | refs)
    assert child == (modified,refs)

    def evaluate(changing):
        trace = []
        for revision in [parent,child,parent,child,json.loads(saved)]:
            ns = activate(base,revision if changing else parent).policy(5)
            barrier.wait(timeout=20)
            trace.append(dict(id=ns["point_id"](), month=2, rate=ns["phi_glwb"](2),
                              helper=ns["fee_by_month"](2), net=ns["net_cf"](2)))
            ns.clear()
        return trace

    with ThreadPoolExecutor(2) as pool:
        a,b = pool.map(evaluate,[False,True])
    assert all(x==a[0] for x in a+b[::2])
    assert b[1]==b[3] and b[1]["rate"]==0.0135 and b[1]["helper"]==2*a[0]["helper"]
    assert b[1]["net"]!=a[0]["net"] and b[1]["rate"]!=a[0]["rate"]
    return [a,b]


if __name__=="__main__":
    print(json.dumps(dict(weak=weak(),typed=typed(),sessions=concurrent()),indent=2))
