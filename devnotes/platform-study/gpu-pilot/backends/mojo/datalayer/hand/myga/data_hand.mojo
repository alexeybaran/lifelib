# MYGA_US_SEC: the Data values not translated automatically (per-model code, task P2). Each function mirrors the
# Data Cell of the same name (Data/__init__.py); the input checks of those Cells are not reproduced.
from dl import *
from dataref import *


def hand_free_wd_mva_exempt(dir: String, mp: Csv) raises -> DVal:
    return truthy(mp.s("free_wd_mva_exempt"))


def _rs(dir: String) raises -> Csv:
    return Csv(dir + "/" + rate_scenario_file)


def _scen_last(r: Csv) raises -> Int:
    var m = imax(r.i("t"))
    m = m if m > 0 else 0
    return m if m < read_last_mth else read_last_mth


def hand_scenario_number(dir: String, mp: Csv) raises -> DVal:
    var r = _rs(dir)
    return group_numbers(sorted_unique(r.s("scenario_id")), mp.s("scenario_id"))


def hand_scenario_first_mths(dir: String, mp: Csv) raises -> DVal:
    var r = _rs(dir)
    var g = sorted_unique(r.s("scenario_id"))
    return group_min_max(r.s("scenario_id"), r.i("t"), g, False, True)


def hand_scenario_last_mth(dir: String, mp: Csv) raises -> DVal:
    return scalar_i(_scen_last(_rs(dir)))


def hand_mva_ref_yield_array(dir: String, mp: Csv) raises -> DVal:
    var r = _rs(dir)
    return step_array(r.s("scenario_id"), r.i("t"), r.f("mva_ref_yield"), sorted_unique(r.s("scenario_id")), _scen_last(r))


def hand_market_rate_array(dir: String, mp: Csv) raises -> DVal:
    var r = _rs(dir)
    return step_array(r.s("scenario_id"), r.i("t"), r.f("market_rate"), sorted_unique(r.s("scenario_id")), _scen_last(r))


def _wd(dir: String) raises -> Csv:
    return Csv(dir + "/" + withdrawal_file)


def _wd_last(w: Csv) raises -> Int:
    var m = imax(w.i("t"))
    m = m if m > 0 else 0
    return m if m < read_last_mth else read_last_mth


def hand_wd_schedule_number(dir: String, mp: Csv) raises -> DVal:
    var w = _wd(dir)
    return group_numbers(sorted_unique(w.s("wd_schedule_id")), mp.s("wd_schedule_id"))


def hand_wd_last_mth(dir: String, mp: Csv) raises -> DVal:
    return scalar_i(_wd_last(_wd(dir)))


def hand_wd_amount_array(dir: String, mp: Csv) raises -> DVal:
    var w = _wd(dir)
    var last = _wd_last(w)
    return scatter_rows(w.s("wd_schedule_id"), w.i("t"), w.f("wd_amount"), sorted_unique(w.s("wd_schedule_id")), last + 1, 0.0, nan())


def _mort(dir: String) raises -> Csv:
    return Csv(dir + "/" + mort_table_file)


def hand_mort_schedule(dir: String, mp: Csv) raises -> DVal:
    var m = _mort(dir)
    return group_numbers(sorted_unique(m.s("sex")), mp.s("sex"))


def hand_mort_age_firsts(dir: String, mp: Csv) raises -> DVal:
    var m = _mort(dir)
    return group_min_max(m.s("sex"), m.i("age"), sorted_unique(m.s("sex")), False, False)


def hand_mort_age_lasts(dir: String, mp: Csv) raises -> DVal:
    var m = _mort(dir)
    return group_min_max(m.s("sex"), m.i("age"), sorted_unique(m.s("sex")), True, False)


def hand_mort_table_array(dir: String, mp: Csv) raises -> DVal:
    var m = _mort(dir)
    return scatter_rows(m.s("sex"), m.i("age"), m.f("mort_rate"), sorted_unique(m.s("sex")), imax(m.i("age")) + 1, nan(), nan())


def _sc(dir: String) raises -> Csv:
    return Csv(dir + "/" + surr_charge_file)


def hand_surr_charge_last_years(dir: String, mp: Csv) raises -> DVal:
    var c = _sc(dir)
    var g = List[String]()
    g.append("initial")
    g.append("renewal")
    return group_min_max(c.s("schedule"), c.i("contract_year"), g, True, False)


def hand_surr_charge_array(dir: String, mp: Csv) raises -> DVal:
    var c = _sc(dir)
    var g = List[String]()
    g.append("initial")
    g.append("renewal")
    var keys = c.s("schedule")
    var years = c.i("contract_year")
    var m = 0
    for k in range(len(keys)):
        if (keys[k] == "initial" or keys[k] == "renewal") and years[k] > m:
            m = years[k]
    return scatter_rows(keys, years, c.f("surr_charge_rate"), g, m + 1, nan(), nan())


def _cap(dir: String) raises -> Csv:
    return Csv(dir + "/" + surr_charge_age_cap_file)


def hand_surr_charge_age_cap_array(dir: String, mp: Csv) raises -> DVal:
    var c = _cap(dir)
    return scatter_1d(c.i("age"), c.f("surr_charge_cap"), imax(c.i("age")) + 1)


def hand_surr_charge_age_cap_first(dir: String, mp: Csv) raises -> DVal:
    return scalar_i(imin(_cap(dir).i("age")))


def hand_surr_charge_age_cap_last(dir: String, mp: Csv) raises -> DVal:
    return scalar_i(imax(_cap(dir).i("age")))


def _mva(dir: String) raises -> Csv:
    return Csv(dir + "/" + mva_factor_file)


def hand_mva_factor_last_year(dir: String, mp: Csv) raises -> DVal:
    return scalar_i(imax(_mva(dir).i("years_remaining")))


def hand_mva_factor_array(dir: String, mp: Csv) raises -> DVal:
    var c = _mva(dir)
    var y = c.i("years_remaining")
    var lo = c.f("factor_lo")
    var hi = c.f("factor_hi")
    var n = imax(y) + 1
    var d = full_f(n, 2, nan())
    for k in range(len(y)):
        d.f[y[k] * 2] = lo[k]
        d.f[y[k] * 2 + 1] = hi[k]
    return d^
