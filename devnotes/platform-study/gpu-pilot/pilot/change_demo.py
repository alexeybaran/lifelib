"""Does the relationship style survive? Change one formula as a modeller would (a small monthly charge deducted
from the account value in av_pp), regenerate, rebuild, re-run; time each step; check that the loop form and the
recursive form (both regenerated from the changed formula) still agree, and that the results moved.

    python -m pilot.change_demo [--out DIR] [--compiler gcc|clang|cl]"""
import difflib, json, os, re, shutil, sys, time
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

OLD = "    return (opening + prem_to_av_pp(t) - wd_pp(t)) * (1.0 + credit_rate_mth(t))"
NEW = "    return (opening + prem_to_av_pp(t) - wd_pp(t) - 2.5) * (1.0 + credit_rate_mth(t))"


def block_of(text, cell):
    """The generated block of one Cell: from its formula comment to the next Cell's."""
    m = re.search(r"\n(    /\* def " + cell + r"\(t\):.*?)(?=\n    /\* def |\n    out\[0\])", text, re.S)
    return m.group(1) if m else ""


def run(out, compiler=None, log=print):
    from pilot.build import build_all, LIBEXT
    from pilot.harness import make_book, CpuBackend
    from pilot.core import Inputs, tolerance_check
    os.makedirs(out, exist_ok=True)
    work = os.path.join(out, "changed_model")
    if os.path.exists(work):
        shutil.rmtree(work)
    mdir = os.path.join(work, "model")
    os.makedirs(mdir)
    src_dir = os.path.join(ROOT, "inputs")
    for f in ("refs.json", "data.json", "results.json"):
        shutil.copy(os.path.join(src_dir, f), mdir)
    cfg = json.load(open(os.path.join(ROOT, "model_config.json")))
    cfg["model_dir"] = "model"
    json.dump(cfg, open(os.path.join(work, "model_config.json"), "w"), indent=1)
    res = {"change": {"cell": "av_pp", "before": OLD.strip(), "after": NEW.strip()}}
    # 1. the edit (what the modeller does: one line of one formula)
    t0 = time.perf_counter()
    f = json.load(open(os.path.join(src_dir, "formulas.json")))
    space = cfg["space"]
    assert OLD in f[space]["av_pp"], "av_pp formula not as expected"
    f[space]["av_pp"] = f[space]["av_pp"].replace(OLD, NEW)
    json.dump(f, open(os.path.join(mdir, "formulas.json"), "w"), indent=1)
    res["edit_s"] = time.perf_counter() - t0
    # 2. regenerate and rebuild (original build alongside, for the diff and the comparison)
    b_new = build_all(os.path.join(out, "build_changed"), compiler, which=("loop_cpu", "recursive"),
                      cfg_path=os.path.join(work, "model_config.json"))
    b_old = build_all(os.path.join(out, "build_original"), compiler, which=("loop_cpu", "recursive"))
    res["regenerate_s"] = b_new["generate_s"]
    res["compile_s"] = {k: v["compile_s"] for k, v in b_new["backends"].items()}
    k_old = open(os.path.join(out, "build_original", "generated", "kernel_body.h")).read()
    k_new = open(os.path.join(out, "build_changed", "generated", "kernel_body.h")).read()
    diff = list(difflib.unified_diff(k_old.splitlines(), k_new.splitlines(), "kernel_body.h (before)",
                                     "kernel_body.h (after)", n=1, lineterm=""))
    res["generated_diff_lines"] = sum(1 for d in diff if d[:1] in "+-" and d[:3] not in ("+++", "---"))
    res["generated_diff"] = diff
    res["av_pp_block_after"] = block_of(k_new, "av_pp")
    # 3. re-run the timing book with both forms
    inp = Inputs()
    meta = json.load(open(os.path.join(out, "build_changed", "generated", "schedule.json")))
    book = make_book(inp, meta["book_layout"], "repeated", 11200)
    tots = {}
    for nm in ("loop_cpu", "recursive"):
        be = CpuBackend(os.path.join(out, "build_changed"), nm)
        t0 = time.perf_counter()
        tot, err, _pp, _x = be.run(book, inp.T)
        res[f"rerun_{nm}_s"] = time.perf_counter() - t0
        tots[nm] = tot
    res["loop_vs_recursive_after_change"] = tolerance_check(tots["loop_cpu"], tots["recursive"])
    q = inp.Q.index("av_pp") if "av_pp" in inp.Q else None
    res["moved_vs_original_reference"] = {
        "values_changed": int((tots["loop_cpu"] != inp.ref_timing).sum()), "of": int(inp.ref_timing.size),
        "av_pp_total_month_120_before": float(inp.ref_timing[q, 120]) if q is not None else None,
        "av_pp_total_month_120_after": float(tots["loop_cpu"][q, 120]) if q is not None else None}
    res["edit_to_new_results_s"] = (res["edit_s"] + res["regenerate_s"] + sum(res["compile_s"].values()) +
                                    res["rerun_loop_cpu_s"])
    with open(os.path.join(out, "change_demo.json"), "w") as fh:
        json.dump(res, fh, indent=1)
    with open(os.path.join(out, "change_demo.diff"), "w") as fh:
        fh.write("\n".join(diff) + "\n")
    log(f"change demo: edit {res['edit_s']:.3f} s, regenerate {res['regenerate_s']:.2f} s, compile "
        + ", ".join(f"{k} {v:.2f} s" for k, v in res["compile_s"].items())
        + f", re-run loop {res['rerun_loop_cpu_s']:.2f} s / recursive {res['rerun_recursive_s']:.2f} s; "
          f"generated code: {res['generated_diff_lines']} lines changed; loop vs recursive after the change: "
          f"{res['loop_vs_recursive_after_change']['bit_equal']} of {res['loop_vs_recursive_after_change']['values']} "
          f"bit-equal; {res['moved_vs_original_reference']['values_changed']} totals moved")
    return res


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(ROOT, "results", "change_demo"))
    ap.add_argument("--compiler", default=None)
    a = ap.parse_args()
    r = run(a.out, a.compiler)
    print("\n".join(r["generated_diff"]))
