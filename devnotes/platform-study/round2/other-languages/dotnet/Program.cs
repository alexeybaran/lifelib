// Round 2: the study's liability toy on .NET 10, three forms, same generator and outputs as
// review-experiments/other-languages/LiabSeq.java:
//   seq     one sequential loop per policy (the study's baseline form)
//   blocked time outside, policies inside (the layout review 1 used for its fastest loops)
//   memo    memoised recursive cells with a dense cache (the SEC models' form)
// Usage: Liab seq|blocked|memo N S T THREADS [out.bin]
using System; using System.IO; using System.Diagnostics; using System.Threading.Tasks; using System.Runtime.CompilerServices;

sealed class Cells {
    public double av0, guar, sc0, qx, lapse0; readonly double[] rate, infl; readonly int tn; readonly double[] val; public readonly bool[] has;
    public Cells(double[] rate, double[] infl, int tn) { this.rate = rate; this.infl = infl; this.tn = tn; val = new double[14 * tn]; has = new bool[14 * tn]; }
    [MethodImpl(MethodImplOptions.AggressiveInlining)] static double fmax(double a, double b) => b > a ? b : a;
    [MethodImpl(MethodImplOptions.AggressiveInlining)] static double fmin(double a, double b) => b < a ? b : a;
    double put(int id, int t, double v) { val[id * tn + t] = v; has[id * tn + t] = true; return v; }
    public double mortRate(int t) { if (has[t]) return val[t]; return put(0, t, t == 0 ? qx : mortRate(t - 1) * 1.001); }
    public double scMonths(int t) { if (has[tn + t]) return val[tn + t]; return put(1, t, t == 0 ? sc0 : fmax(scMonths(t - 1) - 1.0, 0.0)); }
    public double scRate(int t) { if (has[2 * tn + t]) return val[2 * tn + t]; return put(2, t, 0.07 * scMonths(t) / 84.0); }
    public double credRate(int t) { if (has[3 * tn + t]) return val[3 * tn + t]; return put(3, t, fmax(guar, rate[t] - 0.015)); }
    public double lapseRate(int t) { if (has[4 * tn + t]) return val[4 * tn + t];
        double shortfall = fmax(rate[t] - credRate(t) - scRate(t), 0.0); return put(4, t, fmin(lapse0 * (1.0 + 20.0 * shortfall), 1.0) / 12.0); }
    public double deaths(int t) { if (has[5 * tn + t]) return val[5 * tn + t]; return put(5, t, polsIf(t - 1) * mortRate(t)); }
    public double lapses(int t) { if (has[6 * tn + t]) return val[6 * tn + t]; return put(6, t, (polsIf(t - 1) - deaths(t)) * lapseRate(t)); }
    public double polsIf(int t) { if (has[7 * tn + t]) return val[7 * tn + t]; return put(7, t, t == 0 ? 1.0 : polsIf(t - 1) - deaths(t) - lapses(t)); }
    public double interest(int t) { if (has[8 * tn + t]) return val[8 * tn + t]; return put(8, t, avPp(t - 1) * credRate(t) / 12.0); }
    public double avPp(int t) { if (has[9 * tn + t]) return val[9 * tn + t]; return put(9, t, t == 0 ? av0 : avPp(t - 1) + interest(t)); }
    public double deathBenefit(int t) { if (has[10 * tn + t]) return val[10 * tn + t]; return put(10, t, deaths(t) * avPp(t)); }
    public double surrenderBenefit(int t) { if (has[11 * tn + t]) return val[11 * tn + t]; return put(11, t, lapses(t) * avPp(t) * (1.0 - scRate(t))); }
    public double expense(int t) { if (has[12 * tn + t]) return val[12 * tn + t]; return put(12, t, polsIf(t - 1) * 5.0 * infl[t]); }
    public double netCf(int t) { if (has[13 * tn + t]) return val[13 * tn + t]; return put(13, t, deathBenefit(t) + surrenderBenefit(t) + expense(t)); }
}

static class Liab {
    static ulong x;
    static double u() { unchecked { x = x * 6364136223846793005UL + 1442695040888963407UL; } return (double)(x >> 11) * (1.0 / 9007199254740992.0); }
    [MethodImpl(MethodImplOptions.AggressiveInlining)] static double fmax(double a, double b) => b > a ? b : a;
    [MethodImpl(MethodImplOptions.AggressiveInlining)] static double fmin(double a, double b) => b < a ? b : a;

