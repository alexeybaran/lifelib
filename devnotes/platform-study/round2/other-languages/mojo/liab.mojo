# Round 2: the study's liability toy in Mojo 1.2 (first attempt, written from memory of the language).
# Forms: seq (one loop per policy), memo (memoised recursive cells with a dense cache; the rate path and
# inflation are passed as arguments because a struct holding a reference to a List needs lifetime annotations).
from std.time import perf_counter_ns
from std.sys import argv

@fieldwise_init
struct Rng:
    var x: UInt64

    def u(mut self) -> Float64:
        self.x = self.x * 6364136223846793005 + 1442695040888963407
        return Float64(self.x >> 11) * (1.0 / 9007199254740992.0)

def fmax(a: Float64, b: Float64) -> Float64:
    return b if b > a else a

def fmin(a: Float64, b: Float64) -> Float64:
    return b if b < a else a

def scenario_seq(p: List[List[Float64]], rate: List[Float64], infl: List[Float64], T: Int) -> Float64:
    var n = len(p[0])
    var cf = List[Float64](length=T + 1, fill=0.0)
    for i in range(n):
        var mort = p[3][i]
        var scm = p[2][i]
        var pols: Float64 = 1.0
        var avpp = p[0][i]
        var guar = p[1][i]
        var lapse0 = p[4][i]
        for t in range(1, T + 1):
            mort *= 1.001
            scm = fmax(scm - 1.0, 0.0)
            var sc_rate = 0.07 * scm / 84.0
            var cred = fmax(guar, rate[t] - 0.015)
            var shortfall = fmax(rate[t] - cred - sc_rate, 0.0)
            var lapse_rate = fmin(lapse0 * (1.0 + 20.0 * shortfall), 1.0) / 12.0
            var deaths = pols * mort
            var lapses = (pols - deaths) * lapse_rate
            var expense = pols * 5.0 * infl[t]
            pols = pols - deaths - lapses
            avpp = avpp + avpp * cred / 12.0
            cf[t] += deaths * avpp + lapses * avpp * (1.0 - sc_rate) + expense
    var disc: Float64 = 1.0
    var pv: Float64 = 0.0
    for t in range(1, T + 1):
        disc = disc / (1.0 + rate[t] / 12.0)
        pv = pv + cf[t] * disc
    return pv

struct Cells:
    var av0: Float64
    var guar: Float64
    var sc0: Float64
    var qx: Float64
    var lapse0: Float64
    var tn: Int
    var val: List[Float64]
    var has: List[Bool]

    def __init__(out self, tn: Int):
        self.av0 = 0.0
        self.guar = 0.0
        self.sc0 = 0.0
        self.qx = 0.0
        self.lapse0 = 0.0
        self.tn = tn
        self.val = List[Float64](length=14 * tn, fill=0.0)
        self.has = List[Bool](length=14 * tn, fill=False)

    def reset(mut self):
        for i in range(len(self.has)):
            self.has[i] = False

    def put(mut self, id: Int, t: Int, v: Float64) -> Float64:
        self.val[id * self.tn + t] = v
        self.has[id * self.tn + t] = True
        return v

    def mort_rate(mut self, t: Int) -> Float64:
        if self.has[t]:
            return self.val[t]
        return self.put(0, t, self.qx if t == 0 else self.mort_rate(t - 1) * 1.001)

    def sc_months(mut self, t: Int) -> Float64:
        if self.has[self.tn + t]:
            return self.val[self.tn + t]
        return self.put(1, t, self.sc0 if t == 0 else fmax(self.sc_months(t - 1) - 1.0, 0.0))

    def sc_rate(mut self, t: Int) -> Float64:
        if self.has[2 * self.tn + t]:
            return self.val[2 * self.tn + t]
        return self.put(2, t, 0.07 * self.sc_months(t) / 84.0)

    def cred_rate(mut self, t: Int, rate: List[Float64]) -> Float64:
        if self.has[3 * self.tn + t]:
            return self.val[3 * self.tn + t]
        return self.put(3, t, fmax(self.guar, rate[t] - 0.015))

    def lapse_rate(mut self, t: Int, rate: List[Float64]) -> Float64:
        if self.has[4 * self.tn + t]:
            return self.val[4 * self.tn + t]
        var shortfall = fmax(rate[t] - self.cred_rate(t, rate) - self.sc_rate(t), 0.0)
        return self.put(4, t, fmin(self.lapse0 * (1.0 + 20.0 * shortfall), 1.0) / 12.0)

    def deaths(mut self, t: Int, rate: List[Float64]) -> Float64:
        if self.has[5 * self.tn + t]:
            return self.val[5 * self.tn + t]
        return self.put(5, t, self.pols_if(t - 1, rate) * self.mort_rate(t))

    def lapses(mut self, t: Int, rate: List[Float64]) -> Float64:
        if self.has[6 * self.tn + t]:
            return self.val[6 * self.tn + t]
        return self.put(6, t, (self.pols_if(t - 1, rate) - self.deaths(t, rate)) * self.lapse_rate(t, rate))

    def pols_if(mut self, t: Int, rate: List[Float64]) -> Float64:
        if self.has[7 * self.tn + t]:
            return self.val[7 * self.tn + t]
        if t == 0:
            return self.put(7, t, 1.0)
        return self.put(7, t, self.pols_if(t - 1, rate) - self.deaths(t, rate) - self.lapses(t, rate))

    def interest(mut self, t: Int, rate: List[Float64]) -> Float64:
        if self.has[8 * self.tn + t]:
            return self.val[8 * self.tn + t]
        return self.put(8, t, self.av_pp(t - 1, rate) * self.cred_rate(t, rate) / 12.0)

    def av_pp(mut self, t: Int, rate: List[Float64]) -> Float64:
        if self.has[9 * self.tn + t]:
            return self.val[9 * self.tn + t]
        if t == 0:
            return self.put(9, t, self.av0)
        return self.put(9, t, self.av_pp(t - 1, rate) + self.interest(t, rate))

    def death_benefit(mut self, t: Int, rate: List[Float64]) -> Float64:
        if self.has[10 * self.tn + t]:
            return self.val[10 * self.tn + t]
        return self.put(10, t, self.deaths(t, rate) * self.av_pp(t, rate))

    def surrender_benefit(mut self, t: Int, rate: List[Float64]) -> Float64:
        if self.has[11 * self.tn + t]:
            return self.val[11 * self.tn + t]
        return self.put(11, t, self.lapses(t, rate) * self.av_pp(t, rate) * (1.0 - self.sc_rate(t)))

    def expense(mut self, t: Int, rate: List[Float64], infl: List[Float64]) -> Float64:
        if self.has[12 * self.tn + t]:
            return self.val[12 * self.tn + t]
        return self.put(12, t, self.pols_if(t - 1, rate) * 5.0 * infl[t])

    def net_cf(mut self, t: Int, rate: List[Float64], infl: List[Float64]) -> Float64:
        if self.has[13 * self.tn + t]:
            return self.val[13 * self.tn + t]
        return self.put(13, t, self.death_benefit(t, rate) + self.surrender_benefit(t, rate) + self.expense(t, rate, infl))

