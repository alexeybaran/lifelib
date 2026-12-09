"""Record registry facts used in OUTSIDE-PILOT-ASSESSMENT.md (versions, dates, licences, platforms).

Reads only public package registries (PyPI JSON API, crates.io API, NuGet flat container, the Julia
General registry and julialang-s3 versions.json). Sends no project detail. Run:
    python3 -I pkg_facts.py > pkg_facts.txt
"""
import json
import re
import urllib.request

UA = {"User-Agent": "platform-assessment-script"}


def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
        return r.read().decode()


def pypi(name):
    d = json.loads(get(f"https://pypi.org/pypi/{name}/json"))
    i = d["info"]
    rel = sorted((min(f["upload_time"] for f in fs), v) for v, fs in d["releases"].items() if fs)
    tags = sorted({f["filename"].split("-")[-1] for f in d["urls"]})
    lic = i.get("license_expression") or (i.get("license") or "")[:60]
    print(f"PyPI {name}: latest {i['version']}; licence {lic!r}; {len(rel)} releases, first {rel[0]}, "
          f"last {rel[-1]}; files {tags}")


def crate(name):
    d = json.loads(get(f"https://crates.io/api/v1/crates/{name}"))["crate"]
    print(f"crates.io {name}: {d['max_stable_version'] or d['max_version']}, created {d['created_at'][:10]}, "
          f"updated {d['updated_at'][:10]}, downloads {d['downloads']}")


def nuget(name):
    d = json.loads(get(f"https://api.nuget.org/v3-flatcontainer/{name.lower()}/index.json"))
    stable = [v for v in d["versions"] if "-" not in v]
    print(f"NuGet {name}: {len(d['versions'])} versions, latest stable {stable[-1] if stable else None}")


def julia_pkg(path):
    t = get(f"https://raw.githubusercontent.com/JuliaRegistries/General/master/{path}/Versions.toml")
    vs = re.findall(r'^\["([0-9.]+)"\]', t, re.M)
    print(f"Julia General {path.split('/')[-1]}: {len(vs)} versions, last listed {vs[-1] if vs else None}")


def julia_versions():
    d = json.loads(get("https://julialang-s3.julialang.org/bin/versions.json"))
    key = lambda v: tuple(int(x) for x in re.findall(r"\d+", v)[:3])
    st = sorted((v for v in d if d[v]["stable"]), key=key)
    plats = sorted({(f["os"], f["arch"]) for f in d[st[-1]]["files"]})
    print(f"Julia binaries: {len(st)} stable versions downloadable, oldest {st[0]}, newest {st[-1]}; "
          f"platforms of newest {plats}")


def safe(f, *a):
    try:
        f(*a)
    except Exception as e:  # registry unreachable or format changed
        print(f"{f.__name__}{a}: not established ({type(e).__name__}: {e})")


if __name__ == "__main__":
    for p in ["mojo", "mojo-compiler", "codon-jit", "modelx", "modelx-cython", "juliacall", "highspy",
              "pythonnet", "Cython", "PuLP", "cvxpy", "linopy", "polars", "pyarrow", "jax"]:
        safe(pypi, p)
    for c in ["highs", "good_lp", "clarabel", "pyo3", "polars", "arrow", "parquet", "faer", "statrs", "rayon",
              "cudarc"]:
        safe(crate, c)
    for n in ["Google.OrTools", "HiGHS.Native", "Gurobi.Optimizer", "pythonnet", "CSnakes.Runtime", "ILGPU",
              "Microsoft.Data.Analysis", "Parquet.Net", "Apache.Arrow", "MathNet.Numerics"]:
        safe(nuget, n)
    safe(julia_versions)
    for p in ["J/JuMP", "H/HiGHS", "C/Clarabel", "S/SCIP", "G/Gurobi", "D/DataFrames", "A/Arrow", "P/Parquet2",
              "F/ForwardDiff", "E/Enzyme", "P/PythonCall", "C/CUDA", "A/AMDGPU", "M/Metal", "J/JuliaC",
              "P/PackageCompiler", "O/Oxygen", "G/Genie", "D/Dash", "J/JET", "M/MortalityTables",
              "A/ActuaryUtilities", "F/FinanceModels"]:
        safe(julia_pkg, p)
