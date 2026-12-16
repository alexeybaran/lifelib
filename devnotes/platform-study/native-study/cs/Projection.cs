using System.Runtime.CompilerServices;

namespace NativeStudy;

[AttributeUsage(AttributeTargets.Method)]
public sealed class CellAttribute(string name) : Attribute
{
    public string Name { get; } = name;
}

public readonly record struct CellKey(int Cell, int A = 0, int B = 0, int C = 0);

public sealed class ReplanRequired : Exception;

public abstract class PolicyProjection
{
    public int PolicyRow { get; private set; }
    private readonly Dictionary<CellKey, double> memo = new();
    private readonly HashSet<CellKey> active = new();
    private PlanBuilder? recorder;
    private Plan? plan;
    private double[] scratch = [];
    private int read, limit;
    private int denseWidth;
    private double[] denseValues = [];
    private int[] denseEpoch = [];
    private int epoch;
    public abstract int CellCount { get; }

    public void ConfigureCache(int months, bool dense)
    {
        if (!dense) return;
        denseWidth = checked(months + 1);
        denseValues = new double[checked(CellCount * denseWidth)];
        denseEpoch = new int[denseValues.Length];
        epoch = 1;
    }

    public abstract double Evaluate(CellKey key);
    public abstract int Resolve(string name);
    public virtual void ProjectCompiled(int months, Span<double> output, bool accumulate = false) =>
        throw new InvalidOperationException("The selected assembly has no compiled month loop");
    protected long LoopEpoch { get; private set; }
    private readonly Dictionary<CellKey, object> collisionValues = new();
    private readonly HashSet<CellKey> collisionActive = new();
    public long CollisionReads { get; private set; }
    protected T RecoverCollision<T>(CellKey key, Func<T> evaluate) where T : unmanaged
    {
        CollisionReads++;
        if (collisionValues.TryGetValue(key, out var saved)) return (T)saved;
        if (!collisionActive.Add(key)) throw DependencyCycle(key.ToString());
        try
        {
            T value = evaluate();
            collisionValues.Add(key, value);
            return value;
        }
        finally { collisionActive.Remove(key); }
    }
    protected static InvalidOperationException DependencyCycle(string cell) =>
        new($"Cell dependency cycle or overlapping history slot at {cell}");

    public void Reset(int row)
    {
        PolicyRow = row;
        if (++epoch == int.MaxValue) { Array.Clear(denseEpoch); epoch = 1; }
        LoopEpoch++;
        memo.Clear();
        active.Clear();
        collisionValues.Clear();
        collisionActive.Clear();
        recorder = null;
        plan = null;
    }

    public static double MonthlyEffectiveRate(double rate) => double.ExpM1(double.LogP1(rate) / 12.0);

    public static long PeriodIndex(long month, long period) =>
        Math.DivRem(month, period, out var remainder) - (remainder < 0 ? 1 : 0);

    public static long MonthInPeriod(long month, long period)
    {
        var offset = month % period;
        return offset < 0 ? offset + period : offset;
    }

    [MethodImpl(MethodImplOptions.AggressiveInlining)]
    protected double Read(CellKey key)
    {
        if (plan is { } replay)
        {
            if (read >= limit || replay.Reads[read].Key != key) throw new ReplanRequired();
            return scratch[replay.Reads[read++].Slot];
        }
        if ((uint)key.A < (uint)denseWidth && key.B == 0 && key.C == 0)
            return ReadDense(key, key.Cell * denseWidth + key.A);
        if (memo.TryGetValue(key, out var value))
        {
            recorder?.Observe(key);
            return value;
        }
        if (!active.Add(key)) throw new InvalidOperationException($"Cell dependency cycle at {key}");
        recorder?.Begin();
        try
        {
            value = Evaluate(key);
            memo.Add(key, value);
            recorder?.End(key);
            return value;
        }
        finally
        {
            active.Remove(key);
        }
    }

    private double ReadDense(CellKey key, int slot)
    {
        int state = denseEpoch[slot];
        if (state == epoch)
        {
            recorder?.Observe(key);
            return denseValues[slot];
        }
        if (state == -epoch) throw new InvalidOperationException($"Cell dependency cycle at {key}");
        denseEpoch[slot] = -epoch;
        recorder?.Begin();
        try
        {
            double value = Evaluate(key);
            denseValues[slot] = value;
            denseEpoch[slot] = epoch;
            recorder?.End(key);
            return value;
        }
        catch
        {
            denseEpoch[slot] = 0;
            throw;
        }
    }

    public double Query(CellKey key) => Read(key);

