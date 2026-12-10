#!/usr/bin/env bash
# Try DV01 double sets in mixed precision with the CPU loop form: tools/dv01_search.sh SET [SET ...]
# Each SET is comma-separated; the f64 reference must exist in build/search/f64. Prints the precision test's worst
# values per book.
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
S="$HERE/build/search"
for set in "$@"; do
  tag=$(echo "$set" | tr ',' '+' | cut -c1-120)
  "$HERE/tools/dv01_variant.sh" mixed "$S/mixed_$tag" "$set" > "$S/mixed_$tag.log" 2>&1 || { echo "$set: BUILD/RUN FAILED"; tail -5 "$S/mixed_$tag.log"; continue; }
  for b in shipped twins; do
    r=$(python3 "$HERE/../precision/precision_check.py" dv01 "$S/f64/$b" "$S/mixed_$tag/$b" | sed -E 's/ \(.*\)//; s/, limit [0-9.e-]+//; s/worst //' | tr '\n' '|')
    echo "{$set} $b: $r"
  done
done
