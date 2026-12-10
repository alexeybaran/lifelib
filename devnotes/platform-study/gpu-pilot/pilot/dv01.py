"""DV01: generate both item levels (Actual, Valuation) in one form (loop or recursive) from their schedules, build
them with the DV01 driver as one .NET project, run the report, check it with the pilot's check_outputs.py.

    python3 pilot/dv01.py [--forms loop,recursive] [--books shipped,twins1050] [--threads 1,4] [--reps 3]
"""
import argparse, json, os, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
from pilot import cs                                             # noqa: E402

MD = os.path.join(ROOT, "models", "dv01")
INPUTS = os.path.join(MD, "inputs")
CHECK = os.path.normpath(os.path.join(ROOT, "..", "round2", "pilot-inputs", "check_outputs.py"))
CHECK_IN = os.path.normpath(os.path.join(ROOT, "..", "round2", "pilot-inputs"))
CSPROJ = """<Project Sdk="Microsoft.NET.Sdk">
  <!-- DV01, one form: the two generated item levels with the hand-written runtime and DV01 driver. -->
  <Import Project="@DOTNET@/Directory.Build.props" />
  <PropertyGroup><AssemblyName>DriverDV01</AssemblyName></PropertyGroup>
  <ItemGroup>
    <Compile Include="@DOTNET@/Runtime/*.cs" />
    <Compile Include="@DOTNET@/DriverDV01/*.cs" />
  </ItemGroup>
</Project>
"""


def make_inputs():
    """models/dv01/inputs/ is derived from the pilot inputs (not kept in the repository): build it if missing."""
    if not os.path.isfile(os.path.join(INPUTS, "results.json")):
        subprocess.run([sys.executable, os.path.join(MD, "make_inputs.py")], check=True)


def generate(form, out):
    make_inputs()
    from looptool.schedule import build
    from looptool.emit_cs import Gen
    t = {}
    os.makedirs(out, exist_ok=True)
    for lv in ("actual", "valuation"):
        p = os.path.join(MD, f"{lv}_config.json")
        t0 = time.perf_counter()
        S = build(json.load(open(p)), MD)
        if S.problems:
            raise RuntimeError(f"{lv}: not schedulable: {S.problems}")
        g = Gen(S)
        src = g.loop() if form == "loop" else (g.loop(), g.recursive())[1]
        t[lv] = time.perf_counter() - t0
        f = os.path.join(out, f"{lv.capitalize()}.g.cs")
        if not os.path.exists(f) or open(f).read() != src:
            open(f, "w", newline="\n").write(src)
    pj = os.path.join(out, "DriverDV01.csproj")
    txt = CSPROJ.replace("@DOTNET@", os.path.join(ROOT, "dotnet"))
    if not os.path.exists(pj) or open(pj).read() != txt:
        open(pj, "w", newline="\n").write(txt)
    return t


def run(d, book, threads, reps, out):
    dll = os.path.join(d, "bin", "Release", "net10.0", "DriverDV01.dll")
    p = subprocess.run([cs.dotnet_exe(), dll, "--inputs", INPUTS, "--book", book, "--threads", str(threads),
                        "--reps", str(reps), "--out", out], capture_output=True, text=True, env=cs.env())
    r = [json.loads(l[8:]) for l in p.stdout.splitlines() if l.startswith("RESULT: ")]
    if not r:
        raise RuntimeError(p.stdout[-3000:] + p.stderr[-3000:])
    c = subprocess.run([sys.executable, CHECK, book, out, CHECK_IN], capture_output=True, text=True)
    r[0]["check"] = c.stdout.strip().splitlines()
    return r[0]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--forms", default="loop,recursive")
    ap.add_argument("--books", default="shipped,twins1050")
    ap.add_argument("--threads", default="1")
    ap.add_argument("--reps", type=int, default=3)
    ap.add_argument("--build", default=os.path.join(ROOT, "build", "dv01"))
    ap.add_argument("--out", default=os.path.join(ROOT, "results", "dv01"))
    a = ap.parse_args()
    res = []
    for form in a.forms.split(","):
        d = os.path.join(a.build, form)
        g = generate(form, d)
        b = cs.build_form(d, clean=True)
        print(f"{form}: schedule+emit {g}, build {b['build_s']:.1f} s", flush=True)
        for book in a.books.split(","):
            for th in [int(x) for x in a.threads.split(",")]:
                o = os.path.join(a.out, "check", f"{form}_{book}_{th}")
                r = run(d, book, th, a.reps, o)
                r.update({"form": form, "build_s": b["build_s"], "generate_s": g})
                res.append(r)
                print(f"{form} {book} x{th}: best {r['best_s']:.3f} s, errors {r['errors']}", flush=True)
                for l in r["check"]: print("   ", l)
    os.makedirs(a.out, exist_ok=True)
    json.dump(res, open(os.path.join(a.out, "dv01_results.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
