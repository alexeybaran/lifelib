"""The Direct route's phases, timed per kind of step, for one compiled DV01 build: what pooled_report does for each
policy (create the Valuation item, liability_pv, the cash-flow reads, delete; the twelve shocked items; delete Actual),
with the time of each step summed over the book; then the memory one Valuation item holds (tracemalloc) and the items
created.   phases.py PACKAGE BUILD BOOK [ROUNDS]"""
import importlib, sys, time, tracemalloc, gc, json
pkg, build, book = sys.argv[1:4]; rounds = int(sys.argv[4]) if len(sys.argv) > 4 else 1
sys.setrecursionlimit(20_000)
base = "lifelib.libraries.uslib.products.fixed_deferred_annuity." + pkg
compiled = importlib.import_module(base + ".compiled"); report = importlib.import_module(base + ".report")
t0 = time.perf_counter(); model = compiled.load(build, book); t_load = time.perf_counter() - t0
valuation, actual = model.Valuation, model.Actual
ids_cell = getattr(valuation, "point_ids", None) or getattr(valuation, "point_indices")
ids = list(ids_cell()); keys = range(len(model.Data.shock_key_months())); months = report.closes(2)
pc = time.perf_counter
for r in range(rounds):
    T = dict(create=0.0, pv=0.0, cf=0.0, delete=0.0, shock_create=0.0, shock_pv=0.0, shock_delete=0.0, actual_delete=0.0)
    items = 0; start = pc()
    for i in ids:
        for s in (1,):
            for m in months:
                a = pc(); v = valuation[m, i, s, -1]; b = pc(); pv = v.liability_pv(); c = pc()
                cf = [v.cashflow_at_offset(k) for k in valuation.projection_months(m)]; d = pc()
                del v, valuation[m, i, s, -1]; e = pc()
                T["create"] += b - a; T["pv"] += c - b; T["cf"] += d - c; T["delete"] += e - d; items += 1
                for key in keys:
                    a = pc(); v = valuation[m, i, s, key]; b = pc(); v.liability_pv(); c = pc(); del v, valuation[m, i, s, key]; d = pc()
                    T["shock_create"] += b - a; T["shock_pv"] += c - b; T["shock_delete"] += d - c; items += 1
            a = pc(); del actual[i, s]; T["actual_delete"] += pc() - a
    total = pc() - start
    print(json.dumps({"pkg": pkg, "round": r, "load_s": round(t_load, 3), "total_s": round(total, 3), "valuation_items": items,
                      "policies": len(ids), **{k: round(v, 3) for k, v in T.items()}}))
# memory one Valuation item holds, after its liability_pv, on one policy (base curve, close 0)
i = ids[0]; gc.collect(); tracemalloc.start(); s0 = tracemalloc.take_snapshot()
v = valuation[0, i, 1, -1]; v.liability_pv(); gc.collect(); s1 = tracemalloc.take_snapshot()
held = sum(x.size_diff for x in s1.compare_to(s0, "filename")); del v, valuation[0, i, 1, -1]
w = valuation[0, i, 1, 3]; w.liability_pv(); gc.collect(); s2 = tracemalloc.take_snapshot()
held2 = sum(x.size_diff for x in s2.compare_to(s1, "filename")); del w, valuation[0, i, 1, 3]; del actual[i, 1]
tracemalloc.stop()
print(json.dumps({"pkg": pkg, "bytes_first_item_with_actual": held, "bytes_shocked_item": held2}))
