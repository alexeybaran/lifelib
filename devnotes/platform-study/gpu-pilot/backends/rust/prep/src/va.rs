//! Task P2, model code for VA_US_SEC: the `data.NAME` values its Projection reads, as its Data
//! formulas define them (validation of the input files not reproduced). Tables that the Data
//! formulas sort (`sort_index`) are walked in sorted key order; the fund table in file order.
use prep::*;
use std::collections::BTreeMap;
use std::path::Path;

/// numbering of keys in order of first appearance along `seq`
fn first_seen(seq: &[String]) -> Vec<String> {
    let mut v: Vec<String> = Vec::new();
    for k in seq {
        if !v.contains(k) {
            v.push(k.clone());
        }
    }
    v
}

/// rows sorted by (string key, int key)
fn sorted2(k1: &[String], k2: &[i64]) -> Vec<usize> {
    let mut ix: Vec<usize> = (0..k1.len()).collect();
    ix.sort_by(|&a, &b| (&k1[a], k2[a]).cmp(&(&k1[b], k2[b])));
    ix
}

/// a step table (key, start, value) walked in sorted order, filled into out[number, start..end]
fn steps_fill(k: &[String], t: &[i64], v: &[f64], order: &[usize], last: i64, out: &mut Val, number: &[String]) {
    for (j, &r) in order.iter().enumerate() {
        let s = number.iter().position(|x| x == &k[r]).unwrap() + 1;
        let mut end = last + 1;
        if j + 1 < order.len() && k[order[j + 1]] == k[r] {
            end = t[order[j + 1]].min(last + 1);
        }
        if t[r] <= last {
            for m in t[r].max(0)..end {
                out.setf(&[s, m as usize], v[r]);
            }
        }
    }
}

