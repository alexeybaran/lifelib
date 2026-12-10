// ULSG_US_SEC's data layer (model code): every input field of schedule/ulsg.json, from the stored model's CSVs,
// as ULSG_US_SEC/Data/__init__.py defines them. The refusing checks of Data are not reproduced, except that a key
// or an integer column that is not a whole number below 2**53 is refused (Table::int64).
#include "table.h"

namespace dl {

static std::string lower(std::string s) {
    for (auto& c : s) c = (char)std::tolower((unsigned char)c);
    return s;
}

// an age-, year- or anniversary-keyed table as an array from 0 to its last key, NaN without a row
static F64 by_key(const std::vector<i64>& k, const std::vector<double>& v, i64 last) {
    F64 a({last + 1}, NaN);
    for (size_t r = 0; r < k.size(); ++r) a(k[r]) = v[r];
    return a;
}

void prepare_ulsg(const std::string& dir, Prepared& out) {
    Table mp = read_csv(dir + "/model_point_table_sec.csv");
    Table coi = read_csv(dir + "/coi_rates.csv");
    Table cor = read_csv(dir + "/corridor_factors.csv");
    Table mort = read_csv(dir + "/mort_table.csv");
    Table cls = read_csv(dir + "/class_factor_table.csv");
    Table lapse = read_csv(dir + "/lapse_table.csv");
    Table sc = read_csv(dir + "/surr_charge_table.csv");
    Table rop = read_csv(dir + "/rop_table.csv");
    const i64 P = (i64)mp.size();

    // the model points
    for (const char* c : {"point_id", "age_at_entry", "guarantee_age", "duration_mth", "grace_mth_init"})
        out.put(c, vec(mp.int64(c)));
    {
        std::vector<double> d = mp.num("coi_rate_dp");                 // fillna(-1)
        I64 a({P}, 0);
        for (i64 i = 0; i < P; ++i) a(i) = std::isnan(d[i]) ? -1 : (i64)d[i];
        out.put("coi_rate_dp", a);
    }
    for (const char* c : {"sum_assured", "policy_count", "premium_pp_ann", "wd_pp", "load_prem_rate", "av_pp_init",
                          "sg_pp_init", "loan_bal_init", "cum_prem_init", "prem_persistency_override"})
        out.put(c, vec(mp.num(c)));
    {
        I64 has({P}, 0), sch({P}, 0), rope({P}, 0), lvl({P}, 0), sgl({P}, 0), ten({P}, 0), freq({P}, 0);
        for (i64 i = 0; i < P; ++i) {
            has(i) = !trim(mp.at(i, "prem_persistency_override")).empty();
            sch(i) = lower(mp.at(i, "has_surr_charge")) == "true";
            rope(i) = lower(mp.at(i, "rop_elected")) == "true";
            const std::string& pt = mp.at(i, "premium_type");
            lvl(i) = pt == "LEVEL"; sgl(i) = pt == "SINGLE"; ten(i) = pt == "TEN_PAY";
            const std::string& m = mp.at(i, "premium_mode");
            freq(i) = m == "A" ? 1 : m == "S" ? 2 : m == "Q" ? 4 : m == "M" ? 12 : 0;
        }
        out.put("has_prem_persistency_override", has);
        out.put("has_surr_charge", sch);
        out.put("rop_elected", rope);
        out.put("is_level_premium", lvl);
        out.put("is_single_premium", sgl);
        out.put("is_ten_pay_premium", ten);
        out.put("premium_freq", freq);
    }
    // rate class factor, surrender charge schedule, joined by key
    {
        std::vector<std::string> cl = cls.str("rate_class");
        std::vector<double> f = cls.num("factor");
        std::vector<std::string> ids = sc.str("surr_charge_id");
        std::vector<double> per = sc.num("sc_per_1000_init"), run = sc.num("runoff_years");
        F64 cf({P}, NaN), mx({P}, NaN), ro({P}, NaN);
        I64 has({P}, 0);
        for (i64 i = 0; i < P; ++i) {
            for (size_t r = 0; r < cl.size(); ++r) if (cl[r] == mp.at(i, "rate_class")) cf(i) = f[r];
            for (size_t r = 0; r < ids.size(); ++r)
                if (ids[r] == mp.at(i, "surr_charge_id") && !mp.at(i, "surr_charge_id").empty()) {
                    mx(i) = per[r]; ro(i) = run[r]; has(i) = 1;
                }
        }
        out.put("class_factor", cf);
        out.put("surr_charge_rate_max", mx);
        out.put("surr_charge_runoff_years", ro);
        out.put("has_surr_charge_schedule", has);
    }
    // COI rates: one schedule per (sex, rate_class), numbered in sorted order, by age from 0
    {
        std::vector<std::string> sx = coi.str("sex"), rc = coi.str("rate_class"), key;
        for (size_t r = 0; r < coi.size(); ++r) key.push_back(sx[r] + '\x01' + rc[r]);   // tuple order
        Groups g = group_by(key);
        std::vector<i64> age = coi.int64("age");
        std::vector<double> q = coi.num("coi_rate_guar_ann");
        const int S = g.count();
        const i64 amax = *std::max_element(age.begin(), age.end());
        F64 a({S + 1, amax + 1}, NaN);
        I64 lo({S + 1}, 0), hi({S + 1}, 0);
        for (int s = 1; s <= S; ++s) { lo(s) = INT64_MAX; hi(s) = INT64_MIN; }
        for (size_t r = 0; r < coi.size(); ++r) {
            const int s = g.of_row[r];
            a(s, age[r]) = q[r];
            lo(s) = std::min(lo(s), age[r]);
            hi(s) = std::max(hi(s), age[r]);
        }
        I64 num({P}, 0);
        for (i64 i = 0; i < P; ++i) num(i) = g.number(mp.at(i, "sex") + '\x01' + mp.at(i, "rate_class"));
        out.put("coi_schedule", num);
        out.put("coi_rate_first_ages", lo);
        out.put("coi_rate_last_ages", hi);
        out.put("coi_rate_array", a);
    }
    // single-key tables: corridor and mortality by age, lapse by policy year, ROP by anniversary
    {
        std::vector<i64> age = cor.int64("age");
        const i64 last = *std::max_element(age.begin(), age.end());
        out.put("corridor_factor_array", by_key(age, cor.num("corridor_factor"), last));
        out.scalar("corridor_age_last", last);
        out.scalar("corridor_age_first", last - (i64)cor.size() + 1);
    }
    {
        std::vector<i64> age = mort.int64("age");
        const i64 last = *std::max_element(age.begin(), age.end());
        out.put("mort_table_array", by_key(age, mort.num("mort_rate"), last));
        out.scalar("mort_age_last", last);
        out.scalar("mort_age_first", last - (i64)mort.size() + 1);
    }
    {
        std::vector<i64> yr = lapse.int64("policy_year");
        const i64 last = *std::max_element(yr.begin(), yr.end());
        out.put("lapse_rate_array", by_key(yr, lapse.num("lapse_rate_ann"), last));
        out.scalar("lapse_last_year", last);
    }
    {
        std::vector<i64> an = rop.int64("anniversary");
        const i64 last = an.empty() ? 0 : *std::max_element(an.begin(), an.end());
        I64 fl({last + 1}, 0);
        for (i64 k : an) fl(k) = 1;
        out.scalar("rop_last_anniv", last);
        out.put("rop_anniv_flags", fl);
        out.put("rop_ratio_array", by_key(an, rop.num("refund_ratio"), last));
        out.put("rop_rate_array", by_key(an, rop.num("exercise_rate"), last));
    }
}

}  // namespace dl
