#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
case "${1:-smoke}" in smoke|full) ;; *) exit 2 ;; esac
export PYTHONOPTIMIZE=0
python strict/test_check.py
python negative.py
python session.py
python direct/check.py
python direct/holdout.py
python risk/probe.py
python experiment.py "${1:-smoke}"
if [[ ${1:-smoke} == full ]]; then
    python calendar_checks.py
    python stress.py
    python risk/contexts.py
    bash risk/control.sh
fi
