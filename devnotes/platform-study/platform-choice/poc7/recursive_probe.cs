using System.Reflection;
using System.Text.Json;
using NativeStudy;

// A small independent native model. A method that would cycle is deliberately
// placed on the inactive branch to catch eager evaluation in the demand path.
string source = """
using NativeStudy;
using System;
using System.IO;
namespace NativeStudy.Models;
public sealed partial class Projection(InputBook book) : PolicyProjection
{
    [Cell("proj_len")] public long ProjLen() => book.Months;
    [Cell("point_id")] public long PointId() => PolicyRow + 100L;
    [Cell("root")] public double Root(long month) => month >= 0 ? Current(month) : Fault(month);
    [Cell("current")] public double Current(long month) => month + PointId();
    [Cell("fault")] public double Fault(long month) => Fault(month);
    [Cell("scalar_cycle")] public long ScalarCycle() => ScalarCycle();
    [Cell("integer")] public long Integer(long month) => month == 3 ? long.MinValue : PolicyRow + month;
    [Cell("floating")] public double Floating(long month) => BitConverter.Int64BitsToDouble(0x7FF4DEADBEEF5A5AL);
    [Cell("signed")] public long Signed(double x) => BitConverter.DoubleToInt64Bits(x);
    [Cell("tuple_bits")] public long TupleBits(long id, double x) => id ^ BitConverter.DoubleToInt64Bits(x);
    [Cell("f2")] public double F2(long month, long i, long timing) => PointId() + 1000*month + 10*i + timing;
    [Cell("self")] public bool Self(long month) => month == 2 ? Self(month) : month%2 == 0;
    private bool failed;
    [Cell("unstable")] public double Unstable(long month)
    {
        if (!failed) { failed = true; throw new InvalidDataException("intentional"); }
        return month + 0.125;
    }
}
""";
var book = new InputBook
{
    Policies=2, Months=12, TimingPolicies=2, Quantities=["root"],
    Calls=new() { ["root"]=("root",Array.Empty<long>()) }
};
using var compiled = Compiler.Compile(source, "probe.cs", book, [], [], true, "artifacts", instrument:true);
var worker = compiled.Create(book);
T Bind<T>(string method) where T : Delegate =>
    worker.GetType().GetMethod(method)!.CreateDelegate<T>(worker);
var root = Bind<Func<long,double>>("Root");
var current = Bind<Func<long,double>>("Current");
var fault = Bind<Func<long,double>>("Fault");
var scalar = Bind<Func<long>>("ScalarCycle");
var integer = Bind<Func<long,long>>("Integer");
var floating = Bind<Func<long,double>>("Floating");
var f2 = Bind<Func<long,long,long,double>>("F2");
var self = Bind<Func<long,bool>>("Self");
var unstable = Bind<Func<long,double>>("Unstable");

void Test(bool b, string test)
{
    if (!b) throw new Exception(test);
    Console.WriteLine(JsonSerializer.Serialize(new { test, passed=true }));
}
bool Cycle(Action f)
{
    try { f(); return false; }
    catch (InvalidOperationException e) when (e.Message.Contains("Cycle")) { return true; }
}
using var plan = JsonDocument.Parse(File.ReadAllBytes("artifacts/plan.json"));
var storage = plan.RootElement.GetProperty("layout").EnumerateArray()
    .ToDictionary(r => r.GetProperty("label").GetString()!, r => r.GetProperty("storage").GetString());
Test(storage["current"] == "current-with-exact-overflow" && storage["integer"] == "Pilot.Runtime.MemoL" &&
     storage["floating"] == "Pilot.Runtime.MemoF" && storage["f2"] == "Pilot.Runtime.MemoF2" &&
     storage["signed"] == "typed-sparse", "generated cache layout");
worker.Reset(0);
Test(root(6)==106 && current(2)==102 && current(6)==106, "lazy branch and out-of-order current");
long misses = worker.CacheMisses;
Test(integer(3)==long.MinValue && integer(3)==long.MinValue && worker.CacheMisses==misses+1, "MemoL sentinel");
misses = worker.CacheMisses;
const long sentinel = 0x7FF4DEADBEEF5A5AL;
Test(BitConverter.DoubleToInt64Bits(floating(3))==sentinel &&
     BitConverter.DoubleToInt64Bits(floating(3))==sentinel && worker.CacheMisses==misses+1, "MemoF sentinel");
(bool signedZero, bool payloads, bool tuple) Bits(PolicyProjection projection)
{
    // Use typed delegates and construct the FP64 patterns at runtime. A dynamic
    // call site can normalize a negative-zero literal before the worker sees it.
    var signed = projection.GetType().GetMethod("Signed")!.CreateDelegate<Func<double,long>>(projection);
    var tuple = projection.GetType().GetMethod("TupleBits")!.CreateDelegate<Func<long,double,long>>(projection);
    double negativeZero = BitConverter.Int64BitsToDouble(long.MinValue);
    const long a = 0x7FF8000000000031L, b = 0x7FF8000000000041L;
    double nan1 = BitConverter.Int64BitsToDouble(a), nan2 = BitConverter.Int64BitsToDouble(b);
    return (signed(0.0)==0 && signed(negativeZero)==long.MinValue,
            signed(nan1)==a && signed(nan2)==b,
            tuple(7,0.0)==7 && tuple(7,negativeZero)==(7L^long.MinValue) &&
            tuple(7,nan1)==(7L^a) && tuple(7,nan2)==(7L^b));
}
var bits = Bits(worker);
Test(bits.signedZero, "signed zero");
Test(bits.payloads, "NaN payloads");
Test(bits.tuple, "tuple floating key");
Test(f2(3,1,0)==3110 && f2(3,0,16)==3116 && f2(3,1,0)==3110, "exact tuple overflow");
Test(integer(long.MaxValue)==long.MaxValue && integer(long.MinValue)==long.MinValue, "integer extremes");
for (int i=0; i<2; ++i)
{
    Test(Cycle(() => self(2)) && self(4) && Cycle(() => fault(-1)) &&
         Cycle(() => fault(1)) && Cycle(() => scalar()), $"cycle cancellation {i+1}");
}
bool thrown = false;
try { unstable(2); } catch (InvalidDataException e) when (e.Message=="intentional") { thrown=true; }
Test(thrown && unstable(2)==2.125, "exception retry");
worker.Reset(1);
Test(f2(3,1,0)==3111 && f2(3,0,16)==3117 && current(6)==107, "policy invalidation");
typeof(PolicyProjection).GetField("Epoch",BindingFlags.Instance|BindingFlags.NonPublic)!.SetValue(worker,long.MaxValue);
bool rejected = false;
try { worker.Reset(0); } catch (OverflowException) { rejected=true; }
Test(rejected && current(6)==107, "epoch overflow leaves policy unchanged");

// Preserve the checked worker as a historical comparator. Report its actual
// behavior separately. Its failures must never earn safety or benchmark credit.
Environment.SetEnvironmentVariable("CS_HANDOVER", null);
foreach (var cache in new[] { "dense", "column", "mono", "sparse", "legacy" })
{
    using var baseline = Compiler.Compile(source, "probe.cs", book, [], [], true,
        "baseline-" + cache, instrument:true, cache:cache);
    var original = baseline.Create(book);
    original.Reset(0);
    var observed = Bits(original);
    Console.WriteLine(JsonSerializer.Serialize(new { baseline=cache, observed.signedZero,
        observed.payloads, observed.tuple, qualified=false }));
}