    public Plan Record(CellKey length, CellKey[] roots, int months)
    {
        var builder = new PlanBuilder();
        recorder = builder;
        try
        {
            int horizon = checked((int)Read(length));
            if (horizon < 0 || horizon > months) throw new InvalidOperationException($"Invalid horizon {horizon}");
            for (int t = 0; t < horizon; t++)
                foreach (var root in roots)
                    Read(root with { A = t });
            return builder.Build(horizon, roots.Length);
        }
        finally { recorder = null; }
    }

    public void Project(CellKey length, CellKey[] roots, int months, Span<double> output)
    {
        int horizon = checked((int)Read(length));
        if (horizon < 0 || horizon > months) throw new InvalidOperationException($"Invalid horizon {horizon}");
        for (int t = 0; t < horizon; t++)
            for (int q = 0; q < roots.Length; q++)
                output[q * months + t] = Read(roots[q] with { A = t });
    }

    public void Replay(Plan bookPlan, int months, Span<double> output)
    {
        if (scratch.Length < bookPlan.Slots) scratch = new double[bookPlan.Slots];
        plan = bookPlan;
        int terminal = 0;
        try
        {
            // Terminal writes occur immediately after their source is available. The same
            // physical slot can serve later keys once its final use has passed.
            for (int i = 0; i < bookPlan.Steps.Length; i++)
            {
                var step = bookPlan.Steps[i];
                read = step.ReadStart;
                limit = step.ReadEnd;
                double value = Evaluate(step.Key);
                if (read != limit) throw new ReplanRequired();
                scratch[step.Slot] = value;
                if (i == bookPlan.HorizonStep && value != bookPlan.Horizon)
                    throw new ReplanRequired();
                while (terminal < bookPlan.Outputs.Length && bookPlan.Outputs[terminal].AtStep == i)
                {
                    var item = bookPlan.Outputs[terminal++];
                    output[item.Quantity * months + item.Month] = scratch[item.Slot];
                }
            }
        }
        finally { plan = null; }
    }
}

public readonly record struct ReadSlot(CellKey Key, int Slot);
public readonly record struct FormulaStep(CellKey Key, int Slot, int ReadStart, int ReadEnd);
public readonly record struct OutputSlot(int AtStep, int Slot, int Month, int Quantity);
public sealed record Plan(FormulaStep[] Steps, ReadSlot[] Reads, OutputSlot[] Outputs, int Slots, int HorizonStep, int Horizon);

internal sealed class PlanBuilder
{
    private sealed record Step(CellKey Key, List<int> Reads);
    private readonly List<Step> steps = [];
    private readonly Dictionary<CellKey, int> known = new();
    private readonly Stack<List<int>> stack = new();
    private readonly List<(int AtStep, int Result)> reporting = [];

    public void Begin() => stack.Push([]);
    public void End(CellKey key)
    {
        known.Add(key, steps.Count);
        steps.Add(new(key, stack.Pop()));
        Observe(key);
    }
    public void Observe(CellKey key)
    {
        int slot = known[key];
        if (stack.TryPeek(out List<int>? children)) children.Add(slot);
        else reporting.Add((steps.Count - 1, slot));
    }
    public Plan Build(int months, int quantities)
    {
        if (reporting.Count != 1 + months * quantities) throw new InvalidOperationException("Incomplete trace");
        var lastUse = Enumerable.Range(0, steps.Count).ToArray();
        for (int i = 0; i < steps.Count; i++)
            foreach (int dep in steps[i].Reads)
                lastUse[dep] = i;
        foreach (var (time, dep) in reporting) lastUse[dep] = Math.Max(lastUse[dep], time);

        var expiry = new List<int>[steps.Count];
        for (int i = 0; i < steps.Count; i++)
            (expiry[lastUse[i]] ??= []).Add(i);
        var slots = new int[steps.Count];
        var free = new Stack<int>();
        var reads = new List<ReadSlot>();
        var code = new List<FormulaStep>(steps.Count);
        int next = 0;
        for (int i = 0; i < steps.Count; i++)
        {
            slots[i] = free.TryPop(out int reuse) ? reuse : next++;
            int offset = reads.Count;
            foreach (int dep in steps[i].Reads) reads.Add(new(steps[dep].Key, slots[dep]));
            code.Add(new(steps[i].Key, slots[i], offset, reads.Count));
            if (expiry[i] is { } expires)
                foreach (int dep in expires) free.Push(slots[dep]);
        }
        var outputs = reporting.Skip(1).Select((v, i) =>
            new OutputSlot(v.AtStep, slots[v.Result], i / quantities, i % quantities)).ToArray();
        return new(code.ToArray(), reads.ToArray(), outputs, next, reporting[0].Result, months);
    }
}
