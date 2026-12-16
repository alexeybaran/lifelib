"""Generate and execute a new typed helper through the entire VA graph."""
from run import *
import compiler

AMOUNT = 19324.641075617797
ID = 2**53


def change(case):
    if not case.startswith("typed"):
        return revision(case)
    cells, refs = revision("amount2")
    old = "fee_by_amount(premiums(t - 2))"
    del cells["fee_by_amount"]
    args = [(ID+1,True), (ID,True), (ID+1,False)]
    calls = [f"levy(premiums(t - 2), {i}, {b})" for i,b in args]
    cells["expenses"] = cells["expenses"].replace(old," + ".join(calls))
    cells["levy"] = f"""def levy(x: float, policy: int, paid: bool) -> float:
    return x * 0.02 if paid and policy == {ID+1} else 0"""
    if case == "typed_narrow":
        cells["levy"] = cells["levy"].replace("x: float", "x: int")
    if case == "typed_return":
        cells["levy"] = cells["levy"].replace("-> float","-> bool")
    if case == "typed_rebind":
        cells["levy"] = cells["levy"].replace("paid: bool","paid: int").replace(
            "paid and", "paid == 1 and").replace(f"== {ID+1}",f"== {ID}")
        cells["expenses"] = cells["expenses"].replace(", True)",", 1)").replace(", False)",", 0)")
    return cells, refs


def run_probe(case):
    root = Path(tempfile.mkdtemp(prefix=case+"-",dir=WORK))
    manifest = trial(case,root)
    model = Model(root,ROOT/"round2/va-inputs",False)
    levy = model.policy(0)["levy"]
    plan = e.read(root/"schedule/va.json")
    key = next(x for x in plan["keyed_functions"] if x["name"]=="levy")
    args = [(AMOUNT,i,int(b) if case=="typed_rebind" else b)
            for i in (ID,ID+1) for b in (True,False)]
    expected = [levy(*a) for a in args]
    assert sum(expected) == AMOUNT * .02
    assert [levy(*a) for a in args] == expected
    assert levy.cache_info().hits == levy.cache_info().misses == 4
    trace = dict(helper=key, arguments=args, values=expected, cache=levy.cache_info()._asdict())
    for precision in ("f64","f32"):
        d = root / precision
        d.mkdir()
        e.run(root,sys.executable,"cpp/gen.py","va",precision,d)
        shutil.copy(root/"cpp/pyrt.h",d)
        lines = ['#include <cstdio>', '#include "model.h"', 'int main(){']
        for x,i,b in args:
            lines.append(f'printf("%.17g\\n", double(kf_levy(nullptr,0,nullptr,0,{x},{i}LL,{str(b).lower()})));')
        (d/"probe.cpp").write_text("\n".join(lines+["}"]))
        e.run(d,"g++","-std=gnu++17","-O1","-ffp-contract=off","probe.cpp","-o","probe")
        observed = list(map(float,e.run(d,"./probe").split()))
        assert np.allclose(expected,observed,rtol=1e-7 if precision=="f32" else 0,atol=0)
        trace[precision] = dict(values=observed,header=e.digest(d/"model.h"),
                                exe=e.digest(d/"probe"),signature=next(
                                    l for l in (d/"model.h").read_text().splitlines() if " kf_levy(" in l))
    return dict(manifest=manifest,trace=trace)


def reject(case):
    root = Path(tempfile.mkdtemp(prefix=case+"-",dir=WORK))
    stage(root,case)
    try:
        e.run(root,sys.executable,"-E","-s","derive.py")
    except RuntimeError as err:
        if "TypeError: levy:1" not in str(err):
            raise
        assert not (root/"schedule").exists()
        return str(err).strip().splitlines()[-1]
    raise AssertionError("invalid signature accepted")


if __name__=="__main__":
    WORK.mkdir(exist_ok=True,parents=True)
    compiler.revision = change
    for case in ["typed","typed_narrow","typed_return","typed_rebind","typed","typed_narrow","typed_return"]:
        result = reject(case) if case in {"typed_narrow","typed_return"} else run_probe(case)
        print(json.dumps(dict(case=case,result=result)),flush=True)
