"""Development only. Rebuild the Julia engine in private trees for paired ablations."""
import argparse
import difflib
import fcntl
import os
from pathlib import Path
import shutil
import tempfile
import textwrap
from unittest.mock import patch

import campaign
import ledger
import nativebench
import performance
import trial
from incumbent import change, controls, STUDY

HERE = Path(__file__).resolve().parent
ENGINE = Path("native-performance-recovery/jl")
VARIANTS = ("stock", "handlers", "sum", "both")
CASES = tuple(dict.fromkeys(x["case"] for x in campaign.manifest.timing))


def fragment(name):
    return (HERE / f"j_experiment_{name}.jl").read_text()


def specialize(engine, mode, variant):
    if mode not in ("recursive", "cpu") or variant not in VARIANTS:
        raise ValueError((mode, variant))
    main, cells, loop = (engine / f"{n}.jl" for n in ("main", "NativeCells", "loop"))
    if variant in ("handlers", "both"):
        if mode == "recursive":
            anchor = "function emit_cells(definitions, helpers, refs)"
            change(cells, anchor, fragment("cache") + "\n" + anchor)
            change(main, "        code = make_report(m, continuous, discrete)", """        NativeCells.reject_capture(Meta.parseall(source))
        NativeCells.reject_capture(Meta.parseall(edits))
        code = make_report(m, continuous, discrete)""")
            change(main, "0, m.SCALAR_COUNTS, m.INDEXED_COUNTS, months)",
                   "0, m.SCALAR_COUNTS, m.INDEXED_COUNTS, months; counters=NativeCells.BatchScope())")
            text = main.read_text()
            start = text.index("            ids[i] = point_id(p)")
            end = text.index("            return nothing", start)
            protected = text[start:end]
            change(main, protected, "            try\n" + textwrap.indent(protected, "    ") + """            catch
                NativeCells.reset!(p, row)
                rethrow()
            end
""")
        else:
            text = loop.read_text()
            start = text.index("@inline function write_step!")
            end = text.index("function copy_step!", start)
            change(loop, text[start:end], fragment("tick") + "\n")
            change(loop, "    steps = Expr[]", "    steps = Expr[]\n    forward, recover = Expr[], Expr[]")
            text = loop.read_text()
            start = text.index("        push!(steps, quote\n            t = tick - $delay")
            end = text.index("    for (node,(field,column))", start)
            change(loop, text[start:end], """        emit_guarded!(forward, recover, id, name, slot, delay, tail, stores, activation)
        length(forward) == 16 && emit_group!(steps, forward, recover)
    end
    emit_group!(steps, forward, recover)
""")
            change(loop, "    Core.eval(m, :(const write_step! = $write_step!))",
                   "    Core.eval(m, :(const write_step! = $write_step!))\n"
                   "    Core.eval(m, :(const reject_step! = $reject_step!))")
    if variant in ("sum", "both"):
        anchor = "function cyclic!(f, workers, months, q, n, policies)"
        change(main, anchor, fragment("sum") + "\n" + anchor)
        change(main, "        values = zeros(months, q, 1)", "        values = WorkerTotals(partials, worker)")
        change(main, "            fill!(values, 0.0)\n", "")
        change(main, "            @views partials[:, :, worker] .+= values[:, :, 1]\n", "")


def stage(root, mode, variant):
    study = root / "study"
    engine = study / ENGINE
    shutil.copytree(STUDY / ENGINE, engine, ignore=shutil.ignore_patterns("evidence"))
    for name in ("native-study", "round2", "verified"):
        (study / name).symlink_to(STUDY / name, target_is_directory=True)
    for name in ("platform-choice/jl/stage.sh", "platform-choice/poc7/canonical.jl"):
        (study / name).parent.mkdir(parents=True, exist_ok=True)
        (study / name).symlink_to(STUDY / name)
    specialize(engine, mode, variant)
    delta, files = [], {}
    for name in ("NativeCells.jl", "loop.jl", "main.jl"):
        old, new = STUDY / ENGINE / name, engine / name
        before, after = old.read_text(), new.read_text()
        delta.extend(difflib.unified_diff(before.splitlines(True), after.splitlines(True),
                                          "a/" + name, "b/" + name))
        files[name] = dict(before=controls.digest(old), after=controls.digest(new),
                           lines_before=len(ledger.code_lines(before, "jl")),
                           lines_after=len(ledger.code_lines(after, "jl")))
    (root / "changes.patch").write_text("".join(delta))
    return files


