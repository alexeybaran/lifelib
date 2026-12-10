// VA_US_SEC's data layer (model code): every input field of schedule/va.json, from the stored model's CSVs, as
// VA_US_SEC/Data/__init__.py defines them. The refusing checks of Data are not reproduced, except that a key or an
// integer column that is not a whole number below 2**53 is refused (Table::int64). The scenario files are read as
// shipped (return_scenario_sec.csv, rate_scenario_sec.csv); no scenario is generated.
#include <numeric>

#include "table.h"

namespace dl {

namespace {
const i64 read_last_mth = 1141, read_last_age = 120, read_last_sub_id = 9;     // Data's References

// row order of a table sorted by (text key, then integer keys), as pandas' sort_index on that MultiIndex
std::vector<size_t> sorted_rows(const std::vector<std::string>& k, const std::vector<std::vector<i64>>& ints) {
    std::vector<size_t> o(k.size());
    std::iota(o.begin(), o.end(), 0);
    std::stable_sort(o.begin(), o.end(), [&](size_t a, size_t b) {
        if (k[a] != k[b]) return k[a] < k[b];
        for (auto& c : ints) if (c[a] != c[b]) return c[a] < c[b];
        return false;
    });
    return o;
}

// keys numbered from 1 in order of first appearance along `order`
struct Numbering {
    std::map<std::string, int> n;
    int add(const std::string& k) { auto it = n.find(k); if (it != n.end()) return it->second; int v = (int)n.size() + 1; n[k] = v; return v; }
    int get(const std::string& k) const { auto it = n.find(k); return it == n.end() ? 0 : it->second; }
    int count() const { return (int)n.size(); }
};

i64 flag_of(const std::string& x0) {                    // Data's read map: True/'True'/1 -> 1, anything else 0
    const std::string x = trim(x0);
    double v;
    if (x == "True" || x == "true" || x == "TRUE") return 1;
    if (parse_num(x, v) && v == 1.0) return 1;
    return 0;
}
}  // namespace

void prepare_va(const std::string& dir, Prepared& out) {
    Table mp = read_csv(dir + "/model_point_table_sec.csv");
    Table mort = read_csv(dir + "/mort_table.csv");
    Table fund = read_csv(dir + "/fund_table.csv");
    Table ret = read_csv(dir + "/return_scenario_sec.csv");
    Table rate = read_csv(dir + "/rate_scenario_sec.csv");
    Table gawa = read_csv(dir + "/gawa_pct_table.csv");
    Table cdsc = read_csv(dir + "/cdsc_table.csv");
    Table txn = read_csv(dir + "/transaction_table.csv");
    const i64 P = (i64)mp.size(), W = read_last_sub_id + 1;

    out.scalar("read_last_mth", read_last_mth);
    out.scalar("read_last_age", read_last_age);
    out.scalar("read_last_sub_id", read_last_sub_id);

    // the model points
    for (const char* c : {"point_id", "age_at_entry", "duration_mth", "wd_start_age", "bonus_end_init"})
        out.put(c, vec(mp.int64(c)));
    for (const char* c : {"policy_count", "premium", "premium_tax_rate", "wd_intensity", "gwb_pp_init", "gawa_pp_init",
                          "gawa_pct_init", "bb_pp_init", "rb_pp_init", "np_pp_init", "rp_pp_init", "adj_pp_init",
                          "sum_wd_pp_ytd_init", "free_wd_used_cum_pp_ytd_init", "gmdb_dfd_acc_pp_ytd_init",
                          "gmdb_factor_acc_ytd_init", "rb_pp_prev_anniv_init", "stepup_base_pp_ytd_init", "phi_glwb_init"})
        out.put(c, vec(mp.num(c)));
    for (const char* c : {"has_wd_init", "wd_this_year_init"}) {
        I64 a({P}, 0);
        for (i64 i = 0; i < P; ++i) a(i) = flag_of(mp.at(i, c));
        out.put(c, a);
    }
    struct Flag { const char* field; const char* column; const char* value; };
    for (Flag f : {Flag{"is_stepup_annual", "glwb_stepup_basis", "annual_CV"},
                   Flag{"is_stepup_highest_quarterly", "glwb_stepup_basis", "highest_quarterly_CV"},
                   Flag{"is_gmdb_rollup", "gmdb_option", "rollup"}, Flag{"is_gmdb_ratchet", "gmdb_option", "ratchet"},
                   Flag{"is_gmdb_basic", "gmdb_option", "basic"}, Flag{"is_fee_reset_none", "fee_reset_rule", "none"},
                   Flag{"is_fee_reset_quinquennial", "fee_reset_rule", "quinquennial"},
                   Flag{"is_fee_reset_vix", "fee_reset_rule", "vix"}, Flag{"is_rollup_fixed", "rollup_rule", "fixed"},
                   Flag{"is_rollup_cmt_linked", "rollup_rule", "cmt_linked"}}) {
        I64 a({P}, 0);
        for (i64 i = 0; i < P; ++i) a(i) = mp.at(i, f.column) == f.value;
        out.put(f.field, a);
    }
    {   // sub-account opening values [point, sub]: column 0 NaN, a missing or blank value 0.0
        F64 a({P, W}, 0.0);
        for (i64 i = 0; i < P; ++i) a(i, 0) = NaN;
        for (i64 s = 1; s < W; ++s) {
            const std::string c = "sa_pp_init_" + std::to_string(s);
            if (!mp.has(c)) continue;
            std::vector<double> v = mp.num(c);
            for (i64 i = 0; i < P; ++i) a(i, s) = std::isnan(v[i]) ? 0.0 : v[i];
        }
        out.put("sa_pp_init_array", a);
    }

    // fund sets, in file order (not sorted): numbered by first appearance
    {
        std::vector<std::string> fs = fund.str("fund_set");
        std::vector<i64> sub = fund.int64("sub_id");
        std::vector<double> al = fund.num("alloc"), fe = fund.num("fund_expense");
        Numbering num;
        for (auto& k : fs) num.add(k);
        const int S = num.count();
        I64 cnt({S + 1}, 0), ids({S + 1, read_last_sub_id}, -1), last({S + 1}, 0), held({S + 1, W}, 0);
        F64 alloc({S + 1, W}, NaN), exp({S + 1, W}, NaN);
        std::vector<int> filled(S + 1, 0);
        for (size_t r = 0; r < fund.size(); ++r) {
            const int s = num.get(fs[r]);
            cnt(s) += 1;
            if (sub[r] >= 1 && sub[r] <= read_last_sub_id) ids(s, filled[s]++) = sub[r];
            if (sub[r] > last(s)) last(s) = sub[r];
            if (sub[r] >= 1 && sub[r] < W) { held(s, sub[r]) = 1; alloc(s, sub[r]) = al[r]; exp(s, sub[r]) = fe[r]; }
        }
        I64 pn({P}, 0);
        for (i64 i = 0; i < P; ++i) pn(i) = num.get(mp.at(i, "fund_set"));
        out.put("fund_set_number", pn);
        out.put("fund_sub_count", cnt);
        out.put("fund_sub_ids", ids);
        out.put("fund_sub_id_last", last);
        out.put("fund_held", held);
        out.put("alloc_array", alloc);
        out.put("fund_expense_array", exp);
    }

    // return scenarios, sorted by (scenario, sub-account, month): held from each month to the next of the same pair
    {
        std::vector<std::string> sc = ret.str("scenario_id");
        std::vector<i64> sub = ret.int64("sub_id"), t = ret.int64("t");
        std::vector<double> g = ret.num("gross_return");
        std::vector<size_t> o = sorted_rows(sc, {sub, t});
        Numbering num;
        for (size_t j : o) num.add(sc[j]);
        const int S = num.count();
        I64 first({S + 1, W}, read_last_mth + 1);
        F64 arr({S + 1, W, read_last_mth + 1}, NaN);
        for (size_t q = 0; q < o.size(); ++q) {
            const size_t j = o[q];
            const int s = num.get(sc[j]);
            if (sub[j] >= 1 && sub[j] < W && t[j] < first(s, sub[j])) first(s, sub[j]) = t[j];
            i64 end = read_last_mth + 1;
            if (q + 1 < o.size() && sc[o[q + 1]] == sc[j] && sub[o[q + 1]] == sub[j]) end = std::min(t[o[q + 1]], read_last_mth + 1);
            if (sub[j] >= 1 && sub[j] < W && t[j] <= read_last_mth)
                for (i64 m = std::max<i64>(t[j], 0); m < end; ++m) arr(s, sub[j], m) = g[j];
        }
        I64 pn({P}, 0);
        for (i64 i = 0; i < P; ++i) pn(i) = num.get(mp.at(i, "scenario_id"));
        out.put("return_scenario_number", pn);
        out.put("return_first_mths", first);
        out.put("return_array", arr);
    }

    // rate scenarios (VIX squared, CMT 10-year), sorted by (scenario, month), step-filled
    {
        std::vector<std::string> sc = rate.str("scenario_id");
        std::vector<i64> t = rate.int64("t");
        std::vector<double> vx = rate.num("vix_sq"), cm = rate.num("cmt10");
        std::vector<size_t> o = sorted_rows(sc, {t});
        Numbering num;
        for (size_t j : o) num.add(sc[j]);
        const int S = num.count();
        I64 first({S + 1}, read_last_mth + 1);
        F64 va({S + 1, read_last_mth + 1}, NaN), ca({S + 1, read_last_mth + 1}, NaN);
        for (size_t q = 0; q < o.size(); ++q) {
            const size_t j = o[q];
            const int s = num.get(sc[j]);
            if (t[j] < first(s)) first(s) = t[j];
            i64 end = read_last_mth + 1;
            if (q + 1 < o.size() && sc[o[q + 1]] == sc[j]) end = std::min(t[o[q + 1]], read_last_mth + 1);
            if (t[j] <= read_last_mth)
                for (i64 m = std::max<i64>(t[j], 0); m < end; ++m) { va(s, m) = vx[j]; ca(s, m) = cm[j]; }
        }
        I64 pn({P}, 0);
        for (i64 i = 0; i < P; ++i) pn(i) = num.get(mp.at(i, "scenario_id"));
        out.put("rate_scenario_number", pn);
        out.put("rate_first_mths", first);
        out.put("vix_sq_array", va);
        out.put("cmt10_array", ca);
    }

    // GAWA percentage bands by attained age, sorted by (grid, age_from)
    std::vector<std::string> gg = gawa.str("gawa_grid");
    std::vector<i64> gfrom = gawa.int64("age_from");
    std::vector<double> gpct = gawa.num("gawa_pct");
    std::vector<size_t> go = sorted_rows(gg, {gfrom});
    {
        Numbering num;
        for (size_t j : go) num.add(gg[j]);
        const int S = num.count();
        F64 a({S + 1, read_last_age + 1}, 0.0);
        for (i64 m = 0; m <= read_last_age; ++m) a(0, m) = NaN;
        I64 lastb({S + 1}, 0);
        for (size_t q = 0; q < go.size(); ++q) {
            const size_t j = go[q];
            const int s = num.get(gg[j]);
            if (gfrom[j] > lastb(s)) lastb(s) = gfrom[j];
            i64 end = read_last_age + 1;
            if (q + 1 < go.size() && gg[go[q + 1]] == gg[j]) end = std::min(gfrom[go[q + 1]], read_last_age + 1);
            if (gfrom[j] <= read_last_age)
                for (i64 m = std::max<i64>(gfrom[j], 0); m < end; ++m) a(s, m) = gpct[j];
        }
        I64 pn({P}, 0), zero({P}, 0);
        std::vector<i64> d = mp.int64("duration_mth"), age = mp.int64("age_at_entry");
        for (i64 i = 0; i < P; ++i) {
            const std::string& grid = mp.at(i, "glwb_option");
            pn(i) = num.get(grid);
            if (d[i] <= 0) continue;                     // gawa_pct_zero_by_point
            for (i64 a2 = age[i]; a2 < age[i] + (d[i] - 1) / 12 + 1; ++a2) {
                i64 held = -1;
                double pct = 0.0;
                for (size_t j : go)
                    if (gg[j] == grid && held < gfrom[j] && gfrom[j] <= a2) { held = gfrom[j]; pct = gpct[j]; }
                if (held < 0 || pct == 0.0) { zero(i) = 1; break; }
            }
        }
        out.put("gawa_grid_number", pn);
        out.put("gawa_pct_array", a);
        out.put("gawa_last_band", lastb);
        out.put("gawa_pct_zero_by_point", zero);
    }

    // CDSC (surrender charge) scales by completed years, sorted
    {
        std::vector<std::string> sc = cdsc.str("cdsc_schedule");
        std::vector<i64> yr = cdsc.int64("completed_years");
        std::vector<double> rt = cdsc.num("surr_charge_rate");
        std::vector<size_t> o = sorted_rows(sc, {yr});
        Numbering num;
        for (size_t j : o) num.add(sc[j]);
        const int S = num.count();
        const i64 last = read_last_mth / 12;
        I64 ly({S + 1}, 0);
        F64 a({S + 1, last + 1}, NaN);
        for (size_t j : o) {
            const int s = num.get(sc[j]);
            if (yr[j] > ly(s)) ly(s) = yr[j];
            if (yr[j] >= 0 && yr[j] <= last) a(s, yr[j]) = rt[j];
        }
        I64 pn({P}, 0);
        for (i64 i = 0; i < P; ++i) pn(i) = num.get(mp.at(i, "cdsc_schedule"));
        out.put("cdsc_number", pn);
        out.put("cdsc_last_years", ly);
        out.put("surr_charge_rate_array", a);
    }

    // transactions (premiums, withdrawals) by policy month, sorted; 0.0 without a row, row 0 NaN
    {
        std::vector<std::string> id = txn.str("txn_id");
        std::vector<i64> t = txn.int64("t");
        std::vector<double> pa = txn.num("prem_amount"), wa = txn.num("wd_amount");
        std::vector<size_t> o = sorted_rows(id, {t});
        Numbering num;
        for (size_t j : o) num.add(id[j]);
        const int S = num.count();
        F64 pr({S + 1, read_last_mth + 1}, 0.0), wd({S + 1, read_last_mth + 1}, 0.0);
        for (i64 m = 0; m <= read_last_mth; ++m) { pr(0, m) = NaN; wd(0, m) = NaN; }
        for (size_t j : o)
            if (t[j] >= 0 && t[j] <= read_last_mth) { pr(num.get(id[j]), t[j]) = pa[j]; wd(num.get(id[j]), t[j]) = wa[j]; }
        I64 pn({P}, 0);
        for (i64 i = 0; i < P; ++i) pn(i) = num.get(mp.at(i, "txn_id"));
        out.put("txn_number", pn);
        out.put("prem_amount_array", pr);
        out.put("wd_amount_array", wd);
    }

    // mortality: a schedule per sex (sorted), by attained age from the table's youngest age to read_last_age
    {
        Groups g = group_by(mort.str("sex"));
        std::vector<i64> age = mort.int64("age");
        std::vector<double> q = mort.num("mort_rate");
        const int S = g.count();
        const i64 amin = *std::min_element(age.begin(), age.end()), amax = *std::max_element(age.begin(), age.end());
        const i64 base = std::max<i64>(amin, 0);
        F64 a({S + 1, std::max<i64>(read_last_age - base + 1, 0)}, NaN);
        I64 lo({S + 1}, 0), hi({S + 1}, 0);
        lo(0) = 1;
        for (int s = 1; s <= S; ++s) { lo(s) = INT64_MAX; hi(s) = INT64_MIN; }
        for (size_t r = 0; r < mort.size(); ++r) {
            const int s = g.of_row[r];
            lo(s) = std::min(lo(s), age[r]);
            hi(s) = std::max(hi(s), age[r]);
            if (age[r] >= base && age[r] <= read_last_age) a(s, age[r] - base) = q[r];
        }
        I64 pn({P}, 0);
        for (i64 i = 0; i < P; ++i) pn(i) = g.number(mp.at(i, "sex"));
        out.put("mort_schedule", pn);
        out.put("mort_age_firsts", lo);
        out.put("mort_age_lasts", hi);
        out.scalar("mort_age_base", base);
        out.scalar("mort_last_age", amax);
        out.put("mort_table_array", a);
    }
}

}  // namespace dl
