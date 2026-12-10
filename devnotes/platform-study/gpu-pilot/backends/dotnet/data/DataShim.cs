// The two helpers of the task P2 data layer (pilot/dotnet src/Runtime) that DataLayer.cs uses, copied unchanged.
namespace Pilot { public static class Util {
    public static string PyHex(double x)
    {
        if (double.IsNaN(x)) return "nan";
        if (double.IsInfinity(x)) return x > 0 ? "inf" : "-inf";
        long bits = BitConverter.DoubleToInt64Bits(x);
        string sign = bits < 0 ? "-" : "";
        int exp = (int)((bits >> 52) & 0x7FF);
        long mant = bits & 0xFFFFFFFFFFFFFL;
        if (exp == 0 && mant == 0) return sign + "0x0.0p+0";
        int lead = 1;
        int e;
        if (exp == 0) { lead = 0; e = -1022; } else e = exp - 1023;
        return $"{sign}0x{lead}.{mant:x13}p{(e >= 0 ? "+" : "-")}{Math.Abs(e)}";
    }
} }
namespace Pilot.Runtime { public static class Py {
    public static long FloorDiv(long a, long b)
    {
        long q = a / b;
        if ((a % b != 0) && ((a < 0) != (b < 0))) q--;
        return q;
    }

} }
