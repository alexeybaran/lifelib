namespace NativeStudy;

[AttributeUsage(AttributeTargets.Method)]
public sealed class CellAttribute(string name) : Attribute
{
    public string Name { get; }=name;
}

// A finite model domain from a named integer assumption and an inclusive minimum.
[AttributeUsage(AttributeTargets.Parameter)]
public sealed class FiniteKeyAttribute(string maximumAssumption, long minimum, int scale = 1,
    string memberCount = "", string memberAt = "", string clock = "") : Attribute
{
    public string MaximumAssumption { get; } = maximumAssumption;
    public long Minimum { get; } = minimum;
    public int Scale { get; } = scale;
    public string MemberCount { get; } = memberCount;
    public string MemberAt { get; } = memberAt;
    public string Clock { get; } = clock;
}

public abstract class PolicyProjection
{
    protected int PolicyRow;
    protected long Epoch = 1;
    public long CacheHits { get; protected set; }
    public long CacheMisses { get; protected set; }
    public void Reset(int row)
    {
        Epoch = checked(Epoch + 1);
        PolicyRow = row;
        ResetCaches();
    }
    protected virtual void ResetCaches() { }
    public abstract long Run(int months,Span<double> output,Span<long> diagnostics);
    public virtual long ProjectionLength() => throw new NotSupportedException("Worker does not expose a projection length");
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

// Sparse keys preserve their declared C# type, including every tuple component.
// A recursive fill can grow the dictionary, so callers never hold a ref to an entry.
public sealed class SparseMemo<K, V> where K : struct
{
    private readonly Dictionary<K, (bool Ready, V Value)> entries = new();
    private long epoch;

    public bool TryRead(long nextEpoch, K key, out V value)
    {
        if (epoch != nextEpoch)
        {
            entries.Clear();
            epoch = nextEpoch;
        }
        if (entries.TryGetValue(key, out var entry))
        {
            if (!entry.Ready) throw new InvalidOperationException($"Cycle at {key}");
            value = entry.Value;
            return true;
        }
        entries.Add(key, default);
        value = default!;
        return false;
    }

    public void Set(K key, V value) => entries[key] = (true, value);
    public void Cancel(K key) => entries.Remove(key);
}

// Only the miss path touches this side table. Pilot.Runtime.MemoF/MemoL
// reserve a NaN payload and Int64.MinValue, both legal native return values.
// Preserve such results without misreporting a hit on an uncomputed entry.
// Like the pilot caches, an instance is owned by a single projection worker.
public sealed class DemandGuard<T>(int slots) where T : struct
{
    private readonly bool[] active = new bool[slots];
    private Dictionary<int,T>? reserved;
    public long Epoch { get; private set; }

    public void Reset(long epoch)
    {
        reserved?.Clear();
        Epoch = epoch;
    }

    public bool TryReservedOrBegin(int slot, string cell, out T value)
    {
        if (reserved is not null && reserved.TryGetValue(slot, out value)) return true;
        if (active[slot]) throw new InvalidOperationException($"Cycle at {cell}/{slot}");
        active[slot] = true;
        value = default;
        return false;
    }

    public void SaveReserved(int slot, T value) => (reserved ??= new())[slot] = value;
    public void End(int slot) => active[slot] = false;
}
