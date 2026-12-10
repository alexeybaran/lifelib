//! Task P2, model code for MYGA_US_SEC: the `data.NAME` values its Projection reads, as its Data
//! formulas define them (validation of the input files not reproduced).
use prep::*;
use std::collections::BTreeMap;
use std::path::Path;

pub fn build(md: &Path) -> BTreeMap<String, Val> {
    let dir = md.parent().unwrap();
    let files = data_files(md);
    let refs = data_refs(md);
    let read_last_mth = refs["read_last_mth"] as i64;
    let mp = Table::read(dir, &files["model_point_file"]);
    let n = mp.rows.len();
    let mut o: BTreeMap<String, Val> = BTreeMap::new();
    let mut put = |k: &str, v: Val| {
        o.insert(k.to_string(), v);
    };
    // per policy
    put("point_id", Val::I(vec![n], mp.i64s("point_id")));
    for c in ["age_at_entry", "duration_mth", "guar_period"] {
        put(c, Val::I(vec![n], mp.i64s(c)));
    }
    for c in ["policy_count", "premium", "declared_rate_initial", "gmir", "mgsv_rate", "mgsv_annual_charge", "free_wd_rate",
        "mva_ref_yield_at_issue", "premium_tax_rate", "av_pp_init", "mgsv_pp_init", "prem_accum_gmir_pp_init",
        "interest_credited_pp_init", "interest_credited_pp_prev_anniv_init", "free_wd_allow_init", "free_wd_remain_init",
        "credit_rate_init", "mva_ref_yield_locked_init"] {
        put(c, Val::F(vec![n], mp.f64s(c)));
    }
    for (k, c, v) in [("is_wd_gross", "mgsv_wd_convention", "gross"), ("is_wd_net_of_charges", "mgsv_wd_convention", "net_of_charges"),
        ("is_rollover", "renewal_architecture", "rollover"), ("is_annual_redeclare", "renewal_architecture", "annual_redeclare"),
        ("is_pct_av", "free_wd_rule", "pct_av"), ("is_interest_only", "free_wd_rule", "interest_only"),
        ("is_linear_duration", "mva_family", "linear_duration"), ("is_geometric", "mva_family", "geometric"),
        ("is_declared_differential", "mva_family", "declared_differential"), ("is_cap_none", "mva_cap_rule", "none"),
        ("is_cap_sym_sc", "mva_cap_rule", "sym_sc"), ("is_cap_min_sc_interest", "mva_cap_rule", "min_sc_interest"),
        ("is_cap_asym_sc_snfl", "mva_cap_rule", "asym_sc_snfl"), ("is_cap_gmir_floor", "mva_cap_rule", "gmir_floor")] {
        put(k, Val::I(vec![n], mp.flag(c, v)));
    }
    put("free_wd_mva_exempt", Val::I(vec![n], mp.truthy("free_wd_mva_exempt")));
    // rate scenarios: step functions per scenario, [count + 1, last + 1], row 0 NaN
    let rs = Table::read(dir, &files["rate_scenario_file"]);
    let sid = rs.strs("scenario_id");
    let st = rs.i64s("t");
    let order = groups(&sid);
    put("scenario_number", Val::I(vec![n], numbering(&order, &mp.strs("scenario_id"))));
    let last = st.iter().copied().max().unwrap().max(0).min(read_last_mth);
    put("scenario_last_mth", Val::Is(last));
    let mut first = full_i(&[order.len() + 1], 0);
    for (s, key) in order.iter().enumerate() {
        let m = rows_of(&sid, key).map(|i| st[i]).min().unwrap();
        first.seti(&[s + 1], m.max(0));
    }
    put("scenario_first_mths", first);
    for col in ["mva_ref_yield", "market_rate"] {
        let lv = rs.f64s(col);
        let mut a = full_f(&[order.len() + 1, last as usize + 1], f64::NAN);
        for (s, key) in order.iter().enumerate() {
            let mut pairs: Vec<(i64, f64)> = rows_of(&sid, key).map(|i| (st[i], lv[i])).collect();
            pairs.sort_by(|x, y| x.partial_cmp(y).unwrap());
            for j in 0..pairs.len() {
                let start = pairs[j].0.max(0);
                let end = if j + 1 < pairs.len() { pairs[j + 1].0 } else { last + 1 }.max(0);
                for t in start..end.min(last + 1) {
                    a.setf(&[s + 1, t as usize], pairs[j].1);
                }
            }
        }
        put(&format!("{col}_array"), a);
    }
    // withdrawal schedules
    let wd = Table::read(dir, &files["withdrawal_file"]);
    let wid = wd.strs("wd_schedule_id");
    let wt = wd.i64s("t");
    let wa = wd.f64s("wd_amount");
    let worder = groups(&wid);
    put("wd_schedule_number", Val::I(vec![n], numbering(&worder, &mp.strs("wd_schedule_id"))));
    let wlast = wt.iter().copied().max().unwrap().max(0).min(read_last_mth);
    put("wd_last_mth", Val::Is(wlast));
    let mut a = full_f(&[worder.len() + 1, wlast as usize + 1], 0.0);
    for t in 0..=wlast as usize {
        a.setf(&[0, t], f64::NAN);
    }
    for (s, key) in worder.iter().enumerate() {
        for i in rows_of(&wid, key) {
            if 0 <= wt[i] && wt[i] <= wlast {
                a.setf(&[s + 1, wt[i] as usize], wa[i]);
            }
        }
    }
    put("wd_amount_array", a);
    // surrender charges: schedules 'initial' (1) and 'renewal' (2)
    let sc = Table::read(dir, &files["surr_charge_file"]);
    let ss = sc.strs("schedule");
    let sy = sc.i64s("contract_year");
    let sr = sc.f64s("surr_charge_rate");
    let mut lasty = full_i(&[3], 0);
    let kept: Vec<usize> = (0..ss.len()).filter(|&i| ss[i] == "initial" || ss[i] == "renewal").collect();
    let maxy = kept.iter().map(|&i| sy[i]).max().unwrap();
    let mut arr = full_f(&[3, maxy as usize + 1], f64::NAN);
    for (s, name) in [(1usize, "initial"), (2, "renewal")] {
        let ys: Vec<usize> = rows_of(&ss, name).collect();
        lasty.seti(&[s], ys.iter().map(|&i| sy[i]).max().unwrap());
        for &i in &ys {
            arr.setf(&[s, sy[i] as usize], sr[i]);
        }
    }
    put("surr_charge_last_years", lasty);
    put("surr_charge_array", arr);
    // surrender charge age caps
    let ac = Table::read(dir, &files["surr_charge_age_cap_file"]);
    let ages = ac.i64s("age");
    let caps = ac.f64s("surr_charge_cap");
    let (amin, amax) = (*ages.iter().min().unwrap(), *ages.iter().max().unwrap());
    put("surr_charge_age_cap_first", Val::Is(amin));
    put("surr_charge_age_cap_last", Val::Is(amax));
    let mut ca = full_f(&[amax as usize + 1], f64::NAN);
    for i in 0..ages.len() {
        ca.setf(&[ages[i] as usize], caps[i]);
    }
    put("surr_charge_age_cap_array", ca);
    // mortality by sex
    let mt = Table::read(dir, &files["mort_table_file"]);
    let sex = mt.strs("sex");
    let mage = mt.i64s("age");
    let mrate = mt.f64s("mort_rate");
    let sorder = groups(&sex);
    put("mort_schedule", Val::I(vec![n], numbering(&sorder, &mp.strs("sex"))));
    let mut f = full_i(&[sorder.len() + 1], 0);
    let mut l = full_i(&[sorder.len() + 1], 0);
    let lastage = *mage.iter().max().unwrap();
    let mut ma = full_f(&[sorder.len() + 1, lastage as usize + 1], f64::NAN);
    for (s, key) in sorder.iter().enumerate() {
        let rows: Vec<usize> = rows_of(&sex, key).collect();
        f.seti(&[s + 1], rows.iter().map(|&i| mage[i]).min().unwrap());
        l.seti(&[s + 1], rows.iter().map(|&i| mage[i]).max().unwrap());
        for &i in &rows {
            ma.setf(&[s + 1, mage[i] as usize], mrate[i]);
        }
    }
    put("mort_age_firsts", f);
    put("mort_age_lasts", l);
    put("mort_table_array", ma);
    // MVA factors
    let mv = Table::read(dir, &files["mva_factor_file"]);
    let yrs = mv.i64s("years_remaining");
    let (lo, hi) = (mv.f64s("factor_lo"), mv.f64s("factor_hi"));
    let ymax = *yrs.iter().max().unwrap();
    put("mva_factor_last_year", Val::Is(ymax));
    let mut fa = full_f(&[ymax as usize + 1, 2], f64::NAN);
    for i in 0..yrs.len() {
        fa.setf(&[yrs[i] as usize, 0], lo[i]);
        fa.setf(&[yrs[i] as usize, 1], hi[i]);
    }
    put("mva_factor_array", fa);
    o
}
