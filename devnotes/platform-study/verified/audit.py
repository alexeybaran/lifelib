"""Reconcile archived cross-worker receipts with the new-plan full replay."""

import json
from experiment import HERE, read, require


def rows(name):
    return [json.loads(line) for line in (HERE/name).read_text().splitlines()]


def audit():
    cpp = read(HERE/"evidence/full/va-lag2.json")
    plan = cpp["schedule_sha256"]
    expected = cpp["runs"][0]["hashes"]
    output,discrete = expected["va_results.bin"], expected["discrete_shipped.bin"]
    for folder in ("full","review","smoke"):
        run = read(HERE/f"evidence/{folder}/va-lag2.json")
        require(run["schedule_sha256"]==plan, folder)
        require(run["checks"]["edited_raw"]["status"]=="PASS",folder)
        for r in run["runs"]:
            require(r["hashes"]==expected and r["errors"]["flags"]==0,folder)
    for name in ("run","recheck"):
        data = rows(f"dotnet/{name}.jsonl")
        require(data[0]["plan_sha256"]==plan,name)
        require({r["file"]:r["dotnet_sha256"] for r in data if "file" in r}==expected,name)
    julia = read(HERE/"controls/lag2-discrete.json")
    require((julia["plan_sha256"],julia["julia_sha256"],julia["discrete_sha256"])==
            (plan,output,discrete),"Julia")
    rust = read(HERE/"rust/journal.json")
    require(rust["source"]==plan and rust["status"]=="PASS","Rust")
    codon = [x for x in rows("codon/journal.jsonl") if "digest" in x]
    require([r["workers"] for r in codon]==[1,4],"Codon workers")
    for item in codon:
        d = item["digest"]
        require((d["schedule"],d["codon"],d["discrete"])==(plan,output,discrete),"Codon")
        for filename,sha in expected.items():
            require(rust["comparisons"][f'{item["workers"]}/{filename}']["candidate"]==sha,"Rust")
    print(json.dumps(dict(plan=plan,outputs=expected,workers=["cpp","julia","dotnet","rust","codon"],
                          status="PASS",scope="archived receipts only")))


if __name__=="__main__":
    audit()
