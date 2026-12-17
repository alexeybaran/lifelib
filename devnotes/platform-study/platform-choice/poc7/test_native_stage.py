"""External evaluation only. Compare native staging with the previous pinned bytes."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import handover

HERE = Path(__file__).resolve().parent
ENGINE = HERE.parents[1] / "native-performance-recovery"


@unittest.skipUnless(os.environ.get("KIT") and shutil.which("julia"), "requires pinned kit and Julia")
class NativeStage(unittest.TestCase):
    def compare_stage(self, lang, mode):
        with tempfile.TemporaryDirectory() as work:
            prior, current = [Path(work) / name for name in ("prior", "current")]
            prior.mkdir()
            if lang == "jl":
                for filename in ("NativeCells.jl", "main.jl"):
                    shutil.copyfile(ENGINE / lang / filename, prior / filename)
                command = ["julia", "-O0", "--startup-file=no", HERE / "stage_native.jl"]
            else:
                command = ["bash", HERE / "stage_native_cs.sh"]
            shutil.copytree(prior, current)
            opts = {"POC7_" + name: "1" for name in
                    "HANDOVER COMPACT PILOT_SPACE WIDE TURBO VA22 FLUSH INTERIOR DENSE RANGE".split()}
            opts.update(POC7_REPORT_MODE=mode, POC7_FULL_MEMO="0", POC7_CS_BENCHMARK="0")
            with patch.dict(os.environ, opts):
                handover.stage(lang, prior)
                subprocess.run([*command, current], check=True, timeout=60)
            self.assertEqual(sorted(p.name for p in prior.iterdir()), sorted(p.name for p in current.iterdir()))
            for file in prior.iterdir():
                self.assertEqual(file.read_bytes(), (current / file.name).read_bytes(), file.name)

    def test_native_stages(self):
        for lang, mode in [("cs", ""), ("jl", "cpu"), ("jl", "recursive")]:
            with self.subTest(lang=lang, mode=mode):
                self.compare_stage(lang, mode)
