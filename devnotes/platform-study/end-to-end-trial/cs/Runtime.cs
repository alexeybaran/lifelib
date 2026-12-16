using System.Runtime.CompilerServices;
namespace NativeStudy;

[AttributeUsage(AttributeTargets.Method)]
public sealed class CellAttribute(string name) : Attribute
{
    public string Name { get; }=name;
}

public abstract class PolicyProjection
{
    protected int PolicyRow;
    protected long Epoch;
    public void Reset(int row) { PolicyRow=row; ++Epoch; }
    public abstract long Run(int months,Span<double> output,Span<long> diagnostics);
    protected static long Exact(double x) { long k=checked((long)x); return k==x?k:throw new InvalidDataException("Non-integral diagnostic"); }
    public static double MonthlyEffectiveRate(double rate) => double.ExpM1(double.LogP1(rate) / 12.0);
    public static long PeriodIndex(long month,long period) =>
        Math.DivRem(month,period,out var remainder) - (remainder<0 ? 1 : 0);
    public static long MonthInPeriod(long month,long period)
    {
        long offset=month%period;
        return offset<0 ? offset+period : offset;
    }
}

// CPU cache shape is a performance choice. Every hit checks the full typed key.
// Active slots are never overwritten, even for long look-ahead or keyed collisions.
public struct Slot<K,V> where K:struct
{
    public K Key;
    public V Value;
    public long Stamp;
}
public sealed class Memo<K,V>(int size) where K:struct
{
    public readonly Slot<K,V>[] Ring=new Slot<K,V>[size];
    readonly Dictionary<K,V> values=new();
    readonly HashSet<K> active=new();
    long stamp;
    public V Sparse(long epoch,K key,Func<V> compute)
    {
        if(epoch!=stamp) { values.Clear(); active.Clear(); stamp=epoch; }
        if(values.TryGetValue(key,out var value)) return value;
        if(!active.Add(key)) throw new InvalidOperationException("Cycle at "+key);
        try { return values[key]=compute(); }
        finally { active.Remove(key); }
    }
}
