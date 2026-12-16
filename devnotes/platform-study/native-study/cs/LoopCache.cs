using System.Runtime.CompilerServices;

namespace NativeStudy;

// The compiler selects a layout per Cell. A tag names the exact invocation,
// including the logical month and any stage or subaccount keys.
public struct LoopCache<T> where T : unmanaged
{
    public struct Slot
    {
        public T Value;
        public long Epoch;
        public long A, B, C;
    }

    private Slot[]? slots;

    [MethodImpl(MethodImplOptions.AggressiveInlining)]
    public ref Slot ForMonth(long month) => ref (slots ??= new Slot[64])[(int)month & 63];

    [MethodImpl(MethodImplOptions.AggressiveInlining)]
    public ref Slot ForKey(long a, long b) => ref (slots ??= new Slot[1024])[((int)a & 63) * 16 + ((int)b & 15)];

    [MethodImpl(MethodImplOptions.AggressiveInlining)]
    public ref Slot ForKey(long a, long b, long c) => ref (slots ??= new Slot[16384])[
        ((int)a & 63) * 256 + ((int)b & 15) * 16 + ((int)c & 15)];
}

public struct RecursiveMemo<T> where T : unmanaged
{
    public struct Entry
    {
        public T Value;
        public long Epoch;
    }

    private Entry[]? entries;

    [MethodImpl(MethodImplOptions.AggressiveInlining)]
    public ref Entry At(int index, int width) => ref (entries ??= new Entry[width])[index];
}