pub fn build(md: &Path) -> BTreeMap<String, Val> {
    let dir = md.parent().unwrap();
    let files = data_files(md);
    let refs = data_refs(md);
    let last = refs["read_last_mth"] as i64;
    let last_age = refs["read_last_age"] as i64;
    let last_sub = refs["read_last_sub_id"] as i64;
    let width = (last_sub + 1) as usize;
    let mp = Table::read(dir, &files["model_point_file"]);
    let n = mp.rows.len();
    let mut o: BTreeMap<String, Val> = BTreeMap::new();
    let mut put = |k: &str, v: Val| {
        o.insert(k.to_string(), v);
    };
    put("read_last_mth", Val::Is(last));
    put("read_last_age", Val::Is(last_age));
    put("read_last_sub_id", Val::Is(last_sub));
    put("point_id", Val::I(vec![n], mp.i64s("point_id")));
    for c in ["age_at_entry", "duration_mth", "wd_start_age", "bonus_end_init"] {
        put(c, Val::I(vec![n], mp.i64s(c)));
    }
    for c in ["policy_count", "premium", "premium_tax_rate", "wd_intensity", "gwb_pp_init", "gawa_pp_init", "gawa_pct_init",
        "bb_pp_init", "rb_pp_init", "np_pp_init", "rp_pp_init", "adj_pp_init", "sum_wd_pp_ytd_init",
        "free_wd_used_cum_pp_ytd_init", "gmdb_dfd_acc_pp_ytd_init", "gmdb_factor_acc_ytd_init", "rb_pp_prev_anniv_init",
        "stepup_base_pp_ytd_init", "phi_glwb_init"] {
        put(c, Val::F(vec![n], mp.f64s(c)));
    }
    for c in ["has_wd_init", "wd_this_year_init"] {
        let v: Vec<i64> = mp.strs(c).iter().map(|s| match s.trim() { "True" | "true" | "1" | "1.0" => 1, _ => 0 }).collect();
        put(c, Val::I(vec![n], v));
    }
    for (k, c, v) in [("is_stepup_annual", "glwb_stepup_basis", "annual_CV"), ("is_stepup_highest_quarterly", "glwb_stepup_basis", "highest_quarterly_CV"),
        ("is_gmdb_rollup", "gmdb_option", "rollup"), ("is_gmdb_ratchet", "gmdb_option", "ratchet"), ("is_gmdb_basic", "gmdb_option", "basic"),
        ("is_fee_reset_none", "fee_reset_rule", "none"), ("is_fee_reset_quinquennial", "fee_reset_rule", "quinquennial"),
        ("is_fee_reset_vix", "fee_reset_rule", "vix"), ("is_rollup_fixed", "rollup_rule", "fixed"), ("is_rollup_cmt_linked", "rollup_rule", "cmt_linked")] {
        put(k, Val::I(vec![n], mp.flag(c, v)));
    }
    // subaccount values at entry: [policy, width], column 0 NaN, missing columns 0
    let mut sa = full_f(&[n, width], 0.0);
    for p in 0..n {
        sa.setf(&[p, 0], f64::NAN);
    }
    for i in 1..width {
        let c = format!("sa_pp_init_{i}");
        if mp.has(&c) {
            for (p, x) in mp.f64s(&c).iter().enumerate() {
                sa.setf(&[p, i], if x.is_nan() { 0.0 } else { *x });
            }
        }
    }
    put("sa_pp_init_array", sa);
    // fund sets, in file order
    let ft = Table::read(dir, &files["fund_file"]);
    let (fs, fsub, falloc, fexp) = (ft.strs("fund_set"), ft.i64s("sub_id"), ft.f64s("alloc"), ft.f64s("fund_expense"));
    let fnum = first_seen(&fs);
    let nf = fnum.len();
    put("fund_set_number", Val::I(vec![n], numbering(&fnum, &mp.strs("fund_set"))));
    let mut cnt = full_i(&[nf + 1], 0);
    let mut ids = full_i(&[nf + 1, last_sub as usize], -1);
    let mut idl = full_i(&[nf + 1], 0);
    let mut held = full_i(&[nf + 1, width], 0);
    let mut al = full_f(&[nf + 1, width], f64::NAN);
    let mut fe = full_f(&[nf + 1, width], f64::NAN);
    let mut filled = vec![0usize; nf + 1];
    let mut counts = vec![0i64; nf + 1];
    let mut lasts = vec![0i64; nf + 1];
    for r in 0..fs.len() {
        let s = fnum.iter().position(|x| x == &fs[r]).unwrap() + 1;
        let sub = fsub[r];
        counts[s] += 1;
        if 1 <= sub && sub <= last_sub {
            ids.seti(&[s, filled[s]], sub);
            filled[s] += 1;
        }
        if sub > lasts[s] {
            lasts[s] = sub;
        }
        if 1 <= sub && (sub as usize) < width {
            held.seti(&[s, sub as usize], 1);
            al.setf(&[s, sub as usize], falloc[r]);
            fe.setf(&[s, sub as usize], fexp[r]);
        }
    }
    for s in 0..=nf {
        cnt.seti(&[s], counts[s]);
        idl.seti(&[s], lasts[s]);
    }
    put("fund_sub_count", cnt);
    put("fund_sub_ids", ids);
    put("fund_sub_id_last", idl);
    put("fund_held", held);
    put("alloc_array", al);
    put("fund_expense_array", fe);
    // return scenarios, sorted by (scenario_id, sub_id, t)
    let rt = Table::read(dir, &files["return_scenario_file"]);
    let (rsid, rsub, rtm, rret) = (rt.strs("scenario_id"), rt.i64s("sub_id"), rt.i64s("t"), rt.f64s("gross_return"));
    let mut rorder: Vec<usize> = (0..rsid.len()).collect();
    rorder.sort_by(|&a, &b| (&rsid[a], rsub[a], rtm[a]).cmp(&(&rsid[b], rsub[b], rtm[b])));
    let rnum = groups(&rsid);
    let nr = rnum.len();
    put("return_scenario_number", Val::I(vec![n], numbering(&rnum, &mp.strs("scenario_id"))));
    let mut rfirst = full_i(&[nr + 1, width], last + 1);
    let mut rarr = full_f(&[nr + 1, width, last as usize + 1], f64::NAN);
    for (j, &r) in rorder.iter().enumerate() {
        let s = rnum.iter().position(|x| x == &rsid[r]).unwrap() + 1;
        let sub = rsub[r];
        if 1 <= sub && (sub as usize) < width {
            if let Val::I(_, v) = &rfirst {
                let cur = v[s * width + sub as usize];
                if rtm[r] < cur {
                    rfirst.seti(&[s, sub as usize], rtm[r]);
                }
            }
            let mut end = last + 1;
            if j + 1 < rorder.len() && rsid[rorder[j + 1]] == rsid[r] && rsub[rorder[j + 1]] == sub {
                end = rtm[rorder[j + 1]].min(last + 1);
            }
            if rtm[r] <= last {
                for m in rtm[r].max(0)..end {
                    rarr.setf(&[s, sub as usize, m as usize], rret[r]);
                }
            }
        }
    }
    put("return_first_mths", rfirst);
    put("return_array", rarr);
    // rate scenarios, sorted by (scenario_id, t)
    let rs = Table::read(dir, &files["rate_scenario_file"]);
    let (ssid, stm) = (rs.strs("scenario_id"), rs.i64s("t"));
    let sorder = sorted2(&ssid, &stm);
    let snum = groups(&ssid);
    let ns = snum.len();
    put("rate_scenario_number", Val::I(vec![n], numbering(&snum, &mp.strs("scenario_id"))));
    let mut sfirst = full_i(&[ns + 1], last + 1);
    for &r in &sorder {
        let s = snum.iter().position(|x| x == &ssid[r]).unwrap() + 1;
        if let Val::I(_, v) = &sfirst {
            if stm[r] < v[s] {
                sfirst.seti(&[s], stm[r]);
            }
        }
    }
    put("rate_first_mths", sfirst);
    for col in ["vix_sq", "cmt10"] {
        let mut a = full_f(&[ns + 1, last as usize + 1], f64::NAN);
        steps_fill(&ssid, &stm, &rs.f64s(col), &sorder, last, &mut a, &snum);
        put(&format!("{col}_array"), a);
    }
    // GAWA percentage bands, sorted by (gawa_grid, age_from)
    let gt = Table::read(dir, &files["gawa_pct_file"]);
    let (gg, ga, gp) = (gt.strs("gawa_grid"), gt.i64s("age_from"), gt.f64s("gawa_pct"));
    let gorder = sorted2(&gg, &ga);
    let gnum = groups(&gg);
    let ng = gnum.len();
    put("gawa_grid_number", Val::I(vec![n], numbering(&gnum, &mp.strs("glwb_option"))));
    let mut garr = full_f(&[ng + 1, last_age as usize + 1], 0.0);
    for a in 0..=last_age as usize {
        garr.setf(&[0, a], f64::NAN);
    }
    steps_fill(&gg, &ga, &gp, &gorder, last_age, &mut garr, &gnum);
    put("gawa_pct_array", garr);
    let mut glast = full_i(&[ng + 1], 0);
    for &r in &gorder {
        let s = gnum.iter().position(|x| x == &gg[r]).unwrap() + 1;
        if let Val::I(_, v) = &glast {
            if ga[r] > v[s] {
                glast.seti(&[s], ga[r]);
            }
        }
    }
    put("gawa_last_band", glast);
    // a point in force whose GAWA percentage was 0 at some attained age so far
    let (months, issued, grids) = (mp.i64s("duration_mth"), mp.i64s("age_at_entry"), mp.strs("glwb_option"));
    let mut zero = vec![0i64; n];
    for j in 0..n {
        let d = months[j];
        if d <= 0 {
            continue;
        }
        let band: Vec<(i64, f64)> = gorder.iter().filter(|&&r| gg[r] == grids[j]).map(|&r| (ga[r], gp[r])).collect();
        for a in issued[j]..issued[j] + (d - 1).div_euclid(12) + 1 {
            let mut h: Option<f64> = None;
            let mut hs = -1;
            for &(b, p) in &band {
                if hs < b && b <= a {
                    hs = b;
                    h = Some(p);
                }
            }
            if h.is_none() || h == Some(0.0) {
                zero[j] = 1;
                break;
            }
        }
    }
    put("gawa_pct_zero_by_point", Val::I(vec![n], zero));
    // CDSC schedules, sorted by (schedule, completed_years)
    let ct = Table::read(dir, &files["cdsc_file"]);
    let (cs, cy, cr) = (ct.strs("cdsc_schedule"), ct.i64s("completed_years"), ct.f64s("surr_charge_rate"));
    let corder = sorted2(&cs, &cy);
    let cnum = groups(&cs);
    let nc = cnum.len();
    put("cdsc_number", Val::I(vec![n], numbering(&cnum, &mp.strs("cdsc_schedule"))));
    let ylast = last.div_euclid(12);
    let mut clast = full_i(&[nc + 1], 0);
    let mut carr = full_f(&[nc + 1, ylast as usize + 1], f64::NAN);
    for &r in &corder {
        let s = cnum.iter().position(|x| x == &cs[r]).unwrap() + 1;
        if let Val::I(_, v) = &clast {
            if cy[r] > v[s] {
                clast.seti(&[s], cy[r]);
            }
        }
        if 0 <= cy[r] && cy[r] <= ylast {
            carr.setf(&[s, cy[r] as usize], cr[r]);
        }
    }
    put("cdsc_last_years", clast);
    put("surr_charge_rate_array", carr);
    // transactions, sorted by (txn_id, t)
    let tt = Table::read(dir, &files["transaction_file"]);
    let (tid, ttm) = (tt.strs("txn_id"), tt.i64s("t"));
    let torder = sorted2(&tid, &ttm);
    let tnum = groups(&tid);
    let nt = tnum.len();
    put("txn_number", Val::I(vec![n], numbering(&tnum, &mp.strs("txn_id"))));
    for (col, name) in [("prem_amount", "prem_amount_array"), ("wd_amount", "wd_amount_array")] {
        let v = tt.f64s(col);
        let mut a = full_f(&[nt + 1, last as usize + 1], 0.0);
        for m in 0..=last as usize {
            a.setf(&[0, m], f64::NAN);
        }
        for &r in &torder {
            let s = tnum.iter().position(|x| x == &tid[r]).unwrap() + 1;
            if 0 <= ttm[r] && ttm[r] <= last {
                a.setf(&[s, ttm[r] as usize], v[r]);
            }
        }
        put(name, a);
    }
    // mortality by sex
    let mt = Table::read(dir, &files["mort_table_file"]);
    let (msex, mage, mrate) = (mt.strs("sex"), mt.i64s("age"), mt.f64s("mort_rate"));
    let mnum = groups(&msex);
    let nm = mnum.len();
    put("mort_schedule", Val::I(vec![n], numbering(&mnum, &mp.strs("sex"))));
    let amin = *mage.iter().min().unwrap();
    let amax = *mage.iter().max().unwrap();
    put("mort_last_age", Val::Is(amax));
    let base = amin.max(0);
    put("mort_age_base", Val::Is(base));
    let mut mf = full_i(&[nm + 1], 0);
    mf.seti(&[0], 1);
    let mut ml = full_i(&[nm + 1], 0);
    let mut marr = full_f(&[nm + 1, (last_age - base + 1).max(0) as usize], f64::NAN);
    for (s, key) in mnum.iter().enumerate() {
        let rows: Vec<usize> = rows_of(&msex, key).collect();
        mf.seti(&[s + 1], rows.iter().map(|&i| mage[i]).min().unwrap());
        ml.seti(&[s + 1], rows.iter().map(|&i| mage[i]).max().unwrap());
        for &i in &rows {
            if base <= mage[i] && mage[i] <= last_age {
                marr.setf(&[s + 1, (mage[i] - base) as usize], mrate[i]);
            }
        }
    }
    put("mort_age_firsts", mf);
    put("mort_age_lasts", ml);
    put("mort_table_array", marr);
    o
}
