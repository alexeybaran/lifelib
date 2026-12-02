#!/bin/bash
# Reproducers for REVIEW-p-child.txt. HEAD = the alm/p-child worktree (editable install in the venv);
# BASE = 9cbd034 unpacked at /home/user/alm_build/p-child-review/base9 (git archive 9cbd034).
cd "$(dirname "$0")"
PY=/home/user/alm_build/p-child/venv/bin/python
BASE=/home/user/alm_build/p-child-review/base9
for f in A1_*.py A2_*.py A2b_*.py A3_*.py A4_*.py A5_*.py B1_*.py B2_*.py B3_*.py C1_*.py C3_*.py C4_*.py C5_*.py; do
  echo "################ $f (HEAD)"; (cd /tmp && $PY "$OLDPWD/$f" 2>&1 | grep -v Warning | tail -25)
done
for f in A5_*.py B1_*.py B2_*.py B3_*.py C4_*.py C5_*.py; do
  echo "################ $f (BASE 9cbd034)"; (cd /tmp && PYTHONPATH=$BASE $PY "$OLDPWD/$f" 2>&1 | grep -v Warning | tail -25)
done
echo "################ E1 on free-threaded 3.14t"; (cd /tmp && /home/user/alm_build/p-child/venv-ft/bin/python "$OLDPWD/E1_export_part_a_and_direct_nested_workers.py" 2>&1 | grep -v Warning | tail -20)
