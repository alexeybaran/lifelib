set -eu
cd "$(dirname "$0")"
out=$PWD/receipts
cd ../verified
for cmd in 'python audit.py' 'python strict/test_check.py' 'python negative.py' 'python risk/probe.py' 'bash suite.sh smoke'; do
  status=0
  $cmd >"$out/$(basename "${cmd#* }").log" 2>&1 || status=$?
  echo "$status $cmd"
done