def scenario_memo(p: List[List[Float64]], rate: List[Float64], infl: List[Float64], T: Int, mut c: Cells) -> Float64:
    var n = len(p[0])
    var cf = List[Float64](length=T + 1, fill=0.0)
    for i in range(n):
        c.av0 = p[0][i]
        c.guar = p[1][i]
        c.sc0 = p[2][i]
        c.qx = p[3][i]
        c.lapse0 = p[4][i]
        c.reset()
        for t in range(1, T + 1):
            cf[t] += c.net_cf(t, rate, infl)
    var disc: Float64 = 1.0
    var pv: Float64 = 0.0
    for t in range(1, T + 1):
        disc = disc / (1.0 + rate[t] / 12.0)
        pv = pv + cf[t] * disc
    return pv

def main() raises:
    var args = argv()
    var n = Int(args[2])
    var s = Int(args[3])
    var T = Int(args[4])
    var g = Rng(12345)
    for _ in range(2 * n):
        _ = g.u()
    var sq3: Float64 = 1.7320508075688772
    var sq12: Float64 = 0.28867513459481287
    var rates = List[List[Float64]]()
    for _ in range(s):
        var path = List[Float64](length=T + 1, fill=0.0)
        var r: Float64 = 0.03
        path[0] = r
        for t in range(1, T + 1):
            var z = (g.u() + g.u() + g.u() + g.u() - 2.0) * sq3
            r = r + 0.05 * (0.03 - r) / 12.0 + 0.01 * sq12 * z
            path[t] = r
        rates.append(path.copy())
    g = Rng(777)
    var p = List[List[Float64]]()
    for _ in range(5):
        p.append(List[Float64](length=n, fill=0.0))
    for i in range(n):
        p[0][i] = 10000.0 + 90000.0 * g.u()
        p[1][i] = 0.01 + 0.02 * g.u()
        p[2][i] = Float64(Int(g.u() * 84.0))
        p[3][i] = (0.0005 + 0.002 * g.u()) / 12.0
        p[4][i] = 0.03 + 0.05 * g.u()
    var infl = List[Float64](length=T + 1, fill=1.0)
    for t in range(1, T + 1):
        infl[t] = infl[t - 1] * 1.0016515813019202
    var best: Float64 = 1.0e9
    var total: Float64 = 0.0
    for _ in range(6):
        var t0 = perf_counter_ns()
        total = 0.0
        if args[1] == "memo":
            var c = Cells(T + 1)
            for k in range(s):
                total += scenario_memo(p, rates[k], infl, T, c)
        else:
            for k in range(s):
                total += scenario_seq(p, rates[k], infl, T)
        var dt = Float64(perf_counter_ns() - t0) * 1.0e-9
        if dt < best:
            best = dt
    print("mojo-liab-" + String(args[1]) + " N=", n, " S=", s, " T=", T, " threads=1 compute_s=", best, " sum_pv=", total)
