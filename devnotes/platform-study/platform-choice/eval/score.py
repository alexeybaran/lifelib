"""Rebuild the provisional funding ranges offline. Only final worker receipts count."""

import argparse
import csv
import hashlib
import statistics_p6 as stats
import economics
import json
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
STUDY = HERE.parent
MODES = ("recursive", "cpu")
CATEGORIES = ("compiler", "modelling", "interactive", "performance", "application", "deployment")
DEFAULT = (25, 20, 15, 20, 10, 10)
DIRECTIONS = ("M-forward", "M-reverse")
CHANGES = {
    "direction": DIRECTIONS,
    "upstream": ("V-upstream",),
    "guard": ("V-start",),
    "dormant": ("regression-threshold-2", "regression-threshold-2-alternate"),
    "annual consumer": ("regression-annual-2", "regression-annual-2-alternate"),
}
MODELLING = {
    "annual": ("annual-2", "annual-3", *CHANGES["annual consumer"]),
    "keys": ("quarter-2", "quarter-3", "quarterdoc-2", "quarterdoc-3",
             "credit-2", "credit-3", "credit-4", "distinct-new1-3", "new4-2", "new4-3"),
    "typed": ("override-2", "restore-2", "new3-2", "fractional", "typed-keys", "signature"),
    "withheld1": ("U1",),
    "withheld2": ("U2",),
}
TARGETS = {"cached": (1, .01), "assumption": (3, .1), "helper": (4, 1),
           "lag": (4, 3), "optimized": (3, 30)}
BENCH = {"MYGA recursive W1": 3, "MYGA cpu W1": 4, "MYGA cpu W4": 6,
         "VA cpu W1": 3, "VA cpu W4": 4}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def lines(path):
    for line in path.read_text().splitlines():
        if line.strip():
            yield json.loads(line)


def inventory():
    # Preserve the earlier file boundaries (including transitive exporters).
    paths = {}
    for group in lines(STUDY / "end-to-end-trial/py/inventory.jsonl"):
        if group["group"] != "removed duplicate":
            for name in group["files"]:
                paths["P", STUDY / name] = group["group"]
    for row in lines(STUDY / "native-performance-recovery/evidence/ownership.jsonl"):
        path = STUDY.parents[1] / row["path"]
        if row["language"] in ("cs", "jl") and "fast" not in path.parts:
            paths[row["language"][0].upper(), path] = row["role"]
    for path in sorted(HERE.rglob("*")):
        if path.suffix not in {".cs", ".py", ".jl", ".sh", ".patch"}:
            continue
        top = path.relative_to(HERE).parts[0]
        if "evidence" in path.parts or "bin" in path.parts or "obj" in path.parts:
            continue
        route = {"p": "P", "cs": "C", "jl": "J"}.get(top, "shared")
        paths[route, path] = "evaluation/orchestration" if route == "shared" else "candidate adapter"
    for (route, path), role in paths.items():
        marker = "//" if path.suffix in {".cs", ".h", ".cpp", ".cuh"} else "#"
        code = path.read_text().splitlines()
        count = sum(bool(s.strip()) and not s.lstrip().startswith(marker) for s in code)
        yield dict(route=route, file=path.relative_to(STUDY), role=role, physical=len(code),
                   excluding_blank_and_line_comments=count, reachable="unverified", sha256=digest(path))


def index(rows):
    results = {}
    for row in rows:
        key = (row["route"], row["case"], row["mode"])
        if key in results:
            raise ValueError(f"duplicate receipt {key}")
        results[key] = row
    return results


def family(results, route, cases, modes=MODES):
    rows = [results.get((route, case, mode), {}) for case in cases for mode in modes]
    statuses = {row.get("status", "missing") for row in rows}
    if "unsafe" in statuses or "refused" in statuses:
        return "unsupported"
    if statuses == {"pass"}:
        return "verified"
    # A launcher failure alone does not demonstrate a missing feature.
    return "unverified"


