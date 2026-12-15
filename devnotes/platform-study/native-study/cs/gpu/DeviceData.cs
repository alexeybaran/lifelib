using ILGPU;
using ILGPU.Algorithms;
using ILGPU.Runtime;

namespace NativeStudy.Device;

public readonly struct DeviceTable<T>(ArrayView<T> values, Index3D shape, Index3D strides) where T : unmanaged
{
    public T this[long index] => values[(int)index];
    public int Size(int axis) => axis == 0 ? shape.X : axis == 1 ? shape.Y : shape.Z;
    public int Stride(int axis) => axis == 0 ? strides.X : axis == 1 ? strides.Y : strides.Z;
}

public sealed class Buffers(Accelerator accelerator) : IDisposable
{
    private readonly List<IDisposable> allocations = [];
    public long Bytes { get; private set; }

    public MemoryBuffer1D<T, Stride1D.Dense> Allocate<T>(int count) where T : unmanaged
    {
        var buffer = accelerator.Allocate1D<T>(count);
        Bytes += (long)System.Runtime.InteropServices.Marshal.SizeOf<T>() * count;
        allocations.Add(buffer);
        return buffer;
    }

    public ArrayView<T> Copy<T>(T[] data) where T : unmanaged
    {
        var buffer = Allocate<T>(data.Length);
        buffer.CopyFromCPU(data);
        return buffer.View;
    }

    public DeviceTable<T> Table<T>(Table<T> table) where T : unmanaged =>
        new(Copy(table.Values.ToArray()), new(table.Size(0), table.Size(1), table.Size(2)),
            new(table.Stride(0), table.Stride(1), table.Stride(2)));

    public DeviceTable<float> SingleTable(Table<double> table) =>
        new(Copy(Array.ConvertAll(table.Values.ToArray(), x => (float)x)), new(table.Size(0), table.Size(1), table.Size(2)),
            new(table.Stride(0), table.Stride(1), table.Stride(2)));

    public void Dispose()
    {
        foreach (var item in allocations.AsEnumerable().Reverse()) item.Dispose();
    }
}

public static class DeviceMath
{
    public static double Round(double value, int digits)
    {
        double scale = XMath.Pow(10.0, digits);
        return XMath.Round(value * scale) / scale;
    }
    public static float Round(float value, int digits)
    {
        float scale = XMath.Pow(10f, digits);
        return XMath.Round(value * scale) / scale;
    }
}

public readonly record struct Span(int First, int Last, int FirstOutput, int LastOutput, int HorizonStep, int Horizon);

public sealed record Instructions(FormulaStep[] Steps, ReadSlot[] Reads, OutputSlot[] Outputs, Span[] Spans, int Slots)
{
    public static Instructions Flatten(Plan[] plans)
    {
        var steps = new List<FormulaStep>();
        var reads = new List<ReadSlot>();
        var outputs = new List<OutputSlot>();
        var spans = new List<Span>();
        foreach (var plan in plans)
        {
            int read = reads.Count, step = steps.Count, output = outputs.Count;
            reads.AddRange(plan.Reads);
            steps.AddRange(plan.Steps.Select(s => s with { ReadStart = s.ReadStart + read, ReadEnd = s.ReadEnd + read }));
            outputs.AddRange(plan.Outputs.Select(s => s with { AtStep = s.AtStep + step }));
            spans.Add(new(step, steps.Count, output, outputs.Count, step + plan.HorizonStep, plan.Horizon));
        }
        return new(steps.ToArray(), reads.ToArray(), outputs.ToArray(), spans.ToArray(), plans.Max(x => x.Slots));
    }
}
