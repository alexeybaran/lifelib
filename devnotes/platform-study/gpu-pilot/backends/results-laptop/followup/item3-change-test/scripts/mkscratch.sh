#!/usr/bin/env bash
# Item 3 scratch tree: ~/ctest/lifelib mirrors the repository's layout (the back ends find their inputs, schedules
# and model folders by relative paths), with tracked files copied from HEAD and the untracked tool chains linked.
set -e
REPO=~/claude/lifelib
S=~/ctest/lifelib
P=devnotes/platform-study
B=$P/gpu-pilot/backends
[ -e $S ] && { echo "scratch exists: $S"; exit 1; }
mkdir -p $S
cd $REPO
git archive HEAD $P/round2/myga-inputs $P/round2/va-inputs $P/gpu-pilot/looptool $P/gpu-pilot/models \
  $B/export_schedules.py $B/schedule $B/reference $B/precision $B/runner $B/BACKEND-SPEC.md \
  $B/cpp $B/rust $B/codon $B/julia $B/dotnet | tar -x -C $S
ln -s $REPO/lifelib $S/lifelib                                     # the model folders (data-prep reads them)
for d in .venv cpp/.deps rust/.toolchain codon/.toolchain julia/.toolchain julia/.depot dotnet/.toolchain; do
  ln -s $REPO/$B/$d $S/$B/$d
done
du -sh $S --exclude=.toolchain 2>/dev/null | tail -1
ls -la $S/$B | head -30