def gates(results, route, evidence=None):
    unsafe = any(r == route and row["status"] == "unsafe" for (r, _, _), row in results.items())
    va = family(results, route, ("amount2-2", "V-upstream", "V-start"), ("recursive",))
    myga = family(results, route, ("myga-base", "myga-transfer", *DIRECTIONS))
    order = "failed capability" if myga == "unsupported" else "unverified"
    if evidence and myga == "verified":
        file = evidence / f"{route.lower()}-isolated.jsonl"
        checks = {(r["case"],r["mode"]):r for r in lines(file) if "case" in r} if file.exists() else {}
        def matched(case, mode):
            row = checks.get((case,mode), {})
            observed = row.get("hashes", {})
            original = results[route,case,mode]
            return all(observed.get("report/"+k+".bin" if route=="P" else k)==v
                       for k,v in original["hashes"].items()) and (mode!="cpu" or
                       ("artifacts/model.h" in observed if route=="P" else bool(original.get("audit"))))
        if (all(matched(c,m) for m in MODES for c in ("myga-base","myga-transfer",*DIRECTIONS))
                and all("cycle" in results.get((route,"M-cycle",m),{}).get("reason","").lower()
                        and results[route,"M-cycle",m]["status"]=="refused" for m in MODES)):
            order = "pass"
    editable = "failed capability" if va == "unsupported" else "unverified"
    if evidence and va=="verified" and myga=="verified":
        session=evidence/("p-interactive.jsonl" if route=="P" else f"session-{route.lower()}.jsonl")
        trace=list(lines(session)) if session.exists() else []
        if (len(trace)==57 and len({r.get("session") for r in trace if r.get("session")})==2
                and trace[4]["revision"]!=trace[0]["revision"]==trace[5]["revision"]
                and trace[6].get("checked")==16905 and trace[7]["revision"]==trace[0]["revision"]
                and trace[-4].get("error") and "net" not in trace[-4]
                and trace[-5]["net"]==trace[-3]["net"]
                and trace[-1]["revision"]==trace[0]["revision"]
                and len({r["revision"] for r in trace if r["op"]=="lag"})>=15):
            editable="pass"
    return dict(Q1="unsafe" if unsafe else "unverified",
                Q2=editable,
                Q3=order,
                Q4="unverified")


def ratio(maximum, reference, observed):
    if reference <= 0 or observed <= 0:
        raise ValueError("nonpositive measurement")
    return maximum * min(1., reference / observed)


def extras(folder, route):
    """Credit only the operations checked by the client and package scripts."""
    session = folder / ("p-interactive.jsonl" if route == "P" else f"session-{route.lower()}.jsonl")
    package = folder / f"{route.lower()}-package.jsonl"
    earned = {}
    app = folder / "application.jsonl"
    if app.exists() and any(row.get("route") == route and row.get("status") == "pass"
                            for row in lines(app)):
        earned["import"] = (2, app)
        earned["group"] = (2, app)
    if session.exists():
        good = [row for row in lines(session) if row.get("error") is None
                and row.get("id") == 6 and row.get("revision") and row.get("session")]
        portfolios = [r for r in good if r["op"] == "portfolio" and
                      r.get("checked") == 16905 and r.get("digest")]
        queries = [r for r in good if r["op"] == "query" and r["count"] == 1000]
        if queries:
            earned["client"] = (2, session)
        if portfolios and queries and any(r["op"] == "series" for r in good):
            earned["dashboard"] = (2, session)
        if any(r["op"]=="trace" and r.get("premium")==100000 and r.get("fee")==2000 for r in good):
            earned["trace"] = (1, session)
        if any(r["op"] == "trace" and r.get("sources") and r.get("premium") == 100000
               and r.get("fee") == 2000 for r in good):
            earned["trace"] = (2, session)
    if package.exists():
        rows = list(lines(package))
        checks = [r for r in rows if "book" in r]
        if ([r["book"] for r in checks] == ["shipped", "reversed"] and rows[0].get("manifest")
                and all(r["status"] == "pass" if isinstance(r["status"], str)
                        else r["status"].get("ok") for r in checks)):
            earned["package"] = (2, package)
            isolated = all(r.get("isolated") or r.get("network") == "unshared"
                           or (route == "J" and "--unshare-net" in (HERE/"jl/package.py").read_text()) for r in checks)
            earned["offline"] = (2 if isolated else 1, package)
            earned["runtime"] = (1, package)
    return earned


def rubric(results, route, version, additional=None):
    def item(category, scope, maximum=2, cases=(), modes=MODES, target=None):
        status = family(results, route, cases, modes) if cases else "unverified"
        awarded = maximum if status == "verified" else 0
        source = " ".join(f"{case}/{mode}" for case in cases for mode in modes)
        upper = 0 if status == "unsupported" else maximum
        if category == "compiler" and ((route == "P" and scope in ("annual consumer", "dormant"))
                                       or (route == "J" and scope == "direction")):
            upper = min(1, upper)
            awarded = min(upper, awarded)
            if status == "verified":
                status = "repaired"
                if scope == "annual consumer":
                    awarded = 0  # second independent variation remains open
        if additional and scope in additional:
            awarded, receipt = additional[scope]
            source = f"{receipt.name}@{digest(receipt)}"
            status = "partial" if awarded < maximum else "verified"
            upper = awarded
        return dict(route=route, category=category, scope=scope, status=status,
                    numerator="" if status == "unverified" else awarded, denominator=maximum,
                    target_seconds=target, points=awarded if status != "unverified" else "",
                    low=awarded, high=upper,
                    source=source, version=version)

    for name in ("names", "types", "conversions", "operators", "control flow"):
        yield item("compiler", name)
    for name, cases in CHANGES.items():
        yield item("compiler", name, cases=cases)
    yield item("compiler", "size", 5)
    for name, cases in MODELLING.items():
        for mode in MODES:
            yield item("modelling", name + " " + mode, cases=cases, modes=(mode,))
    for name, (maximum, target) in TARGETS.items():
        yield item("interactive", name, maximum, target=target)
    for name, maximum in BENCH.items():
        entry = item("performance", name, maximum)
        if name.startswith("VA ") and family(results,route,("amount2-2",),("cpu",))=="unsupported":
            entry.update(status="unsupported",source="amount2-2/cpu",numerator=0,points=0,high=0)
        yield entry
    for name in ("import", "group", "dashboard", "client", "trace"):
        yield item("application", name)
    for name in ("package", "offline", "runtime", "restore", "install"):
        yield item("deployment", name)


