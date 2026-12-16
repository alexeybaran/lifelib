#!/usr/bin/env bash
# Immutable Trial.dll, isolated model-only changes. Test results kept outside the published books.
set -euo pipefail
out=${POC4_OUT:-/workspace/poc4-out}/cs
stage=$(mktemp -d)
cp -r "$out/driver/"* "$stage/"
sdk=$(realpath "$(command -v dotnet)")
src="$out/artifacts/cpu/amount2/Source.cs"
cat > "$stage/body" <<'CS'
    private int misses;
    [Cell("audit")]
    public long Audit(long id, bool bit, double amount) {
        ++misses;
        if (amount != 19324.641075617797) throw new Exception("fraction lost");
        return bit ? id : -id;
    }
    private double Rebound(double x) {
        const double amount=19324.641075617797;
        for(long id=9007199254740992L;id<=9007199254740993L;id++)
        {
            foreach(bool bit in new[]{true,false})
            {
                long first=Audit(id,bit,amount);
                int prior=misses;
                if(first!=(bit?id:-id) || Audit(id,bit,amount)!=first || misses!=prior)
                    throw new Exception("key narrowed or second read missed");
            }
        }
        if(x==amount && misses>0) Console.WriteLine($"probe {amount:R}, hits verified, misses={misses}, fee={0.02*x:R}");
        return x==0 ? 0 : 0.02*x;
    }
CS
sed -e "/private double FeeByAmount/r $stage/body" -e 's/ FeeByAmount(Premiums/ Rebound(Premiums/' "$src" > "$stage/edit-probe.cs"
sed -e 's/Rebound(double x)/Rebound(double x, long coefficient)/' -e 's/Rebound(Premiums(month - 2))/Rebound(Premiums(month - 2), 2L)/' -e 's/x==0 ? 0 : 0.02\*x/x==19324.641075617797 ? coefficient*0.01*x : (x==0 ? 0 : 0.02*x)/' "$stage/edit-probe.cs" > "$stage/edit-rebound.cs"
sed 's/FeeByAmount(double x)/FeeByAmount(long x)/' "$src" > "$stage/edit-narrow.cs"
sed 's/=> 0.02 \* x;/=> true;/' "$src" > "$stage/edit-incompatible.cs"
cp "$src" "$stage/edit-rollback.cs"
run() { PATH="$(dirname "$sdk")" "$sdk" "$stage/bin/Trial.dll" "$stage" "$stage/result" "$@"; }
if run narrow incompatible > "$stage/rejected"; then exit 1; fi
cat "$stage/rejected"
[[ $(grep -c 'CS1503' "$stage/rejected") == 2 && $(grep -c 'CS0029' "$stage/rejected") == 2 ]]
run probe rebound rollback
for mode in recursive cpu; do
    for label in probe rebound rollback; do
        for field in values ids flags discrete; do
            cmp "$out/$mode/amount2-2/$field.bin" "$stage/result/$mode/$label-2/$field.bin"
        done
    done
done
echo 'PASS exact keys, repeated reads, rebind, rejection, rollback'
