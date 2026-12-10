//! Task P2, model code for ULSG_US_SEC: the `data.NAME` values its Projection reads, as its Data
//! formulas define them (validation of the input files not reproduced).
use prep::*;
use std::collections::BTreeMap;
use std::path::Path;

/// age-keyed (or year-keyed) column into [last + 1], NaN where absent; returns (array, min, max)
fn by_key(t: &Table, key: &str, col: &str) -> (Val, i64, i64) {
    let k = t.i64s(key);
    let v = t.f64s(col);
    let (lo, hi) = (*k.iter().min().unwrap_or(&0), *k.iter().max().unwrap_or(&0));
    let mut a = full_f(&[hi as usize + 1], f64::NAN);
    for i in 0..k.len() {
        a.setf(&[k[i] as usize], v[i]);
    }
    (a, lo, hi)
}

pub fn build(md: &Path) -> BTreeMap<String, Val> {
    let dir = md.parent().unwrap();
    let files = data_files(md);
    let mp = Table::read(dir, &files["model_point_file"]);
    let n = mp.rows.len();
    let mut o: BTreeMap<String, Val> = BTreeMap::new();
    let mut put = |k: &str, v: Val| {
        o.insert(k.to_string(), v);
    };
    put("point_id", Val::I(vec![n], mp.i64s("point_id")));
    for c in ["age_at_entry", "guarantee_age", "duration_mth", "grace_mth_init"] {
        put(c, Val::I(vec![n], mp.i64s(c)));
    }
    let dp: Vec<i64> = mp.f64s("coi_rate_dp").iter().map(|&x| if x.is_nan() { -1 } else { x as i64 }).collect();
    put("coi_rate_dp", Val::I(vec![n], dp));
    for c in ["sum_assured", "policy_count", "premium_pp_ann", "wd_pp", "load_prem_rate", "av_pp_init", "sg_pp_init",
        "loan_bal_init", "cum_prem_init", "prem_persistency_override"] {
        put(c, Val::F(vec![n], mp.f64s(c)));
    }
    let ppo: Vec<i64> = mp.strs("prem_persistency_override").iter().map(|s| !s.trim().is_empty() as i64).collect();
    put("has_prem_persistency_override", Val::I(vec![n], ppo));
    let lower_true = |c: &str| -> Vec<i64> { mp.strs(c).iter().map(|s| (s.trim().to_lowercase() == "true") as i64).collect() };
    let hsc = lower_true("has_surr_charge");
    put("has_surr_charge", Val::I(vec![n], hsc.clone()));
    put("rop_elected", Val::I(vec![n], lower_true("rop_elected")));
    put("is_level_premium", Val::I(vec![n], mp.flag("premium_type", "LEVEL")));
    put("is_single_premium", Val::I(vec![n], mp.flag("premium_type", "SINGLE")));
    put("is_ten_pay_premium", Val::I(vec![n], mp.flag("premium_type", "TEN_PAY")));
    let freq: Vec<i64> = mp.strs("premium_mode").iter().map(|m| match m.as_str() { "A" => 1, "S" => 2, "Q" => 4, "M" => 12, _ => 0 }).collect();
    put("premium_freq", Val::I(vec![n], freq));
    // rate classes
    let cf = Table::read(dir, &files["class_factor_file"]);
    let (cls, fac) = (cf.strs("rate_class"), cf.f64s("factor"));
    let f: Vec<f64> = mp.strs("rate_class").iter().map(|c| cls.iter().position(|x| x == c).map(|p| fac[p]).unwrap_or(f64::NAN)).collect();
    put("class_factor", Val::F(vec![n], f));
    // surrender charge schedules
    let sc = Table::read(dir, &files["surr_charge_file"]);
    let (sid, rate, years) = (sc.strs("surr_charge_id"), sc.f64s("sc_per_1000_init"), sc.f64s("runoff_years"));
    let ids = mp.strs("surr_charge_id");
    let look = |v: &Vec<f64>| -> Vec<f64> { ids.iter().map(|id| sid.iter().position(|x| x == id).map(|p| v[p]).unwrap_or(f64::NAN)).collect() };
    put("surr_charge_rate_max", Val::F(vec![n], look(&rate)));
    put("surr_charge_runoff_years", Val::F(vec![n], look(&years)));
    put("has_surr_charge_schedule", Val::I(vec![n], ids.iter().map(|id| sid.contains(id) as i64).collect()));
    // COI rates by (sex, rate_class), in groupby order
    let coi = Table::read(dir, &files["coi_rates_file"]);
    let keys: Vec<String> = coi.strs("sex").iter().zip(coi.strs("rate_class")).map(|(s, c)| format!("{s}\u{1}{c}")).collect();
    let mut order: Vec<String> = keys.clone();
    order.sort();
    order.dedup();
    let mpk: Vec<String> = mp.strs("sex").iter().zip(mp.strs("rate_class")).map(|(s, c)| format!("{s}\u{1}{c}")).collect();
    put("coi_schedule", Val::I(vec![n], numbering(&order, &mpk)));
    let ages = coi.i64s("age");
    let rates = coi.f64s("coi_rate_guar_ann");
    let amax = *ages.iter().max().unwrap();
    let mut first = full_i(&[order.len() + 1], 0);
    let mut last = full_i(&[order.len() + 1], 0);
    let mut arr = full_f(&[order.len() + 1, amax as usize + 1], f64::NAN);
    for (s, key) in order.iter().enumerate() {
        let rows: Vec<usize> = rows_of(&keys, key).collect();
        first.seti(&[s + 1], rows.iter().map(|&i| ages[i]).min().unwrap());
        last.seti(&[s + 1], rows.iter().map(|&i| ages[i]).max().unwrap());
        for &i in &rows {
            arr.setf(&[s + 1, ages[i] as usize], rates[i]);
        }
    }
    put("coi_rate_first_ages", first);
    put("coi_rate_last_ages", last);
    put("coi_rate_array", arr);
    // corridor factors, mortality, lapse rates: tables keyed by one integer
    let cor = Table::read(dir, &files["corridor_file"]);
    let (a, _lo, hi) = by_key(&cor, "age", "corridor_factor");
    put("corridor_factor_array", a);
    put("corridor_age_last", Val::Is(hi));
    put("corridor_age_first", Val::Is(hi - cor.rows.len() as i64 + 1));
    let mt = Table::read(dir, &files["mort_table_file"]);
    let (a, _lo, hi) = by_key(&mt, "age", "mort_rate");
    put("mort_table_array", a);
    put("mort_age_last", Val::Is(hi));
    put("mort_age_first", Val::Is(hi - mt.rows.len() as i64 + 1));
    let lt = Table::read(dir, &files["lapse_table_file"]);
    let (a, _lo, hi) = by_key(&lt, "policy_year", "lapse_rate_ann");
    put("lapse_rate_array", a);
    put("lapse_last_year", Val::Is(hi));
    // return of premium
    let rop = Table::read(dir, &files["rop_file"]);
    let ann = rop.i64s("anniversary");
    let rl = ann.iter().copied().max().unwrap_or(0);
    put("rop_last_anniv", Val::Is(rl));
    let mut fl = full_i(&[rl as usize + 1], 0);
    for &k in &ann {
        fl.seti(&[k as usize], 1);
    }
    put("rop_anniv_flags", fl);
    put("rop_ratio_array", by_key(&rop, "anniversary", "refund_ratio").0);
    put("rop_rate_array", by_key(&rop, "anniversary", "exercise_rate").0);
    o
}