def weighted(values, weights):
    if sum(weights) != 100:
        raise ValueError("invalid scenario weights")
    return sum(v * w / cap for v, w, cap in zip(values, weights, DEFAULT, strict=True))


def sensitivities(rows, weights, gate):
    for scenario, vector in weights.items():
        for omitted in ("none", "size", "withheld"):
            selected = [r for r in rows if not r["scope"].startswith(omitted)]
            bounds = {}
            for bound in ("low", "high"):
                values = [sum(r[bound] for r in selected if r["category"] == c) for c in CATEGORIES]
                bounds[bound] = weighted(values, vector)
            yield dict(route=rows[0]["route"], scenario=scenario, omitted=omitted,
                       **bounds, **gate, version=rows[0]["version"])


def write(name, rows):
    rows = list(rows)
    with (HERE / name).open("w", newline="") as out:
        writer = csv.DictWriter(out, fieldnames=rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def measured(rows, observations, folder, percentile="median"):
    for row in rows:
        key = (row["route"],row["scope"])
        if key not in observations:
            continue
        entry = observations[key]
        maximum = row["denominator"]
        if row["category"]=="interactive":
            target = row["target_seconds"]
            cost = entry[percentile]
            row.update(status="screen",numerator=target,observed=cost,
                       points=ratio(maximum,target,cost),
                       low=ratio(maximum,target,entry["high"]),high=ratio(maximum,target,entry["low"]),
                       source="latency.jsonl@"+digest(folder/"latency.jsonl"))
        elif row["category"]=="performance":
            row.update(status="screen",numerator=entry["median"]*entry["fraction"],
                       observed=entry["median"],points=maximum*entry["fraction"],
                       low=maximum*entry["low"],high=maximum*entry["high"],
                       source="blocks.jsonl@"+digest(folder/"blocks.jsonl"))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--evidence",type=Path,default=HERE/"evidence")
    parser.add_argument("--out",type=Path,default=HERE)
    args = parser.parse_args()
    args.out.mkdir(exist_ok=True,parents=True)
    weights = json.loads((HERE / "freeze.json").read_text())["weights"]
    ledger = args.evidence / "runs.jsonl"
    results = index(lines(ledger))
    alternate = ledger.parent / "alternate.jsonl"
    if alternate.is_file():
        separate = index(lines(alternate))
        for key,row in separate.items():
            r,c,m = key
            if c.endswith("-alternate"):
                primary = (r,c.removesuffix("-alternate"),m)
                standard = results[primary]
                if standard["status"]=="pass":
                    if (separate[primary]["hashes"]!=standard["hashes"]
                            or row["artifact"]!=separate[primary]["artifact"]
                            or row["revision"]!=standard["artifacts"]["revision.jl"]):
                        raise ValueError("unmatched changed-book executable")
                    results[key]=row
    economics.write(ledger.parent,args.out)
    observations = stats.sessions(ledger.parent)+stats.blocks(ledger.parent)
    (args.out/"measurements.json").write_text(json.dumps(observations,indent=2)+"\n")
    lookup = {(r["route"],r["kind"]):r for r in observations}
    scores, sensitivity, tail = [], [], []
    for route in "PCJ":
        rows = list(rubric(results, route, digest(ledger), extras(ledger.parent, route)))
        for row in rows:
            row["observed"] = None
        measured(rows,lookup,ledger.parent)
        scores.extend(rows)
        alternative = [r.copy() for r in rows]
        measured(alternative,lookup,ledger.parent,"p95")
        for r in alternative:
            if r["category"]=="interactive" and r["status"]=="screen":
                r["low"]=r["high"]=r["points"]
        tail.extend(sensitivities(alternative, weights, gates(results,route,ledger.parent)))
        sensitivity.extend(sensitivities(rows, weights, gates(results, route, ledger.parent)))
    write(args.out.resolve()/"ownership.csv", inventory())
    write(args.out.resolve()/"score.csv", scores)
    write(args.out.resolve()/"sensitivity.csv", sensitivity)
    write(args.out.resolve()/"p95.csv", tail)
    for row in sensitivity:
        if row["omitted"] == "none":
            print(f"{row['scenario']} {row['route']} {row['low']:.1f}–{row['high']:.1f} (incomplete)")


if __name__ == "__main__":
    main()
