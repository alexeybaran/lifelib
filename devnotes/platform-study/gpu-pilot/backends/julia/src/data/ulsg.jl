# ULSG_US_SEC `Data` values, from its CSVs (model code, following ULSG_US_SEC/Data/__init__.py cell by
# cell; the input checks that refuse bad files are not kept).
function build_data(model_dir)
    R = data_refs(joinpath(model_dir, "Data", "__init__.py"))
    dir = dirname(model_dir)
    csv(f) = read_csv(joinpath(dir, R[f]))
    mp = csv("model_point_file")
    D = Dict{String,Any}()
    D["point_id"] = ints(mp, "point_id")
    for c in ("age_at_entry", "guarantee_age", "duration_mth", "grace_mth_init")
        D[c] = ints(mp, c)
    end
    D["coi_rate_dp"] = ints_or(mp, "coi_rate_dp", -1)
    for c in ("sum_assured", "policy_count", "premium_pp_ann", "wd_pp", "load_prem_rate", "av_pp_init", "sg_pp_init",
              "loan_bal_init", "cum_prem_init", "prem_persistency_override")
        D[c] = num(mp, c)
    end
    D["has_prem_persistency_override"] = [isempty(strip(x)) ? 0 : 1 for x in col(mp, "prem_persistency_override")]
    D["has_surr_charge"] = [lowercase(strip(x)) == "true" ? 1 : 0 for x in col(mp, "has_surr_charge")]
    D["rop_elected"] = [lowercase(strip(x)) == "true" ? 1 : 0 for x in col(mp, "rop_elected")]
    D["is_level_premium"] = flag(mp, "premium_type", "LEVEL")
    D["is_single_premium"] = flag(mp, "premium_type", "SINGLE")
    D["is_ten_pay_premium"] = flag(mp, "premium_type", "TEN_PAY")
    D["premium_freq"] = [get(Dict("A" => 1, "S" => 2, "Q" => 4, "M" => 12), x, 0) for x in col(mp, "premium_mode")]
    cf = csv("class_factor_file")
    D["class_factor"] = lookup(cf, "rate_class", "factor", col(mp, "rate_class"))
    D["class_count"] = cf.n
    sc = csv("surr_charge_file")
    D["surr_charge_rate_max"] = lookup(sc, "surr_charge_id", "sc_per_1000_init", col(mp, "surr_charge_id"))
    D["surr_charge_runoff_years"] = lookup(sc, "surr_charge_id", "runoff_years", col(mp, "surr_charge_id"))
    known = Set(keyof.(col(sc, "surr_charge_id")))
    D["has_surr_charge_schedule"] = [keyof(x) in known ? 1 : 0 for x in col(mp, "surr_charge_id")]
    D["surr_charge_count"] = sc.n

    # COI rates by (sex, rate_class) schedule and age
    cr = csv("coi_rates_file")
    g = groupby_sorted2(cr, "sex", "rate_class")
    age = ints(cr, "age"); rate = num(cr, "coi_rate_guar_ann")
    D["coi_schedules"] = length(g)
    D["coi_schedule"] = [something(findfirst(k -> k == (keyof(s), keyof(c)), first.(g)), 0)
                         for (s, c) in zip(col(mp, "sex"), col(mp, "rate_class"))]
    D["coi_rate_first_ages"] = vcat(0, [minimum(age[r]) for (_, r) in g])
    D["coi_rate_last_ages"] = vcat(0, [maximum(age[r]) for (_, r) in g])
    out = fill(NaN, length(g) + 1, maximum(age) + 1)
    for (s, (_, r)) in enumerate(g), k in r
        out[s+1, age[k]+1] = rate[k]
    end
    D["coi_rate_array"] = out

    # tables by age / year / anniversary
    function keyed(f, keycol, c)
        t = csv(f); k = ints(t, keycol)
        out = fill(NaN, maximum(k) + 1); out[k .+ 1] = num(t, c)
        return t, k, out
    end
    t, k, out = keyed("corridor_file", "age", "corridor_factor")
    D["corridor_factor_array"] = out; D["corridor_age_last"] = maximum(k); D["corridor_age_first"] = maximum(k) - t.n + 1
    t, k, out = keyed("mort_table_file", "age", "mort_rate")
    D["mort_table_array"] = out; D["mort_age_last"] = maximum(k); D["mort_age_first"] = maximum(k) - t.n + 1
    t, k, out = keyed("lapse_table_file", "policy_year", "lapse_rate_ann")
    D["lapse_rate_array"] = out; D["lapse_last_year"] = maximum(k)
    t, k, out = keyed("rop_file", "anniversary", "refund_ratio")
    D["rop_ratio_array"] = out; D["rop_last_anniv"] = t.n > 0 ? maximum(k) : 0; D["rop_count"] = t.n
    _, _, out = keyed("rop_file", "anniversary", "exercise_rate")
    D["rop_rate_array"] = out
    fl = zeros(Int, maximum(k) + 1); fl[k .+ 1] .= 1
    D["rop_anniv_flags"] = fl
    return D
end
