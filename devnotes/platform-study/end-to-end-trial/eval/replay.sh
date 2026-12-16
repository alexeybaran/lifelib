#!/usr/bin/env bash
# Independent evaluator. Each run keeps its own receipts, outside the tracked results.
set -euo pipefail
cd "$(dirname "$0")"
home=${POC4_HOME:-/workspace}
export POC4_GOLD=${POC4_GOLD:-$home/poc4-gold}
export POC4_BOOKS=${POC4_BOOKS:-$home/poc4-books}
export POC4_OUT=${POC4_OUT:-$home/poc4-out}
mkdir -p "$POC4_GOLD"
run=$(mktemp -d "$POC4_GOLD/receipts.XXXXXXXX")
echo "Evaluator logs $run" >&2
mode=${1:-all}
case "$mode" in
  books|reference|review|verify|all) ;;
  *) exit 64 ;;
esac
if [[ $mode == books || $mode == reference || $mode == all ]]; then
    python books.py
    [[ $mode == books ]] && exit 0
    python reference.py | tee "$run/oracle.jsonl"
    python reference.py new1-2 new2-2 | tee "$run/changes.jsonl"
    python trace.py | tee "$run/trace.jsonl"
fi
if [[ $mode == review || $mode == all ]]; then
    python regression_old.py | tee "$run/regression.jsonl"
    python review.py | tee "$run/review.jsonl"
    if [[ -d "$home/release/amount2" ]]; then
        python distinct.py "$(realpath "$home/release/amount2")/../../.." | tee "$run/distinct.jsonl"
    fi
    if [[ -n ${RELEASE:-} ]]; then
        python check_release.py "$RELEASE" | tee "$run/release.jsonl"
    fi
fi
if [[ $mode == verify || $mode == all ]]; then
    python check.py | tee "$run/public.jsonl"
    python check.py new1-2 new2-2 | tee "$run/new.jsonl"
fi
