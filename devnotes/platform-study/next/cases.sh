set -eu
cd "$(dirname "$0")"
for c in "$@"; do
  status=0
  python regression.py "$c" repair >"receipts/fix-$c.json" 2>"receipts/fix-$c.err" || status=$?
  echo "$c $status"
done