    static double[][] Scenario(string form, double[][] p, double[] rate, int T) {
        int n = p[0].Length; var infl = new double[T + 1]; infl[0] = 1.0;
        for (int t = 1; t <= T; t++) infl[t] = infl[t - 1] * 1.0016515813019202;
        var cf = new double[T + 1]; var av = new double[T + 1];
        if (form == "seq") {
            for (int i = 0; i < n; i++) {
                double mort = p[3][i], scm = p[2][i], pols = 1.0, avpp = p[0][i], guar = p[1][i], lapse0 = p[4][i];
                for (int t = 1; t <= T; t++) {
                    mort *= 1.001; scm = fmax(scm - 1.0, 0.0);
                    double scRate = 0.07 * scm / 84.0, cred = fmax(guar, rate[t] - 0.015);
                    double shortfall = fmax(rate[t] - cred - scRate, 0.0);
                    double lapseRate = fmin(lapse0 * (1.0 + 20.0 * shortfall), 1.0) / 12.0;
                    double deaths = pols * mort, lapses = (pols - deaths) * lapseRate, expense = pols * 5.0 * infl[t];
                    pols = pols - deaths - lapses; avpp = avpp + avpp * cred / 12.0;
                    cf[t] += deaths * avpp + lapses * avpp * (1.0 - scRate) + expense; av[t] += pols * avpp;
                }
            }
        } else if (form == "blocked") {
            var mort = (double[])p[3].Clone(); var scm = (double[])p[2].Clone(); var pols = new double[n]; Array.Fill(pols, 1.0); var avpp = (double[])p[0].Clone();
            double[] guar = p[1], lapse0 = p[4];
            for (int t = 1; t <= T; t++) {
                double r = rate[t], inf = infl[t], c = 0.0, a = 0.0;
                for (int i = 0; i < n; i++) {
                    double m = mort[i] * 1.001; mort[i] = m; double s = fmax(scm[i] - 1.0, 0.0); scm[i] = s;
                    double scRate = 0.07 * s / 84.0, cred = fmax(guar[i], r - 0.015);
                    double shortfall = fmax(r - cred - scRate, 0.0);
                    double lapseRate = fmin(lapse0[i] * (1.0 + 20.0 * shortfall), 1.0) / 12.0;
                    double pl = pols[i], deaths = pl * m, lapses = (pl - deaths) * lapseRate, expense = pl * 5.0 * inf;
                    pl = pl - deaths - lapses; pols[i] = pl; double ap = avpp[i]; ap = ap + ap * cred / 12.0; avpp[i] = ap;
                    c += deaths * ap + lapses * ap * (1.0 - scRate) + expense; a += pl * ap;
                }
                cf[t] = c; av[t] = a;
            }
        } else {
            var c = new Cells(rate, infl, T + 1);
            for (int i = 0; i < n; i++) {
                c.av0 = p[0][i]; c.guar = p[1][i]; c.sc0 = p[2][i]; c.qx = p[3][i]; c.lapse0 = p[4][i];
                Array.Clear(c.has);
                for (int t = 1; t <= T; t++) { cf[t] += c.netCf(t); av[t] += c.polsIf(t) * c.avPp(t); }
            }
        }
        double disc = 1.0, pv = 0.0; var pvs = new double[T]; var cfo = new double[T];
        for (int t = 1; t <= T; t++) { disc = disc / (1.0 + rate[t] / 12.0); pv = pv + cf[t] * disc; pvs[t - 1] = pv; cfo[t - 1] = cf[t]; }
        return new[] { cfo, pvs };
    }

    static void Main(string[] a) {
        string form = a[0]; int n = int.Parse(a[1]), s = int.Parse(a[2]), T = int.Parse(a[3]), threads = int.Parse(a[4]);
        var sw0 = Stopwatch.StartNew();
        x = 12345; for (int i = 0; i < n; i++) { u(); u(); }
        double sq3 = Math.Sqrt(3.0), sq12 = Math.Sqrt(1.0 / 12.0); var rates = new double[s][];
        for (int k = 0; k < s; k++) { var path = new double[T + 1]; double r = 0.03; path[0] = r; for (int t = 1; t <= T; t++) { double z = (u() + u() + u() + u() - 2.0) * sq3; r = r + 0.05 * (0.03 - r) / 12.0 + 0.01 * sq12 * z; path[t] = r; } rates[k] = path; }
        x = 777; var p = new double[5][]; for (int j = 0; j < 5; j++) p[j] = new double[n];
        for (int i = 0; i < n; i++) { p[0][i] = 10000.0 + 90000.0 * u(); p[1][i] = 0.01 + 0.02 * u(); p[2][i] = (double)(long)(u() * 84.0); p[3][i] = (0.0005 + 0.002 * u()) / 12.0; p[4][i] = 0.03 + 0.05 * u(); }
        var res = new double[s][][]; double best = 1e9, first = 0;
        var po = new ParallelOptions { MaxDegreeOfParallelism = threads };
        for (int rep = 0; rep < 8; rep++) {
            var sw = Stopwatch.StartNew();
            if (threads == 1) for (int k = 0; k < s; k++) res[k] = Scenario(form, p, rates[k], T);
            else Parallel.For(0, s, po, k => { res[k] = Scenario(form, p, rates[k], T); });
            double dt = sw.Elapsed.TotalSeconds; if (rep == 0) first = dt; best = Math.Min(best, dt);
        }
        Console.WriteLine($"dotnet-liab-{form} N={n} S={s} T={T} threads={threads} compute_s={best:F4} first_run_s={first:F4} ns_per_variable_value={best * 1e9 / ((double)n * s * T * 19):F3} gc_gen0={GC.CollectionCount(0)} peak_MB={Process.GetCurrentProcess().PeakWorkingSet64 >> 20}");
        if (a.Length > 5) { using var f = new BinaryWriter(File.Create(a[5])); for (int o = 0; o < 2; o++) for (int k = 0; k < s; k++) foreach (var v in res[k][o]) f.Write(v); }
    }
}
