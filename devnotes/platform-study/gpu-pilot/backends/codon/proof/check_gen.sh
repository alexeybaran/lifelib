#!/usr/bin/env bash
# Proof (not part of the candidate): the Codon generator (gen.codon, built into build/tools/gen) writes the same
# files as the CPython generator it replaced (proof/gen_reference.py, kept only for this comparison), for every
# model, precision and output kind. Needs python3 only for the reference side.
#   proof/check_gen.sh [OUTDIR]
set -uo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
O="${1:-$HERE/build/proof}"; rm -rf "$O"; mkdir -p "$O/py" "$O/cg"
G="$HERE/build/tools/gen"; [ -x "$G" ] || { echo "build the generator first (setup.sh)"; exit 2; }
n=0; bad=0
for m in myga ulsg va dv01; do for p in f64 f32 mixed; do for l in codon cuda gpuhost; do
  t="${m}_${p}_$l"; [ $m = dv01 ] || t="$t.out"
  python3 "$HERE/proof/gen_reference.py" "$HERE/../schedule/$m.json" $p $l "$O/py/$t" >/dev/null || echo "reference failed: $t"
  "$G" "$HERE/../schedule/$m.json" $p $l "$O/cg/$t" >/dev/null || echo "codon generator failed: $t"
  n=$((n + 1))
  if diff -r "$O/py/$t" "$O/cg/$t" >/dev/null; then echo "same  $t  $(cat "$O/cg/$t" 2>/dev/null | sha256sum | cut -c1-16 || true)$( [ -d "$O/cg/$t" ] && echo " (folder: $(ls "$O/cg/$t" | tr '\n' ' '))")"
  else bad=$((bad + 1)); echo "DIFF  $t"; diff -r "$O/py/$t" "$O/cg/$t" | head -5; fi
done; done; done
echo "compared $n, differing $bad"
[ $bad = 0 ]
