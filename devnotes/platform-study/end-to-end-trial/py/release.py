"""Fresh release builds of the full products. Check before making a link."""
from run import *

TARGETS = {"base": "va", "amount2":"amount2", "myga-base":"myga",
           "myga-transfer":"transfer","ulsg-base":"ulsg"}


def release(case):
    start = perf_counter()
    WORK.mkdir(exist_ok=True,parents=True)
    root = Path(tempfile.mkdtemp(prefix="release-"+case+"-",dir=WORK))
    print("building", case, root, file=sys.stderr, flush=True)
    model, cfg, book, schema, cells = stage(root,case)
    if case == "base":
        s = e.read(root / "results.json")
        for k in lower.EXTRA:
            s["quantities"].remove(k)
            del s["calls"][k]
            schema["quantities"].remove(k)
            del schema["calls"][k]
        save(root/"results.json",s)
    e.RULES["compiler_flags"] = ""
    digest = e.fingerprint(root)
    result = e.build(root,model)
    built = perf_counter()
    dest = root/"test"
    dest.mkdir()
    folder = root/"cpp/build"/model
    binary = folder/"f64/bin/pilot"
    worker = json.loads(e.run(root, binary,"loop-run","shipped","1",dest,
                              PILOT_DATA=str(book),PILOT_REPS="1"))
    if not worker["ok"] or worker["errors"]["flags"] or worker["precision"]!="f64":
        raise RuntimeError(worker)
    expected, _ = recursive(root, book, schema, model, cells)
    files = [cfg["checker"]["shipped_out"], "discrete_shipped.bin", "policy.bin"]
    actual = [np.fromfile(dest/name,a.dtype).reshape(a.shape) for name,a in zip(files,expected)]
    bad = [int(errors(expected[0],actual[0]).sum()),
           *(int(np.count_nonzero(a!=b)) for a,b in zip(expected[1:],actual[1:]))]
    if any(bad):
        raise ValueError(bad)
    link = BASE/"release"/TARGETS[case]
    link.parent.mkdir(exist_ok=True)
    if link.is_symlink():
        link.unlink()
    link.symlink_to(folder)
    return dict(case=case, stage=str(root), binary=e.digest(binary), bytes=binary.stat().st_size,
                source=e.digest(root/"formulas.json"), compiler=digest, model=model,
                schema=e.digest(root/"results.json"), plan_hash=e.digest(root/f"schedule/{model}.json"),
                header=e.digest(binary.parent/"model.h"), cuda=e.digest(binary.parent/"kernel.cu"),
                columns=schema["quantities"], outputs={name:e.digest(dest/name) for name in files},
                worker=worker, mismatch=bad, build_wall=built-start,
                total=perf_counter()-start, **result)


if __name__=="__main__":
    failed = False
    for case in sys.argv[1:] or TARGETS:
        try:
            print(json.dumps(release(case)),flush=True)
        except Exception:
            failed = True
            print(json.dumps(dict(case=case,failure=traceback.format_exc())),flush=True)
            traceback.print_exc()
    sys.exit(failed)
