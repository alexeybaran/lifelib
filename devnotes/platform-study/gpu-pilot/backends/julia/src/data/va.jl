# VA_US_SEC `Data` values, from its CSVs (model code, following VA_US_SEC/Data/__init__.py cell by cell;
# the input checks that refuse bad files are not kept).
function build_data(model_dir)
    R = data_refs(joinpath(model_dir, "Data", "__init__.py"))
    dir = dirname(model_dir)
    csv(f) = read_csv(joinpath(dir, R[f]))
    last = R["read_last_mth"]; width = R["read_last_sub_id"] + 1; lastage = R["read_last_age"]
    mp = csv("model_point_file"); n = mp.n
    D = Dict{String,Any}()
    D["point_id"] = ints(mp, "point_id")
    for c in ("age_at_entry", "duration_mth", "wd_start_age", "bonus_end_init")
        D[c] = ints(mp, c)
    end
    for c in ("policy_count", "premium", "premium_tax_rate", "wd_intensity", "gwb_pp_init", "gawa_pp_init", "gawa_pct_init",
              "bb_pp_init", "rb_pp_init", "np_pp_init", "rp_pp_init", "adj_pp_init", "sum_wd_pp_ytd_init",
              "free_wd_used_cum_pp_ytd_init", "gmdb_dfd_acc_pp_ytd_init", "gmdb_factor_acc_ytd_init",
              "rb_pp_prev_anniv_init", "stepup_base_pp_ytd_init", "phi_glwb_init")
        D[c] = num(mp, c)
    end
    D["has_wd_init"] = truthflag(mp, "has_wd_init"); D["wd_this_year_init"] = truthflag(mp, "wd_this_year_init")
    for (name, c, v) in (("is_stepup_annual", "glwb_stepup_basis", "annual_CV"), ("is_stepup_highest_quarterly", "glwb_stepup_basis", "highest_quarterly_CV"),
                         ("is_gmdb_rollup", "gmdb_option", "rollup"), ("is_gmdb_ratchet", "gmdb_option", "ratchet"), ("is_gmdb_basic", "gmdb_option", "basic"),
                         ("is_fee_reset_none", "fee_reset_rule", "none"), ("is_fee_reset_quinquennial", "fee_reset_rule", "quinquennial"),
                         ("is_fee_reset_vix", "fee_reset_rule", "vix"), ("is_rollup_fixed", "rollup_rule", "fixed"), ("is_rollup_cmt_linked", "rollup_rule", "cmt_linked"))
        D[name] = flag(mp, c, v)
    end
    sa = zeros(n, width); sa[:, 1] .= NaN
    for i in 1:width-1
        c = "sa_pp_init_$i"
        haskey(mp.cols, c) && (sa[:, i+1] = [isnan(x) ? 0.0 : x for x in num(mp, c)])
    end
    D["sa_pp_init_array"] = sa
    numbers(d, c) = [get(d, keyof(x), 0) for x in col(mp, c)]

    # fund sets (file order)
    ft = csv("fund_file"); fs = col(ft, "fund_set"); fsub = ints(ft, "sub_id")
    fnum = firstseen(fs, 1:ft.n); nf = length(fnum)
    D["fund_set_count"] = nf; D["fund_set_number"] = numbers(fnum, "fund_set")
    cnt = zeros(Int, nf + 1); ids = fill(-1, nf + 1, width - 1); idl = zeros(Int, nf + 1); held = zeros(Int, nf + 1, width)
    al = fill(NaN, nf + 1, width); fe = fill(NaN, nf + 1, width); fill_ = zeros(Int, nf + 1)
    alloc = num(ft, "alloc"); fexp = num(ft, "fund_expense")
    for j in 1:ft.n
        s = fnum[keyof(fs[j])] + 1; sub = fsub[j]
        cnt[s] += 1
        if 1 <= sub <= width - 1
            fill_[s] += 1; ids[s, fill_[s]] = sub
        end
        sub > idl[s] && (idl[s] = sub)
        if 1 <= sub < width
            held[s, sub+1] = 1; al[s, sub+1] = alloc[j]; fe[s, sub+1] = fexp[j]
        end
    end
    D["fund_sub_count"] = cnt; D["fund_sub_ids"] = ids; D["fund_sub_id_last"] = idl; D["fund_held"] = held
    D["alloc_array"] = al; D["fund_expense_array"] = fe

    # return scenarios: sorted by (scenario, sub, t); step functions
    rt = csv("return_scenario_file"); ord = sortrows(rt, "scenario_id", "sub_id", "t")
    sid = col(rt, "scenario_id"); rsub = ints(rt, "sub_id"); rtt = ints(rt, "t"); gr = num(rt, "gross_return")
    rnum = firstseen(sid, ord); nr = length(rnum)
    D["return_scenario_count"] = nr; D["return_scenario_number"] = numbers(rnum, "scenario_id")
    rfirst = fill(last + 1, nr + 1, width); arr = fill(NaN, nr + 1, width, last + 1)
    for (p, j) in enumerate(ord)
        s = rnum[keyof(sid[j])] + 1; sub = rsub[j]; start = rtt[j]
        1 <= sub < width && start < rfirst[s, sub+1] && (rfirst[s, sub+1] = start)
        e = last + 1
        if p < length(ord)
            j2 = ord[p+1]
            (keyof(sid[j2]) == keyof(sid[j]) && rsub[j2] == sub) && (e = min(rtt[j2], last + 1))
        end
        if 1 <= sub < width && start <= last
            for m in start:e-1
                arr[s, sub+1, m+1] = gr[j]
            end
        end
    end
    D["return_first_mths"] = rfirst; D["return_array"] = arr

    # rate scenarios
    rs = csv("rate_scenario_file"); ord = sortrows(rs, "scenario_id", "t")
    rid = col(rs, "scenario_id"); rst = ints(rs, "t")
    qnum = firstseen(rid, ord); nq = length(qnum)
    D["rate_scenario_count"] = nq; D["rate_scenario_number"] = numbers(qnum, "scenario_id")
    rf = fill(last + 1, nq + 1)
    for j in ord
        s = qnum[keyof(rid[j])] + 1; rst[j] < rf[s] && (rf[s] = rst[j])
    end
    D["rate_first_mths"] = rf
    for (name, c) in (("vix_sq_array", "vix_sq"), ("cmt10_array", "cmt10"))
        v = num(rs, c); out = fill(NaN, nq + 1, last + 1)
        for (p, j) in enumerate(ord)
            s = qnum[keyof(rid[j])] + 1; start = rst[j]; e = last + 1
            p < length(ord) && keyof(rid[ord[p+1]]) == keyof(rid[j]) && (e = min(rst[ord[p+1]], last + 1))
            start <= last && (out[s, start+1:e] .= v[j])
        end
        D[name] = out
    end

    # GAWA bands
    gt = csv("gawa_pct_file"); ord = sortrows(gt, "gawa_grid", "age_from")
    gg = col(gt, "gawa_grid"); ga = ints(gt, "age_from"); gp = num(gt, "gawa_pct")
    gnum = firstseen(gg, ord); ngr = length(gnum)
    D["gawa_grid_count"] = ngr; D["gawa_grid_number"] = numbers(gnum, "glwb_option")
    out = zeros(ngr + 1, lastage + 1); out[1, :] .= NaN; lb = zeros(Int, ngr + 1)
    for (p, j) in enumerate(ord)
        s = gnum[keyof(gg[j])] + 1; start = ga[j]; e = lastage + 1
        p < length(ord) && keyof(gg[ord[p+1]]) == keyof(gg[j]) && (e = min(ga[ord[p+1]], lastage + 1))
        start <= lastage && (out[s, start+1:e] .= gp[j])
        start > lb[s] && (lb[s] = start)
    end
    D["gawa_pct_array"] = out; D["gawa_last_band"] = lb
    # gawa_pct_zero_by_point
    z = zeros(Int, n); months = D["duration_mth"]; issued = D["age_at_entry"]; grids = col(mp, "glwb_option")
    for j in 1:n
        d = months[j]; d <= 0 && continue
        rows = [k for k in ord if keyof(gg[k]) == keyof(grids[j])]
        for a in issued[j]:(issued[j] + fld(d - 1, 12))
            h = -1; hp = NaN
            for k in rows
                (h < ga[k] <= a) && (h = ga[k]; hp = gp[k])
            end
            if h < 0 || hp == 0
                z[j] = 1; break
            end
        end
    end
    D["gawa_pct_zero_by_point"] = z

    # CDSC
    ct = csv("cdsc_file"); ord = sortrows(ct, "cdsc_schedule", "completed_years")
    cs = col(ct, "cdsc_schedule"); cy = ints(ct, "completed_years"); cr = num(ct, "surr_charge_rate")
    cnum = firstseen(cs, ord); nc = length(cnum)
    D["cdsc_count"] = nc; D["cdsc_number"] = numbers(cnum, "cdsc_schedule")
    ly = zeros(Int, nc + 1); out = fill(NaN, nc + 1, fld(last, 12) + 1)
    for j in ord
        s = cnum[keyof(cs[j])] + 1
        cy[j] > ly[s] && (ly[s] = cy[j])
        0 <= cy[j] <= fld(last, 12) && (out[s, cy[j]+1] = cr[j])
    end
    D["cdsc_last_years"] = ly; D["surr_charge_rate_array"] = out

    # transactions
    tt = csv("transaction_file"); ord = sortrows(tt, "txn_id", "t")
    ti = col(tt, "txn_id"); tm = ints(tt, "t")
    tnum = firstseen(ti, ord); nt = length(tnum)
    D["txn_count"] = nt; D["txn_number"] = numbers(tnum, "txn_id")
    for (name, c) in (("prem_amount_array", "prem_amount"), ("wd_amount_array", "wd_amount"))
        v = num(tt, c); out = zeros(nt + 1, last + 1); out[1, :] .= NaN
        for j in ord
            s = tnum[keyof(ti[j])] + 1
            0 <= tm[j] <= last && (out[s, tm[j]+1] = v[j])
        end
        D[name] = out
    end

    # mortality by sex (sorted) and age from mort_age_base
    mt = csv("mort_table_file"); mg = groupby_sorted(mt, "sex"); ma = ints(mt, "age"); mr = num(mt, "mort_rate")
    D["mort_schedule_count"] = length(mg); D["mort_schedule"] = keynumbers(first.(mg), col(mp, "sex"))
    D["mort_age_firsts"] = vcat(1, [minimum(ma[r]) for (_, r) in mg])
    D["mort_age_lasts"] = vcat(0, [maximum(ma[r]) for (_, r) in mg])
    D["mort_last_age"] = maximum(ma)
    base = max(minimum(ma), 0); D["mort_age_base"] = base
    out = fill(NaN, length(mg) + 1, max(lastage - base + 1, 0))
    for (s, (_, r)) in enumerate(mg), k in r
        base <= ma[k] <= lastage && (out[s+1, ma[k]-base+1] = mr[k])
    end
    D["mort_table_array"] = out
    D["read_last_mth"] = last; D["read_last_sub_id"] = width - 1; D["read_last_age"] = lastage
    return D
end
