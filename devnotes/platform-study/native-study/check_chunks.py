"""Static host writer regression. Use --inspect to check previously collected runs."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

import numpy as np
from study import ROOT, inputs


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("platform", choices=("cs", "julia"))
    parser.add_argument("--out", type=Path, default=ROOT / "build" / "chunks")
    parser.add_argument("--inspect", action="store_true")
    args = parser.parse_args()
    reference = inputs("va") / "results_shipped.bin"
    shape = (23, 20, 735)
    expected = np.fromfile(reference, dtype="<f8").reshape(shape)
    if not np.isfinite(expected).all():
        raise ValueError("Invalid reference")
    for chunk in (1, 4, 7, 23, 24):
        base = args.out.resolve() / f"check{chunk}"
        journal = base / "metrics.jsonl"
        path = base / args.platform / "va/static/va_results.bin"
        if not args.inspect:
            if path.exists():
                raise FileExistsError(f"Select a fresh --out directory for {path}")
            subprocess.run([sys.executable, str(ROOT / "study.py"), "gpu-check-cpu",
                            "--platform", args.platform, "--mode", "static", "--model", "va",
                            "--book", "shipped", "--gpu-chunk", str(chunk), "--reps", "1",
                            "--out", str(base)], check=True, stdout=sys.stderr)
        run, = (r for r in map(json.loads, journal.read_text().splitlines()) if r["platform"] == args.platform)
        device, = (r for r in run["metrics"] if r["step"] == "static_device_run")
        if (device["gpu_execution"] or device["chunk"] != min(chunk, 23)
                or run["request"]["gpuChunk"] != chunk or device["policies"] != 23
                or path.stat().st_size != expected.nbytes):
            raise ValueError(f"Incorrect execution metadata or size at chunk {chunk}")
        values = np.fromfile(path, dtype="<f8").reshape(shape)
        if not np.isfinite(values).all() or np.any(values[expected == 0] != 0):
            raise ValueError(f"Invalid value or changed zero at chunk {chunk}")
        np.testing.assert_allclose(values, expected, rtol=1e-10, atol=1e-6)
        print(json.dumps(dict(run, bytes=values.nbytes, sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                              max_abs=float(np.abs(values - expected).max()), status="PASS")))


if __name__ == "__main__":
    main()
