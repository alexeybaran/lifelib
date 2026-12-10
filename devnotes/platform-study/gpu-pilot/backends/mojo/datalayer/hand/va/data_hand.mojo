# VA_US_SEC: the Data values not translated automatically (per-model code, task P2). Each function mirrors the
# Data Cell of the same name (Data/__init__.py); the input checks of those Cells are not reproduced.
from dl import *
from dataref import *


# ---- fund sets (fund_table.csv, in file order: numbering by first appearance)
def _fund(dir: String) raises -> Csv:
    return Csv(dir + "/" + fund_file)


def _fund_arr(dir: String, col: String) raises -> DVal:
    var c = _fund(dir)
    var keys = c.s("fund_set")
    var subs = c.i("sub_id")
    var v = c.f(col)
    var g = appearance_unique(keys)
    var w = read_last_sub_id + 1
    var d = full_f(len(g) + 1, w, nan())
    for j in range(len(keys)):
        if subs[j] >= 1 and subs[j] < w:
            d.f[number_of(g, keys[j]) * w + subs[j]] = v[j]
    return d^


def hand_alloc_array(dir: String, mp: Csv) raises -> DVal:
    return _fund_arr(dir, "alloc")


def hand_fund_expense_array(dir: String, mp: Csv) raises -> DVal:
    return _fund_arr(dir, "fund_expense")


def hand_fund_held(dir: String, mp: Csv) raises -> DVal:
    var c = _fund(dir)
    var keys = c.s("fund_set")
    var subs = c.i("sub_id")
    var g = appearance_unique(keys)
    var w = read_last_sub_id + 1
    var d = DVal(3, [len(g) + 1, w])
    for j in range(len(keys)):
        if subs[j] >= 1 and subs[j] < w:
            d.i[number_of(g, keys[j]) * w + subs[j]] = 1
    return d^


def hand_fund_set_number(dir: String, mp: Csv) raises -> DVal:
    return group_numbers(appearance_unique(_fund(dir).s("fund_set")), mp.s("fund_set"))


def hand_fund_sub_count(dir: String, mp: Csv) raises -> DVal:
    var keys = _fund(dir).s("fund_set")
    var g = appearance_unique(keys)
    var d = DVal(3, [len(g) + 1])
    for j in range(len(keys)):
        d.i[number_of(g, keys[j])] += 1
    return d^


def hand_fund_sub_id_last(dir: String, mp: Csv) raises -> DVal:
    var c = _fund(dir)
    var keys = c.s("fund_set")
    var subs = c.i("sub_id")
    var g = appearance_unique(keys)
    var d = DVal(3, [len(g) + 1])
    for j in range(len(keys)):
        var n = number_of(g, keys[j])
        if subs[j] > d.i[n]:
            d.i[n] = subs[j]
    return d^


def hand_fund_sub_ids(dir: String, mp: Csv) raises -> DVal:
    var c = _fund(dir)
    var keys = c.s("fund_set")
    var subs = c.i("sub_id")
    var g = appearance_unique(keys)
    var last = read_last_sub_id
    var d = DVal(3, [len(g) + 1, last])
    for k in range(len(d.i)):
        d.i[k] = -1
    var filled = List[Int](length=len(g) + 1, fill=0)
    for j in range(len(keys)):
        var n = number_of(g, keys[j])
        if subs[j] >= 1 and subs[j] <= last:
            d.i[n * last + filled[n]] = subs[j]
            filled[n] += 1
    return d^


# ---- CDSC scales (sorted by schedule, completed years)
def _cdsc(dir: String, mut keys: List[String], mut years: List[Int], mut rate: List[Float64]) raises:
    var c = Csv(dir + "/" + cdsc_file)
    var k = c.s("cdsc_schedule")
    var y = c.i("completed_years")
    var p = sort_perm(k, y, List[Int]())
    keys = take_s(k, p)
    years = take_i(y, p)
    rate = take_f(c.f("surr_charge_rate"), p)


