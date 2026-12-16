# Prepared edited C# controls

Use the independently prepared `controls/matched/schedule/va.json` from the PoC 5 control staging. It applies the original manually authored amount2 schedule amendment and adds the two requested continuous output routes. Use the same archived .NET generator and backend driver as the prepared baseline.

```bash
export PILOT_BUILD_DIR=/scratch/matched-amount2
bash "$POC5_HOME/controls/matched/dotnet/run.sh" loop-build va f64
```

Build lag five independently from the manual schedule with the following filter. This control is never read by the C# bridge.

```bash
jq '
(.month.cells[]|select(.name=="premiums")|.ring_depth)=5 |
(.month.cells[]|select(.name=="premiums")|.ring_size)=8 |
(.month.cells[]|select(.name=="expenses")|.stmts[0].else[-1].x.b.c.b.value)=5 |
(.month.cells[]|select(.name=="expenses")|.stmts[0].else[-1].x.b.a.a.value)=0.0175 |
(.month.cells[]|select(.name=="expenses")|.stmts[0].else[-1].x.b.a.b.t.b.value)=5
' "$POC5_HOME/controls/matched/schedule/va.json" > /scratch/matched-new1/plan.json
dotnet "$POC5_HOME/controls/matched/dotnet/gen/Gen/bin/Release/net10.0/Gen.dll" \
    /scratch/matched-new1/plan.json f64 loop /scratch/matched-new1/Model.g.cs
cp /scratch/matched-amount2/va/loop-f64/Backend.csproj /scratch/matched-new1/
dotnet build /scratch/matched-new1/Backend.csproj -c Release
```

The paired runner uses 6,647 policies at W1/W4 with one warmup and one measured complete pass each process, same CPU affinity between arms. It independently verifies shipped values and discrete decisions for both binaries, then checks each actual aggregate with the pinned evaluator. Run matched commands under the same cooperative measurement lock.

```bash
flock -x "$POC5_HOME/fast-measure.lock" python fast/cs/paired.py \
    --root /path/lifelib --candidate /scratch/amount2 \
    --control /scratch/matched-amount2/va/loop-f64/bin/Release/net10.0/Backend.dll \
    --gold "$POC5_HOME/gold" --out /scratch/amount2-pairs --pairs 2 --case amount2-2
```
