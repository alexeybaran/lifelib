"""Rebind all exported VA Cells to a live modelx Projection."""
import modelx as mx
from run import *


def session(model, book, idx):
    raw = Model(book, book, False)
    space = model.new_space("Projection", refs=dict(raw.refs, data=raw.data, idx=idx))
    definitions = e.read(book / "formulas.json")["Projection"]
    definitions.update(revision("amount2")[0])
    for name, source in definitions.items():
        space.new_cells(name, source)
    return space


def query(p):
    t = perf_counter()
    net = p.net_cf(2)
    cold = perf_counter() - t
    t = perf_counter()
    assert net == p.net_cf(2)
    warm = perf_counter() - t
    return dict(id=p.point_id(), month=2, net=net, expenses=p.expenses(2),
                premium=p.premiums(0), fee=p.fee_by_amount(p.premiums(0)),
                rate=p.phi_glwb(2), cold=cold, warm=warm,
                cache={k:len(p.cells[k]) for k in ("net_cf","expenses","premiums","fee_by_amount")})


def capture(p):
    """Ensure every inherited definition is accounted for before incremental reuse."""
    base, _ = revision("amount2")
    raw = e.read(ROOT / "round2/va-inputs/formulas.json")["Projection"]
    for k in set(raw)-set(base):
        if ast.dump(fn(p.cells[k].formula.source)) != ast.dump(fn(raw[k])):
            raise ValueError(f"{k}:1 changed outside the trusted graph")
    return {k:p.cells[k].formula.source for k in base}, {"phi_glwb_curr":p.phi_glwb_curr}


def run_live():
    t = perf_counter()
    book = ROOT / "round2/va-inputs"
    m = mx.new_model()
    p = session(m,book,5)
    d = m.new_space("Derived",bases=p,refs={"phi_glwb_curr":0.0135})
    info = dict(modelx=mx.__version__, load=perf_counter()-t, base=query(p), child=query(d))
    assert info["child"]["rate"] == 0.0135 != info["base"]["rate"]
    d.fee_by_amount.formula = revision("amount1")[0]["fee_by_amount"]
    info["after_edit"] = {k:len(d.cells[k]) for k in ("net_cf","expenses","premiums","fee_by_amount")}
    info["rebound"] = query(d)
    assert info["rebound"]["fee"]*2 == info["child"]["fee"]
    assert query(p)["net"] == info["base"]["net"]
    info["effective"] = capture(d)
    # Bind this snapshot through the frozen compiler. The model provider
    # supplies the captured changes for this single named revision only.
    import compiler
    compiler.revision = lambda case: info["effective"] if case=="live" else revision(case)
    try:
        root = Path(tempfile.mkdtemp(prefix="live-",dir=WORK))
        info["compiled"] = trial("live",root)
        actual = np.fromfile(root/"live-2/va_results.bin","<f8").reshape(23,22,735)
        net = actual[5,e.read(book/"results.json")["quantities"].index("net_cf"),2]
        assert abs(net-info["rebound"]["net"]) < 1e-6
        info["cpu_net"] = net
    finally:
        compiler.revision = revision
    d.fee_by_amount.formula = revision("amount2")[0]["fee_by_amount"]
    d.phi_glwb_curr = p.phi_glwb_curr
    info["restored"] = query(d)
    assert info["restored"]["net"] == info["base"]["net"]
    t = perf_counter()
    series = [p.net_cf(i) for i in range(p.proj_len())]
    info["monthly_s"] = perf_counter()-t
    t = perf_counter()
    info["bytes"] = len(json.dumps(series))
    info["serialize_s"] = perf_counter()-t
    m.close()
    return info


if __name__ == "__main__":
    WORK.mkdir(exist_ok=True,parents=True)
    print(json.dumps(run_live()))
