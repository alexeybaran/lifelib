"""Run only outside an active timing reservation."""
import fcntl
from pathlib import Path
import subprocess
import tempfile
import unittest

import j_experiment as j


class ExperimentTest(unittest.TestCase):
    def test_isolated_stages(self):
        for mode in ("recursive", "cpu"):
            for variant in j.VARIANTS:
                with self.subTest(mode=mode, variant=variant), tempfile.TemporaryDirectory() as folder:
                    root = Path(folder)
                    files = j.stage(root, mode, variant)
                    changed = {k for k, v in files.items() if v["before"] != v["after"]}
                    expected = set()
                    if variant in ("handlers", "both"):
                        expected |= {"NativeCells.jl", "main.jl"} if mode == "recursive" else {"loop.jl"}
                    if variant in ("sum", "both"):
                        expected.add("main.jl")
                    self.assertEqual(changed, expected)
                    if variant == "both":
                        subprocess.run(["bash", root / "study/platform-choice/jl/stage.sh", root / "staged"],
                                       check=True)
                        models = j.STUDY / "native-study/julia/models"
                        subprocess.run(["julia", "--startup-file=no", "--threads=1",
                                        j.HERE / "j_experiment_test.jl", root / "staged" / j.ENGINE,
                                        mode, *(models / (name + ".jl") for name in ("myga", "ulsg", "va"))],
                                       check=True)


if __name__ == "__main__":
    with Path("/tmp/lifelib-poc7-benchmark.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        unittest.main()
