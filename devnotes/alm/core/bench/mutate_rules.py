"""Mutation test of the rule's paths added at the eighth and ninth checks (ninth check m3): each
path disabled in turn (``almcore/mandate/rules.py`` patched, the test of those paths run, the
file restored); every mutation must make the test fail.
usage: python bench/mutate_rules.py > results/ninth_check/mutate_rules.txt"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
F = ROOT / 'almcore' / 'mandate' / 'rules.py'
MUTS = {
    'cause_now (a key without a reason stays other)':
        ("                else cause_now(cc, j)", "                else 'other'"),
    'closed by swaps the room cut (stays other)':
        ("            if why == 'other' and room_cut and plan_kr[0] is not None \\",
         "            if False and why == 'other' and room_cut and plan_kr[0] is not None \\"),
    'give-back off':
        ("        for _ in range(3):\n            if not unbought:",
         "        for _ in range(0):\n            if not unbought:"),
    'held-swap unwind not ladder-capped':
        ("                            u = min(full, lad_cap(-h['sgn'][k] * h['lad'][k], sim_cash, sim_lad))",
         "                            u = full"),
    'overlay does not stop on a quiet round':
        ("            if traded[0] - n0 <= 1e-8 * base:", "            if False:"),
}


def main():
    orig = F.read_text()
    try:
        for name, (a, b) in MUTS.items():
            assert orig.count(a) == 1, name
            F.write_text(orig.replace(a, b))
            r = subprocess.run([sys.executable, '-m', 'pytest', '-q', '-x', 'tests/test_model.py',
                                '-k', 'rule_new_paths'], cwd=ROOT, capture_output=True, text=True)
            print(f'{name:50s} {"caught" if r.returncode else "SURVIVED"}', flush=True)
    finally:
        F.write_text(orig)


if __name__ == '__main__':
    main()