def hand_cdsc_last_years(dir: String, mp: Csv) raises -> DVal:
    var k = List[String](); var y = List[Int](); var r = List[Float64]()
    _cdsc(dir, k, y, r)
    var g = appearance_unique(k)
    var d = DVal(3, [len(g) + 1])
    for j in range(len(k)):
        var n = number_of(g, k[j])
        if y[j] > d.i[n]:
            d.i[n] = y[j]
    return d^


def hand_cdsc_number(dir: String, mp: Csv) raises -> DVal:
    var k = List[String](); var y = List[Int](); var r = List[Float64]()
    _cdsc(dir, k, y, r)
    return group_numbers(appearance_unique(k), mp.s("cdsc_schedule"))


def hand_surr_charge_rate_array(dir: String, mp: Csv) raises -> DVal:
    var k = List[String](); var y = List[Int](); var r = List[Float64]()
    _cdsc(dir, k, y, r)
    var g = appearance_unique(k)
    var last = read_last_mth // 12
    var d = full_f(len(g) + 1, last + 1, nan())
    for j in range(len(k)):
        if y[j] >= 0 and y[j] <= last:
            d.f[number_of(g, k[j]) * (last + 1) + y[j]] = r[j]
    return d^


# ---- rate scenarios (sorted by scenario, t)
def _rate(dir: String, col: String, mut keys: List[String], mut t: List[Int], mut v: List[Float64]) raises:
    var c = Csv(dir + "/" + rate_scenario_file)
    var k = c.s("scenario_id")
    var m = c.i("t")
    var p = sort_perm(k, m, List[Int]())
    keys = take_s(k, p)
    t = take_i(m, p)
    v = take_f(c.f(col), p)


def hand_cmt10_array(dir: String, mp: Csv) raises -> DVal:
    var k = List[String](); var t = List[Int](); var v = List[Float64]()
    _rate(dir, "cmt10", k, t, v)
    return hold_rows(k, t, v, appearance_unique(k), read_last_mth, nan(), nan())


def hand_vix_sq_array(dir: String, mp: Csv) raises -> DVal:
    var k = List[String](); var t = List[Int](); var v = List[Float64]()
    _rate(dir, "vix_sq", k, t, v)
    return hold_rows(k, t, v, appearance_unique(k), read_last_mth, nan(), nan())


def hand_rate_first_mths(dir: String, mp: Csv) raises -> DVal:
    var k = List[String](); var t = List[Int](); var v = List[Float64]()
    _rate(dir, "cmt10", k, t, v)
    var g = appearance_unique(k)
    var d = DVal(3, [len(g) + 1])
    for s in range(len(d.i)):
        d.i[s] = read_last_mth + 1
    for j in range(len(k)):
        var n = number_of(g, k[j])
        if t[j] < d.i[n]:
            d.i[n] = t[j]
    return d^


def hand_rate_scenario_number(dir: String, mp: Csv) raises -> DVal:
    var k = List[String](); var t = List[Int](); var v = List[Float64]()
    _rate(dir, "cmt10", k, t, v)
    return group_numbers(appearance_unique(k), mp.s("scenario_id"))


# ---- GAWA percentage grids (sorted by grid, age_from)
def _gawa(dir: String, mut keys: List[String], mut a: List[Int], mut v: List[Float64]) raises:
    var c = Csv(dir + "/" + gawa_pct_file)
    var k = c.s("gawa_grid")
    var s = c.i("age_from")
    var p = sort_perm(k, s, List[Int]())
    keys = take_s(k, p)
    a = take_i(s, p)
    v = take_f(c.f("gawa_pct"), p)


def hand_gawa_grid_number(dir: String, mp: Csv) raises -> DVal:
    var k = List[String](); var a = List[Int](); var v = List[Float64]()
    _gawa(dir, k, a, v)
    return group_numbers(appearance_unique(k), mp.s("glwb_option"))


