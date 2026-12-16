"""Portable MYGA transfer reuse test. No SDK, system libraries still required."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

import numpy as np


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def stage(home, root):
    runtime = Path(shutil.which("dotnet")).resolve().parent
    driver = home / "native/cs/driver"
    stage = root / "build"
    stage.mkdir()
    for name in ("dotnet", "LICENSE.txt", "ThirdPartyNotices.txt"):
        shutil.copy(runtime / name, stage)
    for name in ("host/fxr", "shared/Microsoft.NETCore.App"):
        shutil.copytree(runtime / name, stage / name)
    shutil.copytree(driver / "bin", stage / "bin")
    for name in ("myga.json", "contract.json"):
        shutil.copy(driver / name, stage)
    artifact = home / "screen/C/myga-transfer/cpu/artifacts"
    shutil.copytree(artifact, stage / "artifacts/cpu/myga-transfer")
    shutil.copy(artifact / "Source.cs", stage / "edit-myga-transfer.cs")
    bundle = root / "relocated"
    stage.rename(bundle)
    manifest = {str(f.relative_to(bundle)): dict(bytes=f.stat().st_size, sha256=digest(f))
                for f in sorted(bundle.rglob("*")) if f.is_file()}
    print(json.dumps(dict(manifest=manifest, total_bytes=sum(f["bytes"] for f in manifest.values()))))
    return bundle


def verify(home, bundle, name, order, gold):
    data = bundle / "books/myga"
    shutil.copytree(home / "native/cs/driver/books/myga", data)
    for key, spec in json.loads((data / "data.json").read_text()).items():
        if spec.get("shape", [0])[0] == len(order):
            path = data / "data" / (key + ".bin")
            raw = np.fromfile(path, spec["dtype"]).reshape(spec["shape"], order="F")
            raw[order].ravel(order="F").tofile(path)
    output = bundle / "cpu/myga-transfer"
    output.mkdir(parents=True, exist_ok=True)
    command = ["bwrap", "--unshare-net", "--unshare-pid", "--die-with-parent", "--clearenv",
               "--ro-bind", "/usr/lib", "/usr/lib", "--symlink", "usr/lib", "/lib",
               "--ro-bind", "/usr/lib64", "/usr/lib64", "--symlink", "usr/lib64", "/lib64",
               "--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp",
               "--ro-bind", bundle, "/app", "--bind", output, "/app/cpu/myga-transfer",
               "--chdir", "/app", "--setenv", "DOTNET_ROOT", "/app", "--setenv", "HOME", "/tmp",
               "--setenv", "DOTNET_MULTILEVEL_LOOKUP", "0", "--setenv", "CS_MODE", "cpu",
               "--setenv", "CS_REUSE", "1", "/app/dotnet", "bin/Trial.dll", ".", ".", "myga-transfer"]
    process = subprocess.run(command, text=True, capture_output=True)
    if process.returncode:
        raise RuntimeError(process.stdout, process.stderr)
    row = json.loads(process.stdout)
    if row["image"].lower() != digest(bundle / "artifacts/cpu/myga-transfer/Policy.dll"):
        raise ValueError("unexpected worker")
    for field in ("ids", "values", "discrete", "flags"):
        ref = gold[field][order]
        file = output / (field + ".bin")
        if file.stat().st_size != ref.nbytes or row[field].lower() != digest(file):
            raise ValueError(field)
        actual = np.fromfile(file, ref.dtype).reshape(ref.shape)
        if field == "values":
            np.testing.assert_allclose(actual, ref, rtol=1e-10, atol=1e-6, equal_nan=False)
            np.testing.assert_array_equal(actual[ref == 0], 0.)
        else:
            np.testing.assert_array_equal(actual, ref)
    data.rename(bundle.parent / name)
    output.rename(bundle.parent / (name + "-verified"))
    print(json.dumps(dict(book=name, status="pass", network="unshared", **row)))


if __name__ == "__main__":
    home = Path(sys.argv[1]).resolve()
    with tempfile.TemporaryDirectory() as work, np.load(home / "gold/myga-transfer.npz") as gold:
        bundle = stage(home, Path(work))
        order = np.arange(len(gold["ids"]))
        verify(home, bundle, "shipped", order, gold)
        verify(home, bundle, "reversed", order[::-1], gold)
