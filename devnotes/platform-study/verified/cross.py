"""Cross only the native expression delta. The surrounding graph remains Python."""
import json
from pathlib import Path
import tempfile
import sys
import difflib
from experiment import HERE, read, require, run, stage, digest, summary


def expression(node):
    match node:
        case ["if", [">=", "t", int(guard)], ["*", float(rate), ["premiums", ["-", "t", int(age)]]], zero] if zero == 0 and guard >= age > 0:
            return f"({rate} * premiums(t - {age}) if t >= {guard} else 0.0)"
        case _:
            raise ValueError(f"unsupported fee expression {node}")


def main(folder):
    base = folder/"base"
    for rev in ("lag1","lag2"):
        worker = folder/rev
        if not worker.exists():
            if rev=="lag1":
                continue
            raise FileNotFoundError(worker)
        plan = worker/"schedule/va.json"
        changes = difflib.unified_diff(summary(read(base/"schedule/va.json")),summary(read(plan)),"base",rev)
        print("".join(changes))
        for language in ("julia","roslyn"):
            with tempfile.TemporaryDirectory(dir=HERE/"build") as d:
                root = Path(d)
                stage(root,"va","base")
                path = root/"formulas.json"
                formulas = read(path)
                cells = formulas["Projection"]
                ast = read(HERE/language/"semantic.json")[rev[-1]]
                cells["expenses"] = cells["expenses"].rstrip()+" + "+expression(ast)+"\n"
                path.write_text(json.dumps(formulas))
                run(root,sys.executable,"-E","-s","derive.py")
                require(digest(root/"schedule/va.json")==digest(plan), "different plan")
                run(root,sys.executable,"cpp/gen.py","va","f64",".")
                header = worker/"cpp/build/va/f64/bin/model.h"
                require(digest(root/"model.h")==digest(header), "different generated code")
                print(json.dumps(dict(author=language,revision=rev,expression=ast,
                                      schedule=digest(plan),header=digest(header),status="PASS")))


if __name__=="__main__":
    main(Path(sys.argv[1]).resolve())