def hand_gawa_last_band(dir: String, mp: Csv) raises -> DVal:
    var k = List[String](); var a = List[Int](); var v = List[Float64]()
    _gawa(dir, k, a, v)
    var g = appearance_unique(k)
    var d = DVal(3, [len(g) + 1])
    for j in range(len(k)):
        var n = number_of(g, k[j])
        if a[j] > d.i[n]:
            d.i[n] = a[j]
    return d^


def hand_gawa_pct_array(dir: String, mp: Csv) raises -> DVal:
    var k = List[String](); var a = List[Int](); var v = List[Float64]()
    _gawa(dir, k, a, v)
    return hold_rows(k, a, v, appearance_unique(k), read_last_age, 0.0, nan())


def hand_gawa_pct_zero_by_point(dir: String, mp: Csv) raises -> DVal:
    var k = List[String](); var a = List[Int](); var v = List[Float64]()
    _gawa(dir, k, a, v)
    var months = mp.i("duration_mth")
    var issued = mp.i("age_at_entry")
    var grids = mp.s("glwb_option")
    var d = DVal(3, [len(grids)])
    for j in range(len(grids)):
        var dm = months[j]
        if dm <= 0:
            continue
        var y = issued[j]
        for age in range(y, y + (dm - 1) // 12 + 1):
            var held = -1
            var pct = 0.0
            for r in range(len(k)):
                if k[r] == grids[j] and held < a[r] and a[r] <= age:
                    held = a[r]
                    pct = v[r]
            if held < 0 or pct == 0.0:
                d.i[j] = 1
                break
    return d^


# ---- mortality (sorted by age, sex; schedules by sex in sorted order)
def _mort(dir: String) raises -> Csv:
    return Csv(dir + "/" + mort_table_file)


def hand_mort_age_base(dir: String, mp: Csv) raises -> DVal:
    var m = imin(_mort(dir).i("age"))
    return scalar_i(m if m > 0 else 0)


def hand_mort_last_age(dir: String, mp: Csv) raises -> DVal:
    return scalar_i(imax(_mort(dir).i("age")))


def hand_mort_schedule(dir: String, mp: Csv) raises -> DVal:
    return group_numbers(sorted_unique(_mort(dir).s("sex")), mp.s("sex"))


def hand_mort_age_firsts(dir: String, mp: Csv) raises -> DVal:
    var c = _mort(dir)
    var d = group_min_max(c.s("sex"), c.i("age"), sorted_unique(c.s("sex")), False, False)
    d.i[0] = 1
    return d^


def hand_mort_age_lasts(dir: String, mp: Csv) raises -> DVal:
    var c = _mort(dir)
    return group_min_max(c.s("sex"), c.i("age"), sorted_unique(c.s("sex")), True, False)


def hand_mort_table_array(dir: String, mp: Csv) raises -> DVal:
    var c = _mort(dir)
    var ages = c.i("age")
    var sexes = c.s("sex")
    var r = c.f("mort_rate")
    var g = sorted_unique(sexes)
    var base = imin(ages)
    base = base if base > 0 else 0
    var w = read_last_age - base + 1
    w = w if w > 0 else 0
    var d = full_f(len(g) + 1, w, nan())
    for j in range(len(ages)):
        if ages[j] >= base and ages[j] <= read_last_age:
            d.f[number_of(g, sexes[j]) * w + ages[j] - base] = r[j]
    return d^


# ---- transactions (sorted by txn_id, t)
def _txn(dir: String, col: String, mut keys: List[String], mut t: List[Int], mut v: List[Float64]) raises:
    var c = Csv(dir + "/" + transaction_file)
    var k = c.s("txn_id")
    var m = c.i("t")
    var p = sort_perm(k, m, List[Int]())
    keys = take_s(k, p)
    t = take_i(m, p)
    v = take_f(c.f(col), p)


def _txn_arr(dir: String, col: String) raises -> DVal:
    var k = List[String](); var t = List[Int](); var v = List[Float64]()
    _txn(dir, col, k, t, v)
    var g = appearance_unique(k)
    var w = read_last_mth + 1
    var d = full_f(len(g) + 1, w, 0.0)
    for c in range(w):
        d.f[c] = nan()
    for j in range(len(k)):
        if t[j] >= 0 and t[j] <= read_last_mth:
            d.f[number_of(g, k[j]) * w + t[j]] = v[j]
    return d^


def hand_prem_amount_array(dir: String, mp: Csv) raises -> DVal:
    return _txn_arr(dir, "prem_amount")


def hand_wd_amount_array(dir: String, mp: Csv) raises -> DVal:
    return _txn_arr(dir, "wd_amount")


def hand_txn_number(dir: String, mp: Csv) raises -> DVal:
    var k = List[String](); var t = List[Int](); var v = List[Float64]()
    _txn(dir, "wd_amount", k, t, v)
    return group_numbers(appearance_unique(k), mp.s("txn_id"))


# ---- return scenarios (sorted by scenario, sub_id, t)
def _ret(dir: String, mut keys: List[String], mut subs: List[Int], mut t: List[Int], mut v: List[Float64]) raises:
    var c = Csv(dir + "/" + return_scenario_file)
    var k = c.s("scenario_id")
    var s = c.i("sub_id")
    var m = c.i("t")
    var p = sort_perm(k, s, m)
    keys = take_s(k, p)
    subs = take_i(s, p)
    t = take_i(m, p)
    v = take_f(c.f("gross_return"), p)


def hand_return_array(dir: String, mp: Csv) raises -> DVal:
    var k = List[String](); var s = List[Int](); var t = List[Int](); var v = List[Float64]()
    _ret(dir, k, s, t, v)
    var g = appearance_unique(k)
    var w = read_last_sub_id + 1
    var last = read_last_mth
    var d = DVal(2, [len(g) + 1, w, last + 1])
    for q in range(len(d.f)):
        d.f[q] = nan()
    for j in range(len(k)):
        var end = last + 1
        if j + 1 < len(k) and k[j + 1] == k[j] and s[j + 1] == s[j]:
            end = t[j + 1] if t[j + 1] < last + 1 else last + 1
        if s[j] >= 1 and s[j] < w and t[j] <= last:
            var n = number_of(g, k[j])
            for c in range(t[j] if t[j] > 0 else 0, end):
                d.f[(n * w + s[j]) * (last + 1) + c] = v[j]
    return d^


def hand_return_first_mths(dir: String, mp: Csv) raises -> DVal:
    var k = List[String](); var s = List[Int](); var t = List[Int](); var v = List[Float64]()
    _ret(dir, k, s, t, v)
    var g = appearance_unique(k)
    var w = read_last_sub_id + 1
    var d = DVal(3, [len(g) + 1, w])
    for q in range(len(d.i)):
        d.i[q] = read_last_mth + 1
    for j in range(len(k)):
        var n = number_of(g, k[j])
        if s[j] >= 1 and s[j] < w and t[j] < d.i[n * w + s[j]]:
            d.i[n * w + s[j]] = t[j]
    return d^


def hand_return_scenario_number(dir: String, mp: Csv) raises -> DVal:
    var k = List[String](); var s = List[Int](); var t = List[Int](); var v = List[Float64]()
    _ret(dir, k, s, t, v)
    return group_numbers(appearance_unique(k), mp.s("scenario_id"))


# ---- per-policy subaccount opening values
def hand_sa_pp_init_array(dir: String, mp: Csv) raises -> DVal:
    var w = read_last_sub_id + 1
    var d = DVal(2, [mp.n, w])
    for i in range(mp.n):
        d.f[i * w] = nan()
    for c in range(1, w):
        var name = "sa_pp_init_" + String(c)
        var found = False
        for h in range(len(mp.header)):
            if mp.header[h] == name:
                found = True
        if found:
            var col = mp.s(name)
            for i in range(mp.n):
                var t = col[i].strip()
                d.f[i * w + c] = 0.0 if (t == "" or t == "nan" or t == "NaN") else parse_f64(String(t))
    return d^
