#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
sdk=$(realpath "$(command -v dotnet)")
out=${POC4_OUT:-/workspace/poc4-out}/cs
case "$1" in
    new1) parent=base;;
    new2) parent=amount2;;
    *) exit 2;;
esac
stage=$(mktemp -d)
cp -r "$out/driver/"* "$stage/"
patch -s -o "$stage/edit-$1.cs" "$out/artifacts/cpu/$parent/Source.cs" "$1.patch"
export PATH="$(dirname "$sdk")"
exec dotnet "$stage/bin/Trial.dll" "$stage" "$out" "$1"
