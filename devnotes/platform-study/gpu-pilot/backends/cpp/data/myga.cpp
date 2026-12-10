// MYGA_US_SEC's data layer (model code): every input field of schedule/myga.json, from the stored model's CSVs,
// as MYGA_US_SEC/Data/__init__.py defines them. The refusing checks of Data are not reproduced, except that a key
// or an integer column that is not a whole number below 2**53 is refused (Table::int64).
#include "table.h"

namespace dl {

void prepare_myga(const std::string& dir, Prepared& out) {
    const i64 read_last_mth = 1321;                               // Data.read_last_mth
    Table mp = read_csv(dir + "/model_point_table_sec.csv");
    Table mort = read_csv(dir + "/mort_table.csv");
    Table sc = read_csv(dir + "/surr_charge_table.csv");
    Table cap = read_csv(dir + "/surr_charge_age_cap.csv");
    Table rs = read_csv(dir + "/rate_scenario.csv");
    Table wd = read_csv(dir + "/withdrawal_table.csv");
    Table mva = read_csv(dir + "/mva_factor_table.csv");
    const i64 P = (i64)mp.size();

    // the model points: integers, numbers, decodes
    out.put("point_id", vec(mp.int64("point_id")));
    out.put("age_at_entry", vec(mp.int64("age_at_entry")));
    out.put("duration_mth", vec(mp.int64("duration_mth")));
    out.put("guar_period", vec(mp.int64("guar_period")));
    out.put("policy_count", vec(mp.num("policy_count")));
    for (const char* c : {"premium", "declared_rate_initial", "gmir", "mgsv_rate", "mgsv_annual_charge", "free_wd_rate",
                          "mva_ref_yield_at_issue", "premium_tax_rate", "av_pp_init", "mgsv_pp_init",
                          "prem_accum_gmir_pp_init", "interest_credited_pp_init",
                          "interest_credited_pp_prev_anniv_init", "free_wd_allow_init", "free_wd_remain_init",
                          "credit_rate_init", "mva_ref_yield_locked_init"})
        out.put(c, vec(mp.num(c)));
    struct Flag { const char* field; const char* column; const char* value; };
    for (Flag f : {Flag{"is_wd_gross", "mgsv_wd_convention", "gross"},
                   Flag{"is_wd_net_of_charges", "mgsv_wd_convention", "net_of_charges"},
                   Flag{"is_rollover", "renewal_architecture", "rollover"},
                   Flag{"is_annual_redeclare", "renewal_architecture", "annual_redeclare"},
                   Flag{"is_pct_av", "free_wd_rule", "pct_av"}, Flag{"is_interest_only", "free_wd_rule", "interest_only"},
                   Flag{"is_linear_duration", "mva_family", "linear_duration"},
                   Flag{"is_geometric", "mva_family", "geometric"},
                   Flag{"is_declared_differential", "mva_family", "declared_differential"},
                   Flag{"is_cap_none", "mva_cap_rule", "none"}, Flag{"is_cap_sym_sc", "mva_cap_rule", "sym_sc"},
                   Flag{"is_cap_min_sc_interest", "mva_cap_rule", "min_sc_interest"},
                   Flag{"is_cap_asym_sc_snfl", "mva_cap_rule", "asym_sc_snfl"},
                   Flag{"is_cap_gmir_floor", "mva_cap_rule", "gmir_floor"}}) {
        I64 a({P}, 0);
        for (i64 i = 0; i < P; ++i) a(i) = mp.at(i, f.column) == f.value;
        out.put(f.field, a);
    }
    {
        I64 a({P}, 0);
        for (i64 i = 0; i < P; ++i) a(i) = truth(mp.at(i, "free_wd_mva_exempt"));
        out.put("free_wd_mva_exempt", a);
    }

    // rate scenarios: numbered in sorted key order; step-filled by valuation month
    {
        Groups g = group_by(rs.str("scenario_id"));
        std::vector<i64> t = rs.int64("t");
        std::vector<double> my = rs.num("mva_ref_yield"), mr = rs.num("market_rate");
        const int S = g.count();
        i64 tmax = 0;
        for (i64 x : t) tmax = std::max(tmax, x);
        const i64 last = std::min<i64>(std::max<i64>(tmax, 0), read_last_mth);
        I64 first({S + 1}, 0);
        F64 ya({S + 1, last + 1}, NaN), ra({S + 1, last + 1}, NaN);
        for (int s = 1; s <= S; ++s) {
            std::vector<std::pair<i64, double>> py, pr;
            i64 tmin = INT64_MAX;
            for (size_t r = 0; r < rs.size(); ++r)
                if (g.of_row[r] == s) { py.push_back({t[r], my[r]}); pr.push_back({t[r], mr[r]}); tmin = std::min(tmin, t[r]); }
            first(s) = std::max<i64>(tmin, 0);
            step_fill(ya, s, py, last);
            step_fill(ra, s, pr, last);
        }
        I64 num({P}, 0);
        for (i64 i = 0; i < P; ++i) num(i) = g.number(mp.at(i, "scenario_id"));
        out.put("scenario_number", num);
        out.put("scenario_first_mths", first);
        out.scalar("scenario_last_mth", last);
        out.put("mva_ref_yield_array", ya);
        out.put("market_rate_array", ra);
    }

    // withdrawal programmes: numbered; held by policy month, 0.0 without a row, row 0 NaN
    {
        Groups g = group_by(wd.str("wd_schedule_id"));
        std::vector<i64> t = wd.int64("t");
        std::vector<double> amt = wd.num("wd_amount");
        const int S = g.count();
        i64 tmax = 0;
        for (i64 x : t) tmax = std::max(tmax, x);
        const i64 last = std::min<i64>(std::max<i64>(tmax, 0), read_last_mth);
        F64 a({S + 1, last + 1}, 0.0);
        for (i64 m = 0; m <= last; ++m) a(0, m) = NaN;
        for (size_t r = 0; r < wd.size(); ++r)
            if (t[r] >= 0 && t[r] <= last) a(g.of_row[r], t[r]) = amt[r];
        I64 num({P}, 0);
        for (i64 i = 0; i < P; ++i) num(i) = g.number(mp.at(i, "wd_schedule_id"));
        out.put("wd_schedule_number", num);
        out.scalar("wd_last_mth", last);
        out.put("wd_amount_array", a);
    }

    // surrender charges: rows 1 initial, 2 renewal (Projection's schedule codes), by contract year
    {
        std::vector<std::string> sched = sc.str("schedule");
        std::vector<i64> yr = sc.int64("contract_year");
        std::vector<double> rate = sc.num("surr_charge_rate");
        i64 ymax = 0;
        I64 lasty({3}, 0);
        const char* names[3] = {"", "initial", "renewal"};
        for (size_t r = 0; r < sc.size(); ++r)
            for (int s = 1; s <= 2; ++s)
                if (sched[r] == names[s]) { ymax = std::max(ymax, yr[r]); lasty(s) = std::max(lasty(s), yr[r]); }
        F64 a({3, ymax + 1}, NaN);
        for (size_t r = 0; r < sc.size(); ++r)
            for (int s = 1; s <= 2; ++s)
                if (sched[r] == names[s]) a(s, yr[r]) = rate[r];
        out.put("surr_charge_last_years", lasty);
        out.put("surr_charge_array", a);
    }

    // the attained-age cap of the surrender charge
    {
        std::vector<i64> age = cap.int64("age");
        std::vector<double> c = cap.num("surr_charge_cap");
        const i64 amax = *std::max_element(age.begin(), age.end()), amin = *std::min_element(age.begin(), age.end());
        F64 a({amax + 1}, NaN);
        for (size_t r = 0; r < cap.size(); ++r) a(age[r]) = c[r];
        out.put("surr_charge_age_cap_array", a);
        out.scalar("surr_charge_age_cap_first", amin);
        out.scalar("surr_charge_age_cap_last", amax);
    }

    // mortality: one schedule per sex, numbered in sorted order, by attained age from 0
    {
        Groups g = group_by(mort.str("sex"));
        std::vector<i64> age = mort.int64("age");
        std::vector<double> q = mort.num("mort_rate");
        const int S = g.count();
        const i64 amax = *std::max_element(age.begin(), age.end());
        F64 a({S + 1, amax + 1}, NaN);
        I64 lo({S + 1}, 0), hi({S + 1}, 0);
        for (int s = 1; s <= S; ++s) { lo(s) = INT64_MAX; hi(s) = INT64_MIN; }
        for (size_t r = 0; r < mort.size(); ++r) {
            const int s = g.of_row[r];
            a(s, age[r]) = q[r];
            lo(s) = std::min(lo(s), age[r]);
            hi(s) = std::max(hi(s), age[r]);
        }
        I64 num({P}, 0);
        for (i64 i = 0; i < P; ++i) num(i) = g.number(mp.at(i, "sex"));
        out.put("mort_schedule", num);
        out.put("mort_age_firsts", lo);
        out.put("mort_age_lasts", hi);
        out.put("mort_table_array", a);
    }

    // MVA duration factors, by whole year remaining
    {
        std::vector<i64> yr = mva.int64("years_remaining");
        std::vector<double> lo = mva.num("factor_lo"), hi = mva.num("factor_hi");
        const i64 ymax = *std::max_element(yr.begin(), yr.end());
        F64 a({ymax + 1, 2}, NaN);
        for (size_t r = 0; r < mva.size(); ++r) { a(yr[r], 0) = lo[r]; a(yr[r], 1) = hi[r]; }
        out.put("mva_factor_array", a);
        out.scalar("mva_factor_last_year", ymax);
    }
}

}  // namespace dl
