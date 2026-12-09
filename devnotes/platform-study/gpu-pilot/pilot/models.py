"""The models of the pilot: models/<name>/model_config.json (plus an optional adjustments file beside it)."""
import json, os

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
MODELS = ("myga", "ulsg", "va")


class Spec:
    def __init__(self, name):
        self.name = name
        self.cfg_path = os.path.join(ROOT, "models", name, "model_config.json")
        self.cfg = json.load(open(self.cfg_path))
        self.base_dir = os.path.dirname(self.cfg_path)
        self.input_dir = os.path.normpath(os.path.join(self.base_dir, self.cfg["model_dir"]))
        ck = self.cfg["checker"]
        self.checker = os.path.join(self.input_dir, ck["script"])
        self.shipped_out, self.timing_out = ck["shipped_out"], ck["timing_out"]
        f = json.load(open(os.path.join(self.input_dir, self.cfg.get("formulas", "formulas.json"))))
        self.nominal_cells = len(f[self.cfg["space"]])          # Cells of the model as shipped
        self.results = json.load(open(os.path.join(self.input_dir, "results.json")))
        self.timing_policies = self.results["timing_policies"]
        self.adjustments = None
        if self.cfg.get("adjustments"):
            self.adjustments = json.load(open(os.path.join(self.base_dir, self.cfg["adjustments"])))


def spec(name):
    return Spec(name)
