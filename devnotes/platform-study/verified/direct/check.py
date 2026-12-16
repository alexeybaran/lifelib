"""Test direct transition against trusted pinned raw Python formulas and shipped outputs."""
import gc
import json
import sys
import time
from functools import cache
from pathlib import Path
import numpy as np
from direct import Account, Events, step, prices, total

BOOK = Path(__file__).resolve().parents[2] / "round2/va-inputs"


def load(name):
    return json.loads((BOOK / (name + ".json")).read_text())


def policies():
    class Data:
        pass

    data = Data()
    for k, spec in load("data").items():
        if spec["kind"] == "scalar":
            value = spec["value"]
        else:
            raw = np.fromfile(BOOK / "data" / (k + ".bin"), dtype=spec["dtype"])
            value = raw.reshape(spec["shape"], order="F")
        setattr(data, k, (lambda v=value: v) if spec["access"] == "call" else value)
    refs = {k: (float.fromhex(v["value"]) if v["kind"] == "float" else v["value"])
            for k, v in load("refs")["refs"].items()}
    cells = [compile(src, k, "exec") for k, src in load("formulas")["Projection"].items()]
    for idx in range(23):
        ns = dict(refs, data=data, idx=idx)
        for code in cells:
            exec(code, ns)
            ns[code.co_filename] = cache(ns[code.co_filename])
        yield ns
        gc.collect()


def check_va():
    meta = load("results")
    book = np.fromfile(BOOK / "results_shipped.bin", dtype="<f8").reshape(23, 20, 735)
    av, sa1 = (meta["quantities"].index(k) for k in ("av_pp", "sa_pp_1"))
    months = depleted = elapsed = 0
    for ns in policies():
        row = ns["idx"]
        funds = range(ns["subaccount_count"]())
        ids = tuple(map(ns["subaccount_id"], funds))
        initial = tuple(map(ns["sa_pp_init"], ids))
        weights = tuple(map(ns["alloc"], ids))
        threshold = ns["av_depletion_threshold"]
        account = Account(initial, ns["duration_mth_init"]() > 0 and total(initial) <= threshold)
        for t in range(ns["proj_len"]()):
            if t == ns["t_entry"]():
                account = Account(initial, ns["duration_mth_init"]() > 0 and total(initial) <= threshold)
            event = None
            if ns["is_active"](t):
                event = Events(ns["prem_to_av_pp"](t), weights, ns["wd_pp_due"](t),
                               tuple(ns["unit_growth"](t, i) for i in ids), ns["charge_pp_due"](t))
            start = time.perf_counter_ns()
            account = step(account, event, threshold)
            elapsed += time.perf_counter_ns() - start
            expected = Account(tuple(ns["sa_pp"](t, i) for i in ids), ns["depleted_flag"](t))
            if (account != expected or total(account.funds) != book[row, av, t]
                    or account.funds[ids.index(1)] != book[row, sa1, t]):
                raise AssertionError((row, t, expected, account))
            depleted += int(account.depleted)
            months += 1
    return dict(policies=23, months=months, depleted=depleted, step_ns=elapsed)


def probes():
    opening = Account(tuple(range(1, 11)), False)
    weights = (0.1,) * 10
    for due, fee, expected in [(0, 0, 65), (65, 0, 0), (0, 70, 0)]:
        event = Events(10, weights, due, (1.0,) * 10, fee)
        result = step(opening, event, 0.005)
        if total(result.funds) != expected or result.depleted != (expected == 0):
            raise AssertionError(result)
    cf = [[1., 101.], [3., 103.], [0., 100.]]
    df = [[0.97, 0.93], [0.96, 0.90]]
    scalar = [[sum(x*y for x, y in zip(c, d)) for c in cf] for d in df]
    np.testing.assert_allclose(prices(cf, df), scalar, rtol=1e-10, atol=1e-6)


if __name__ == "__main__":
    sys.setrecursionlimit(20000)
    probes()
    print(json.dumps(dict(status="PASS", synthetic_positions=10, asset_prices=6, **check_va())))
