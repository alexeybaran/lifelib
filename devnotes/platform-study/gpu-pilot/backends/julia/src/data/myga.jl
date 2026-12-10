# MYGA_US_SEC `Data` values, from its CSVs (model code: written for this model, following
# MYGA_US_SEC/Data/__init__.py cell by cell; the input checks that refuse bad files are not kept).
function build_data(model_dir)
    R = data_refs(joinpath(model_dir, "Data", "__init__.py"))
    dir = dirname(model_dir)
    csv(f) = read_csv(joinpath(dir, R[f]))
    mp = csv("model_point_file")
    D = Dict{String,Any}()
    D["point_id"] = ints(mp, "point_id")
    for c in ("age_at_entry", "duration_mth", "guar_period")
        D[c] = ints(mp, c)
    end
    D["policy_count"] = num(mp, "policy_count")
    for c in ("premium", "declared_rate_initial", "gmir", "mgsv_rate", "mgsv_annual_charge", "free_wd_rate",
              "mva_ref_yield_at_issue", "premium_tax_rate", "av_pp_init", "mgsv_pp_init", "prem_accum_gmir_pp_init",
              "interest_credited_pp_init", "interest_credited_pp_prev_anniv_init", "free_wd_allow_init",
              "free_wd_remain_init", "tax_basis_pp_init", "credit_rate_init", "mva_ref_yield_locked_init")
        D[c] = num(mp, c)
    end
    for (name, c, v) in (("is_wd_gross", "mgsv_wd_convention", "gross"), ("is_wd_net_of_charges", "mgsv_wd_convention", "net_of_charges"),
                         ("is_rollover", "renewal_architecture", "rollover"), ("is_annual_redeclare", "renewal_architecture", "annual_redeclare"),
                         ("is_pct_av", "free_wd_rule", "pct_av"), ("is_interest_only", "free_wd_rule", "interest_only"),
                         ("is_linear_duration", "mva_family", "linear_duration"), ("is_geometric", "mva_family", "geometric"),
                         ("is_declared_differential", "mva_family", "declared_differential"), ("is_cap_none", "mva_cap_rule", "none"),
                         ("is_cap_sym_sc", "mva_cap_rule", "sym_sc"), ("is_cap_min_sc_interest", "mva_cap_rule", "min_sc_interest"),
                         ("is_cap_asym_sc_snfl", "mva_cap_rule", "asym_sc_snfl"), ("is_cap_gmir_floor", "mva_cap_rule", "gmir_floor"))
        D[name] = flag(mp, c, v)
    end
    D["free_wd_mva_exempt"] = truthflag(mp, "free_wd_mva_exempt")

    # rate scenarios: step functions of t per scenario (groups in sorted order, numbered from 1)
    rs = csv("rate_scenario_file")
    rg = groupby_sorted(rs, "scenario_id")
    rt = ints(rs, "t")
    D["scenario_count"] = length(rg)
    D["scenario_number"] = keynumbers(first.(rg), col(mp, "scenario_id"))
    D["scenario_first_mths"] = vcat(0, [max(minimum(rt[r]), 0) for (_, r) in rg])
    last = min(max(maximum(rt), 0), R["read_last_mth"])
    D["scenario_last_mth"] = last
    for (name, c) in (("mva_ref_yield_array", "mva_ref_yield"), ("market_rate_array", "market_rate"))
        v = num(rs, c)
        out = fill(NaN, length(rg) + 1, last + 1)
        for (s, (_, r)) in enumerate(rg)
            pairs = sort(collect(zip(rt[r], v[r])))
            for j in eachindex(pairs)
                a = pairs[j][1]; b = j < length(pairs) ? pairs[j+1][1] : last + 1
                for m in max(a, 0):max(b, 0)-1
                    out[s+1, m+1] = pairs[j][2]
                end
            end
        end
        D[name] = out
    end

    # withdrawal schedules
    wd = csv("withdrawal_file")
    wg = groupby_sorted(wd, "wd_schedule_id")
    wt = ints(wd, "t"); wa = num(wd, "wd_amount")
    D["wd_schedule_count"] = length(wg)
    D["wd_schedule_number"] = keynumbers(first.(wg), col(mp, "wd_schedule_id"))
    wlast = min(max(maximum(wt), 0), R["read_last_mth"])
    D["wd_last_mth"] = wlast
    out = zeros(length(wg) + 1, wlast + 1); out[1, :] .= NaN
    for (s, (_, r)) in enumerate(wg), k in r
        0 <= wt[k] <= wlast && (out[s+1, wt[k]+1] = wa[k])
    end
    D["wd_amount_array"] = out

    # surrender charges by schedule (initial = 1, renewal = 2) and contract year
    sc = csv("surr_charge_file")
    sy = ints(sc, "contract_year"); sr = num(sc, "surr_charge_rate"); ss = col(sc, "schedule")
    keep = [k for k in 1:sc.n if ss[k] in ("initial", "renewal")]
    out = fill(NaN, 3, maximum(sy[keep]) + 1)
    lasts = zeros(Int, 3)
    for (s, name) in ((1, "initial"), (2, "renewal")), k in keep
        if ss[k] == name
            out[s+1, sy[k]+1] = sr[k]; lasts[s+1] = max(lasts[s+1], sy[k])
        end
    end
    D["surr_charge_array"] = out
    D["surr_charge_last_years"] = lasts

    # surrender charge age caps
    ca = csv("surr_charge_age_cap_file")
    ages = ints(ca, "age"); caps = num(ca, "surr_charge_cap")
    out = fill(NaN, maximum(ages) + 1); out[ages .+ 1] = caps
    D["surr_charge_age_cap_array"] = out
    D["surr_charge_age_cap_first"] = minimum(ages)
    D["surr_charge_age_cap_last"] = maximum(ages)

    # mortality by sex (schedule numbers in sorted order) and age
    mt = csv("mort_table_file")
    mg = groupby_sorted(mt, "sex")
    ma = ints(mt, "age"); mr = num(mt, "mort_rate")
    D["mort_schedule_count"] = length(mg)
    D["mort_schedule"] = keynumbers(first.(mg), col(mp, "sex"))
    D["mort_age_firsts"] = vcat(0, [minimum(ma[r]) for (_, r) in mg])
    D["mort_age_lasts"] = vcat(0, [maximum(ma[r]) for (_, r) in mg])
    out = fill(NaN, length(mg) + 1, maximum(ma) + 1)
    for (s, (_, r)) in enumerate(mg), k in r
        out[s+1, ma[k]+1] = mr[k]
    end
    D["mort_table_array"] = out

    # MVA factors by whole years remaining
    mf = csv("mva_factor_file")
    yr = ints(mf, "years_remaining")
    out = fill(NaN, maximum(yr) + 1, 2)
    out[yr .+ 1, 1] = num(mf, "factor_lo"); out[yr .+ 1, 2] = num(mf, "factor_hi")
    D["mva_factor_array"] = out
    D["mva_factor_last_year"] = maximum(yr)
    return D
end
