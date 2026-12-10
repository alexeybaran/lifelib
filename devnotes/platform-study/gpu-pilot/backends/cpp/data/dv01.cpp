// DV01's data layer (model code). The policy and table fields DV01 shares with MYGA come from MYGA's data layer
// (the same CSVs: fixed_deferred_annuity); they are equal to the shipped DV01 inputs. Shipped, as files (SHIPPED =
// round2/pilot-inputs/dv01): esg_P (the ESG discount prices, esg_P.bin [41, 601]; no scenario is generated) and
// shock_key_months (data/shock_key_months.bin). The item parameters (valuation_month, shock) and the imports
// (imp_*) are not data: the host program sets them per item.
#include "../host/json.h"
#include "table.h"

namespace dl {
void prepare_myga(const std::string& dir, Prepared& out);

void prepare_dv01(const std::string& dir, const std::string& shipped, Prepared& out) {
    if (shipped.empty()) throw std::runtime_error("dv01: give the shipped inputs folder (round2/pilot-inputs/dv01)");
    out.only = {"age_at_entry", "av_pp_init", "credit_rate_init", "declared_rate_initial", "duration_mth", "gmir",
                "guar_period", "is_annual_redeclare", "is_rollover", "mort_age_firsts", "mort_age_lasts",
                "mort_schedule", "mort_table_array", "point_id", "policy_count", "premium", "premium_tax_rate",
                "surr_charge_age_cap_array", "surr_charge_age_cap_first", "surr_charge_age_cap_last",
                "surr_charge_array", "surr_charge_last_years", "wd_amount_array", "wd_last_mth", "wd_schedule_number"};
    prepare_myga(dir, out);
    out.only.clear();
    std::ifstream f(shipped + "/data.json");
    if (!f) throw std::runtime_error("cannot read " + shipped + "/data.json");
    JVal meta = json_parse(std::string((std::istreambuf_iterator<char>(f)), std::istreambuf_iterator<char>()));
    std::vector<i64> sh;
    for (auto& d : meta["shock_key_months"]["shape"].arr) sh.push_back(d.inum);
    out.copy_array("shock_key_months", shipped + "/data/shock_key_months.bin", meta["shock_key_months"]["dtype"].str, sh);
    out.copy_array("esg_P", shipped + "/esg_P.bin", "float64", {41, 601});
}
}  // namespace dl
