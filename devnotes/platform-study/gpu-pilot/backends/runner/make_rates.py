"""Build backends/runner/rates.json: the seed rates the runner predicts command times from, until it has measured its
own on the machine (a measured rate replaces the seed at once).

    python3 backends/runner/make_rates.py AGGREGATE_JSON [DRY_RUN_DIR] [WINDOWS_RESULTS_JSON]

Sources (laptop core assumed = cloud core):
  recursive  the 8-machine medians of the toolkit's benchmark kit, ref 8b846804 (lifelib branch
             claude/lifelib-asset-alm-library-s3l80l, devnotes/platform-study/round2/benchmark-8machines/
             aggregate.json): warm_run_s per policy on 1 worker; process_s minus its four passes = start-up;
             clean_build_s, rebuild_after_touch_s, edit_to_verified_s per platform and model;
  loop       the cloud dry run of the back ends (results/backends/dry-run-quick/<platform>/journal.jsonl): best_s
             per policy on 1 worker (timing book, twins1050), each command's start-up, data-prep and loop-build
             times, gpu-check-cpu wall times (DV01 at 25 bp stands in for 1 bp: the same code and work);
  gpu        the first laptop GPU run (gpu/results-windows/results.json, reference routes a and b): kernel seconds per
             policy at 100,000 (geometric mean of the two routes), compile; DV01 (no GPU run yet): 39 x MYGA's
             per-policy rate (39 valuation items of up to MYGA's months each).
  8 workers  1-worker rate / 5.8: the laptop's own 8-worker speed-up in that run (loop 5.8, recursive 5.7).
"""
import json, math, os, statistics, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
SPEEDUP8 = 5.8
KIT_MODEL = {"myga": "myga", "unseen": "ulsg", "va": "va", "dv01": "dv01", "asset": "asset"}
KIT_BOOK_N = {"timing11200": 11200, "timing9000": 9000, "timing6647": 6647, "twins1050": 1050}


def main():
    agg = json.load(open(sys.argv[1]))
    dry = sys.argv[2] if len(sys.argv) > 2 else os.path.join(ROOT, "results", "backends", "dry-run-quick")
    win = sys.argv[3] if len(sys.argv) > 3 else os.path.join(ROOT, "gpu", "results-windows", "results.json")
    R = {"speedup8": SPEEDUP8, "recursive": {}, "recursive_build": {}, "loop": {}, "loop_build": {}, "gpu": {},
         "check_cpu": {},
         "notes": __doc__.split("\n\n", 2)[2].strip()}
    # recursive
    runs = {}
    for x in agg["rows"]:
        if x.get("entry", "main") != "main":
            continue
        if x["kind"] == "run":
            runs.setdefault((x["platform"], x["case"], x["book"], x["workers"]), {})[x["metric"]] = x["value_median"]
        elif x["kind"] == "build" and x["metric"] in ("clean_build_s", "rebuild_after_touch_s", "edit_to_verified_s",
                                                         "prep_s"):
            R["recursive_build"].setdefault(x["platform"], {}).setdefault(KIT_MODEL[x["case"]], {})[x["metric"]] = \
                round(x["value_median"], 3)
    for (p, case, book, w), v in runs.items():
        m = KIT_MODEL[case]
        if case == "asset":
            R["recursive"].setdefault(p, {})["asset"] = {"process_s": round(v["process_s"], 3)}
            continue
        if book not in KIT_BOOK_N or w != 1:
            continue
        n = KIT_BOOK_N[book]
        start = max(0.0, v["process_s"] - v["first_run_s"] - 3 * v["warm_run_s"])
        R["recursive"].setdefault(p, {})[m] = {"s_per_policy_1w": v["warm_run_s"] / n,
                                               "first_over_warm": v["first_run_s"] / v["warm_run_s"],
                                               "startup_s": round(start, 3)}
    # loop (cloud dry run)
    for p in sorted(os.listdir(dry)):
        j = os.path.join(dry, p, "journal.jsonl")
        if not os.path.isfile(j):
            continue
        for ln in open(j):
            r = json.loads(ln)
            k = json.loads(r["_key"])
            if not r.get("ok"):
                continue
            m = "dv01" if k[2] == "dv01_25bp" else k[2]
            w = float(r.get("wall_s") or 0)
            if k[1] == "data-prep":
                R["loop_build"].setdefault(p, {}).setdefault(m, {})["data_prep_s"] = round(w, 3)
            elif k[1] == "gpu-check-cpu":
                R.setdefault("check_cpu", {}).setdefault(p, {}).setdefault(m, {})[k[3]] = round(w, 3)
            elif k[1] == "loop-build":
                R["loop_build"].setdefault(p, {}).setdefault(m, {})[f"loop_build_{k[3]}_s"] = round(w, 3)
            elif k[1] == "loop-run" and k[3] in ("timing", "twins1050") and int(k[4]) == 1:
                n = {"myga": 11200, "ulsg": 9000, "va": 6647, "dv01": 1050}[m]
                best = float(r.get("best_s") or 0)
                nr = len(r.get("runs_s") or [best]) + 1
                R["loop"].setdefault(p, {}).setdefault(m, {})[k[5]] = {
                    "s_per_policy_1w": best / n, "startup_s": round(max(0.0, w - nr * best), 3)}
    # gpu (laptop, reference routes)
    wr = json.load(open(win))
    g = {}
    for c in wr["cases"]:
        if c.get("route") in ("gpu_a_cupy", "gpu_b_ilgpu") and c.get("size") == 100000 and c.get("best_s"):
            g.setdefault((c["model"], c["precision"]), []).append((c["best_s"] / 100000, c.get("compile_s") or 0))
    for (m, prec), v in g.items():
        rate = math.exp(statistics.mean(math.log(x[0]) for x in v))
        R["gpu"].setdefault(m, {})["f64" if prec == "float64" else "f32"] = {
            "s_per_policy": rate, "compile_s": round(max(x[1] for x in v), 3)}
    for prec in ("f64", "f32"):
        R["gpu"].setdefault("dv01", {})[prec] = {"s_per_policy": 39 * R["gpu"]["myga"][prec]["s_per_policy"],
                                                 "compile_s": R["gpu"]["myga"][prec]["compile_s"]}
    out = os.path.join(HERE, "rates.json")
    json.dump(R, open(out, "w"), indent=1, sort_keys=True)
    print(out, {k: len(v) for k, v in R.items() if isinstance(v, dict)})


if __name__ == "__main__":
    main()
