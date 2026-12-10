# ULSG_US_SEC: the Data values not translated automatically (per-model code, task P2). Each function mirrors the
# Data Cell of the same name (Data/__init__.py); the input checks of those Cells are not reproduced.
from dl import *
from dataref import *


def hand_class_factor(dir: String, mp: Csv) raises -> DVal:
    var c = Csv(dir + "/" + class_factor_file)
    return lookup_f(c.s("rate_class"), c.f("factor"), mp.s("rate_class"))


def _coi(dir: String) raises -> Csv:
    return Csv(dir + "/" + coi_rates_file)


def hand_coi_rate_array(dir: String, mp: Csv) raises -> DVal:
    var c = _coi(dir)
    var k = pair_keys(c.s("sex"), c.s("rate_class"))
    return scatter_rows(k, c.i("age"), c.f("coi_rate_guar_ann"), sorted_unique(k), imax(c.i("age")) + 1, nan(), nan())


def hand_coi_rate_first_ages(dir: String, mp: Csv) raises -> DVal:
    var c = _coi(dir)
    var k = pair_keys(c.s("sex"), c.s("rate_class"))
    return group_min_max(k, c.i("age"), sorted_unique(k), False, False)


def hand_coi_rate_last_ages(dir: String, mp: Csv) raises -> DVal:
    var c = _coi(dir)
    var k = pair_keys(c.s("sex"), c.s("rate_class"))
    return group_min_max(k, c.i("age"), sorted_unique(k), True, False)


def hand_coi_schedule(dir: String, mp: Csv) raises -> DVal:
    var c = _coi(dir)
    return group_numbers(sorted_unique(pair_keys(c.s("sex"), c.s("rate_class"))), pair_keys(mp.s("sex"), mp.s("rate_class")))


def hand_coi_rate_dp(dir: String, mp: Csv) raises -> DVal:
    return ints_fill(mp.s("coi_rate_dp"), -1)


def _cor(dir: String) raises -> Csv:
    return Csv(dir + "/" + corridor_file)


def hand_corridor_age_last(dir: String, mp: Csv) raises -> DVal:
    return scalar_i(imax(_cor(dir).i("age")))


def hand_corridor_age_first(dir: String, mp: Csv) raises -> DVal:
    var c = _cor(dir)
    return scalar_i(imax(c.i("age")) - c.n + 1)


def hand_corridor_factor_array(dir: String, mp: Csv) raises -> DVal:
    var c = _cor(dir)
    return scatter_1d(c.i("age"), c.f("corridor_factor"), imax(c.i("age")) + 1)


def hand_has_prem_persistency_override(dir: String, mp: Csv) raises -> DVal:
    return notna(mp.s("prem_persistency_override"))


def hand_has_surr_charge(dir: String, mp: Csv) raises -> DVal:
    return str_true(mp.s("has_surr_charge"))


def hand_rop_elected(dir: String, mp: Csv) raises -> DVal:
    return str_true(mp.s("rop_elected"))


def _sc(dir: String) raises -> Csv:
    return Csv(dir + "/" + surr_charge_file)


def hand_has_surr_charge_schedule(dir: String, mp: Csv) raises -> DVal:
    var c = _sc(dir)
    var ids = mp.s("surr_charge_id")
    var known = c.s("surr_charge_id")
    var d = DVal(3, [len(ids)])
    for k in range(len(ids)):
        d.i[k] = 1 if number_of(known, ids[k]) > 0 else 0
    return d^


def hand_surr_charge_rate_max(dir: String, mp: Csv) raises -> DVal:
    var c = _sc(dir)
    return lookup_f(c.s("surr_charge_id"), c.f("sc_per_1000_init"), mp.s("surr_charge_id"))


def hand_surr_charge_runoff_years(dir: String, mp: Csv) raises -> DVal:
    var c = _sc(dir)
    return lookup_f(c.s("surr_charge_id"), c.f("runoff_years"), mp.s("surr_charge_id"))


def _lapse(dir: String) raises -> Csv:
    return Csv(dir + "/" + lapse_table_file)


def hand_lapse_last_year(dir: String, mp: Csv) raises -> DVal:
    return scalar_i(imax(_lapse(dir).i("policy_year")))


def hand_lapse_rate_array(dir: String, mp: Csv) raises -> DVal:
    var c = _lapse(dir)
    return scatter_1d(c.i("policy_year"), c.f("lapse_rate_ann"), imax(c.i("policy_year")) + 1)


def _mort(dir: String) raises -> Csv:
    return Csv(dir + "/" + mort_table_file)


def hand_mort_age_last(dir: String, mp: Csv) raises -> DVal:
    return scalar_i(imax(_mort(dir).i("age")))


def hand_mort_age_first(dir: String, mp: Csv) raises -> DVal:
    var c = _mort(dir)
    return scalar_i(imax(c.i("age")) - c.n + 1)


def hand_mort_table_array(dir: String, mp: Csv) raises -> DVal:
    var c = _mort(dir)
    return scatter_1d(c.i("age"), c.f("mort_rate"), imax(c.i("age")) + 1)


def hand_premium_freq(dir: String, mp: Csv) raises -> DVal:
    var m = mp.s("premium_mode")
    var d = DVal(3, [len(m)])
    for k in range(len(m)):
        d.i[k] = 1 if m[k] == "A" else (2 if m[k] == "S" else (4 if m[k] == "Q" else (12 if m[k] == "M" else 0)))
    return d^


def _rop(dir: String) raises -> Csv:
    return Csv(dir + "/" + rop_file)


def hand_rop_last_anniv(dir: String, mp: Csv) raises -> DVal:
    var c = _rop(dir)
    return scalar_i(imax(c.i("anniversary")) if c.n > 0 else 0)


def hand_rop_anniv_flags(dir: String, mp: Csv) raises -> DVal:
    var c = _rop(dir)
    var a = c.i("anniversary")
    var d = DVal(3, [imax(a) + 1])
    for k in range(len(a)):
        d.i[a[k]] = 1
    return d^


def hand_rop_rate_array(dir: String, mp: Csv) raises -> DVal:
    var c = _rop(dir)
    return scatter_1d(c.i("anniversary"), c.f("exercise_rate"), imax(c.i("anniversary")) + 1)


def hand_rop_ratio_array(dir: String, mp: Csv) raises -> DVal:
    var c = _rop(dir)
    return scatter_1d(c.i("anniversary"), c.f("refund_ratio"), imax(c.i("anniversary")) + 1)
