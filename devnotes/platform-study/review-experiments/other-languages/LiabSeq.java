// Review experiment: the study's liability toy as one sequential loop per policy (as liab_direct.rs
// `seq`) and as memoised recursive cells with a dense cache (as `memo`), on the JVM.
// Usage: java LiabSeq.java seq|memo N S T THREADS [out.bin]
import java.io.*; import java.nio.*; import java.util.stream.IntStream;

public class LiabSeq {
    static long x;
    static double u() { x = x * 6364136223846793005L + 1442695040888963407L; return (double) (x >>> 11) * (1.0 / 9007199254740992.0); }
    static double fmax(double a, double b) { return b > a ? b : a; }
    static double fmin(double a, double b) { return b < a ? b : a; }

    static final class Cells {
        double av0, guar, sc0, qx, lapse0; final double[] rate, infl; final int tn; final double[] val; final boolean[] has;
        Cells(double[] rate, double[] infl, int tn) { this.rate = rate; this.infl = infl; this.tn = tn; val = new double[14 * tn]; has = new boolean[14 * tn]; }
        double get(int id, int t) { return val[id * tn + t]; }
        double put(int id, int t, double v) { val[id * tn + t] = v; has[id * tn + t] = true; return v; }
        double mortRate(int t) { if (has[t]) return val[t]; return put(0, t, t == 0 ? qx : mortRate(t - 1) * 1.001); }
        double scMonths(int t) { if (has[tn + t]) return val[tn + t]; return put(1, t, t == 0 ? sc0 : fmax(scMonths(t - 1) - 1.0, 0.0)); }
        double scRate(int t) { if (has[2 * tn + t]) return val[2 * tn + t]; return put(2, t, 0.07 * scMonths(t) / 84.0); }
        double credRate(int t) { if (has[3 * tn + t]) return val[3 * tn + t]; return put(3, t, fmax(guar, rate[t] - 0.015)); }
        double lapseRate(int t) { if (has[4 * tn + t]) return val[4 * tn + t];
            double shortfall = fmax(rate[t] - credRate(t) - scRate(t), 0.0); return put(4, t, fmin(lapse0 * (1.0 + 20.0 * shortfall), 1.0) / 12.0); }
        double deaths(int t) { if (has[5 * tn + t]) return val[5 * tn + t]; return put(5, t, polsIf(t - 1) * mortRate(t)); }
        double lapses(int t) { if (has[6 * tn + t]) return val[6 * tn + t]; return put(6, t, (polsIf(t - 1) - deaths(t)) * lapseRate(t)); }
        double polsIf(int t) { if (has[7 * tn + t]) return val[7 * tn + t]; return put(7, t, t == 0 ? 1.0 : polsIf(t - 1) - deaths(t) - lapses(t)); }
        double interest(int t) { if (has[8 * tn + t]) return val[8 * tn + t]; return put(8, t, avPp(t - 1) * credRate(t) / 12.0); }
        double avPp(int t) { if (has[9 * tn + t]) return val[9 * tn + t]; return put(9, t, t == 0 ? av0 : avPp(t - 1) + interest(t)); }
        double deathBenefit(int t) { if (has[10 * tn + t]) return val[10 * tn + t]; return put(10, t, deaths(t) * avPp(t)); }
        double surrenderBenefit(int t) { if (has[11 * tn + t]) return val[11 * tn + t]; return put(11, t, lapses(t) * avPp(t) * (1.0 - scRate(t))); }
        double expense(int t) { if (has[12 * tn + t]) return val[12 * tn + t]; return put(12, t, polsIf(t - 1) * 5.0 * infl[t]); }
        double netCf(int t) { if (has[13 * tn + t]) return val[13 * tn + t]; return put(13, t, deathBenefit(t) + surrenderBenefit(t) + expense(t)); }
    }

    static double[][] scenario(boolean memo, double[][] p, double[] rate, int T) {
        int n = p[0].length; double[] infl = new double[T + 1]; infl[0] = 1.0;
        for (int t = 1; t <= T; t++) infl[t] = infl[t - 1] * 1.0016515813019202;
        double[] cf = new double[T + 1], av = new double[T + 1];
        if (!memo) {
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
        } else {
            Cells c = new Cells(rate, infl, T + 1);
            for (int i = 0; i < n; i++) {
                c.av0 = p[0][i]; c.guar = p[1][i]; c.sc0 = p[2][i]; c.qx = p[3][i]; c.lapse0 = p[4][i];
                java.util.Arrays.fill(c.has, false);
                for (int t = 1; t <= T; t++) { cf[t] += c.netCf(t); av[t] += c.polsIf(t) * c.avPp(t); }
            }
        }
        double disc = 1.0, pv = 0.0; double[] pvs = new double[T], cfo = new double[T];
        for (int t = 1; t <= T; t++) { disc = disc / (1.0 + rate[t] / 12.0); pv = pv + cf[t] * disc; pvs[t - 1] = pv; cfo[t - 1] = cf[t]; }
        return new double[][] { cfo, pvs };
    }

    public static void main(String[] a) throws Exception {
        boolean memo = a[0].equals("memo"); int n = Integer.parseInt(a[1]), s = Integer.parseInt(a[2]), T = Integer.parseInt(a[3]), threads = Integer.parseInt(a[4]);
        x = 12345; double[] tenors = { 24, 60, 120, 240, 360 };
        for (int i = 0; i < n; i++) { u(); u(); }
        double sq3 = Math.sqrt(3.0), sq12 = Math.sqrt(1.0 / 12.0); double[][] rates = new double[s][T + 1];
        for (double[] path : rates) { double r = 0.03; path[0] = r; for (int t = 1; t <= T; t++) { double z = (u() + u() + u() + u() - 2.0) * sq3; r = r + 0.05 * (0.03 - r) / 12.0 + 0.01 * sq12 * z; path[t] = r; } }
        x = 777; double[][] p = new double[5][n];
        for (int i = 0; i < n; i++) { p[0][i] = 10000.0 + 90000.0 * u(); p[1][i] = 0.01 + 0.02 * u(); p[2][i] = (double) (long) (u() * 84.0); p[3][i] = (0.0005 + 0.002 * u()) / 12.0; p[4][i] = 0.03 + 0.05 * u(); }
        System.setProperty("java.util.concurrent.ForkJoinPool.common.parallelism", String.valueOf(threads));
        double[][][] res = new double[s][][]; double best = 1e9, first = 0;
        for (int rep = 0; rep < 6; rep++) {
            long t0 = System.nanoTime();
            if (threads == 1) for (int k = 0; k < s; k++) res[k] = scenario(memo, p, rates[k], T);
            else { final double[][][] rr = res; IntStream.range(0, s).parallel().forEach(k -> rr[k] = scenario(memo, p, rates[k], T)); }
            double dt = (System.nanoTime() - t0) * 1e-9; if (rep == 0) first = dt; best = Math.min(best, dt);
        }
        System.out.printf("java-liab-%s N=%d S=%d T=%d threads=%d compute_s=%.4f first_run_s=%.4f ns_per_variable_value=%.3f%n", a[0], n, s, T, threads, best, first, best * 1e9 / ((double) n * s * T * 19));
        if (a.length > 5) { ByteBuffer bb = ByteBuffer.allocate(2 * s * T * 8).order(ByteOrder.LITTLE_ENDIAN);
            for (int o = 0; o < 2; o++) for (int k = 0; k < s; k++) for (double v : res[k][o]) bb.putDouble(v);
            try (FileOutputStream f = new FileOutputStream(a[5])) { f.write(bb.array()); } }
    }
}
