"""Shared by the review's alternative backends: trace the study's liability toy with the study's
own model layer (experiments/relproj/relproj.py, unchanged) and expose the graph."""
import sys
import numpy as np

ROOT = __file__.rsplit("/", 3)[0] + "/experiments"
sys.path.insert(0, ROOT + "/relproj")
sys.path.insert(0, ROOT + "/toy")
from ref import make_inputs                      # noqa: E402
from run_liab import liab_inputs                 # noqa: E402
from liab_model import M                         # noqa: E402


def traced():
    M.compile(outputs=["total_cf", "pv_cf"])
    return M


def data(N, S, T):
    rates = np.array(make_inputs(N, S, T)[5])
    return liab_inputs(N), rates


def compare(out, ref_path):
    """out: array (2, S, T) = total_cf, pv_cf. Compare with an engine output file."""
    ref = np.fromfile(ref_path).reshape(out.shape)
    d = out != ref
    rel = np.max(np.abs(out - ref) / np.maximum(np.abs(ref), 1e-300))
    print(f"  against {ref_path.split('/')[-1]}: {int(d.sum())} of {out.size} values differ, max relative difference {rel:.1e}")