def prepare(root, case, mode, variant):
    files = stage(root, mode, variant)
    # Only the stage script's source path changes. Native verification and
    # timing still run through the same portfolio driver as the primary grid.
    with patch.object(nativebench, "STUDY", root / "study"):
        receipt = nativebench.julia(root, case, mode, 1)
    work = root / "portfolio" / case / "J" / mode
    folder = root / "full"
    revision = root / "screen/J" / case / mode / "artifacts/revision.jl"
    env = dict(os.environ, POC5_JULIA_ARTIFACTS=str(folder / "artifacts"),
               POC5_JULIA_SCRATCH=str(work), POC5_JULIA_EDIT=str(revision))
    for k in ("P7_BOOK", "P7_REUSE", "POC5_JULIA_ASSUME"):
        env.pop(k, None)
    label = "ulsg-base" if case == "S-fee" else case
    cmd = ["bash", work / "tree" / ENGINE / "replay.sh", "verify", label, mode, folder / "report"]
    stamp = controls.invoke(cmd, folder, env=env, timeout=600)
    full = trial.screen.check.validate(folder / "report", case, gold=root / "gold")
    if (folder / "artifacts/revision.jl").read_bytes() != revision.read_bytes():
        raise ValueError("wrong full-report revision")
    if mode == "cpu":
        full["audit"] = trial.screen.verify.demand_poison(
            "jl", folder / "artifacts", folder / "stdout.log", full, trial.screen.check)
    return dict(files=files, full=full, portfolio=receipt, stamp=stamp,
                revision=controls.digest(revision),
                full_artifact=(folder / "artifacts/artifact.sha256").read_text().strip())


def experiment(run, out, case, mode, variant, workers, blocks):
    row, = [x for x in campaign.manifest.timing if (x["route"], x["case"], x["mode"], x["workers"])
            == ("J", case, mode, workers)]
    if workers > campaign.capacity()["available"]:
        raise ValueError("insufficient CPU capacity")
    campaign.gate(run, row)
    journal = out / "attempts.jsonl"
    verified = {}
    alternatives = ("stock", variant)
    for name in alternatives:
        path = out / name
        path.mkdir()
        for src in ("gold", "screen"):
            (path / src).symlink_to(run / src, target_is_directory=True)
        data = prepare(path, case, mode, name)
        controls.append(journal, dict(phase="prepare", variant=name, result=data))
        verified[name] = data
    a, b = map(verified.get, alternatives)
    if (a["revision"] != b["revision"] or a["full"]["hashes"] != b["full"]["hashes"]
            or a["portfolio"]["checked"] != b["portfolio"]["checked"]
            or a["portfolio"]["artifact"] == b["portfolio"]["artifact"]):
        raise ValueError("variant changed a report or did not change the worker")
    ratios = []
    common = None
    for i in range(blocks):
        pair = {}
        order = alternatives if i % 2 == 0 else alternatives[::-1]
        for name in order:
            result = nativebench.julia(out / name, case, mode, workers, row["policies"])
            seconds = performance.passes(result)
            controls.append(journal, dict(phase="development", block=i, variant=name, result=result))
            if common is None:
                common = result["verified_output"]
            if result["verified_output"] != common:
                raise ValueError("different cyclic totals across variants")
            pair[name] = float(seconds.min())
        ratios.append(pair["stock"] / pair[variant])
    if ratios:
        controls.append(journal, dict(phase="summary", ratios=ratios,
                                      interval=performance.interval(ratios), qualified=False))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", choices=CASES, default="myga-base")
    parser.add_argument("--mode", choices=("recursive", "cpu"), required=True)
    parser.add_argument("--variant", choices=VARIANTS[1:], default="handlers")
    parser.add_argument("--workers", type=int, choices=(1, 4), default=1)
    parser.add_argument("--blocks", type=int, choices=(0, 2, 4, 6), default=0)
    args = parser.parse_args()
    run = Path(os.environ["RUN"]).resolve()
    with Path("/tmp/lifelib-poc7-benchmark.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        out = Path(tempfile.mkdtemp(prefix="j-experiment-", dir=run))
        print(out, flush=True)
        journal = out / "attempts.jsonl"
        controls.append(journal, dict(phase="plan", host=campaign.capacity(), **vars(args)))
        try:
            experiment(run, out, **vars(args))
        except Exception as exc:
            controls.append(journal, dict(phase="failed", error=str(exc)))
            raise


if __name__ == "__main__":
    main()
