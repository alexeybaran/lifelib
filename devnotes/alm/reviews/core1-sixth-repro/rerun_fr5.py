"""Re-run the authors' bench/fixture_review5.py (all sections) with its output redirected to the
reviewer's scratch (the worktree must stay untouched)."""
import sys
from pathlib import Path
sys.path.insert(0, '/home/user/alm_build/review-core1-adv/devnotes/alm/core/bench')
import fixture_review5 as FR
FR.OUT = Path('/home/user/alm_build/rev6-scratch/fr5_rerun')
sys.argv = ['fixture_review5.py']
FR.main()
