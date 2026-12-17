using System.Globalization;
using System.Text.Json;
using Microsoft.VisualBasic.FileIO;

namespace NativeStudy;

public sealed partial class InputBook
{
    static partial void ReadCsv(string products, string model, Dictionary<string, object> fields,
        List<JsonElement> policies)
    {
        string folder = model switch
        {
            "myga" => "fixed_deferred_annuity",
            "va" => "variable_annuity",
            "ulsg" => "guaranteed_ul",
            _ => throw new InvalidDataException($"Unsupported CSV product {model}")
        };
        var book = new CsvSource(Path.Combine(products, folder), fields);
        book.Load(model, policies);
    }

    // The SEC products number schedules from one, leaving row zero for
    // unknown keys. Arrays use the same row-major strides as Table<T>.
    private sealed class CsvSource(string folder, Dictionary<string, object> fields)
    {
        private static readonly double Missing = BitConverter.Int64BitsToDouble(0x7ff8000000000000);
        private Row[] points = [];

        private sealed record Row(Dictionary<string,string> Values)
        {
            public string this[string name] => Values[name];
            // Policy IDs are labels and can be larger than 2^53.
            public long PointId => long.Parse(this["point_id"],NumberStyles.Integer,CultureInfo.InvariantCulture);
            public double Number(string name)
            {
                double n = double.Parse(this[name], NumberStyles.Float, CultureInfo.InvariantCulture);
                return double.IsFinite(n) ? n : throw new InvalidDataException($"Non-finite {name}");
            }
            public int Int(string name)
            {
                double n = Number(name);
                return n == Math.Truncate(n) ? checked((int)n) : throw new InvalidDataException($"Non-integral {name}");
            }
            public bool Yes(string name) => bool.Parse(this[name]);
        }

        private Row[] Read(string name)
        {
            string file = Path.Combine(folder,name + ".csv");
            using var parser = new TextFieldParser(file) { TrimWhiteSpace=false, HasFieldsEnclosedInQuotes=true };
            parser.SetDelimiters(",");
            var headers = parser.ReadFields() ?? throw new InvalidDataException($"Empty CSV {file}");
            var result = new List<Row>();
            while (!parser.EndOfData)
            {
                var values = parser.ReadFields();
                if (values?.Length != headers.Length)
                    throw new InvalidDataException($"Invalid field count at {file} line {parser.LineNumber}");
                result.Add(new Row(headers.Zip(values).ToDictionary(p => p.First,p => p.Second,StringComparer.Ordinal)));
            }
            return result.Count == 0 ? throw new InvalidDataException($"No data in {file}") : result.ToArray();
        }

        private T[] Add<T>(string name,T[] data,params int[] shape)
        {
            fields.Add(name,new Table<T>(data,shape.Length == 0 ? [data.Length] : shape));
            return data;
        }

        private long[] Integers(string name,params int[] shape) =>
            Add(name,new long[shape.Aggregate(1,(a,b) => checked(a*b))],shape);

        private double[] Rates(string name,params int[] shape)
        {
            var a = Add(name,new double[shape.Aggregate(1,(x,y) => checked(x*y))],shape);
            Array.Fill(a,Missing);
            return a;
        }

        private void PolicyIndex(string name,Func<Row,long> key) => Add(name,points.Select(key).ToArray());
        private void Flag(string name,Func<Row,bool> predicate) => PolicyIndex(name,r => predicate(r) ? 1 : 0);
        private void Numbers(string names)
        {
            foreach (string name in names.Split(' ',StringSplitOptions.RemoveEmptyEntries))
                Add(name,points.Select(r => r.Number(name)).ToArray());
        }

        private void Options(string field,string prefix,string options)
        {
            foreach (var option in options.Split(' '))
                Flag("is_"+prefix+option,r => r[field] == option);
        }

        // Every schedule has a unique, sorted axis. A step value remains
        // in effect up to the next supplied observation.
        private static Row[] Ordered(IEnumerable<Row> source,string axis)
        {
            var rows = source.OrderBy(r => r.Int(axis)).ToArray();
            if (rows.Select(r => r.Int(axis)).Distinct().Count() != rows.Length)
                throw new InvalidDataException($"Duplicate {axis} in schedule");
            return rows;
        }

        private static void Steps(double[] target,int start,int width,Row[] rows,string axis,string column)
        {
            for (int j=0;j<rows.Length;j++)
            {
                int first = Math.Clamp(rows[j].Int(axis),0,width);
                int next = j+1 < rows.Length ? Math.Clamp(rows[j+1].Int(axis),0,width) : width;
                Array.Fill(target,rows[j].Number(column),start+first,next-first);
            }
        }

        private (int Number,Row[] Rows)[] Groups(Row[] rows,string column,string field,
            string? pointColumn=null,bool keepOrder=false)
        {
            var groups = rows.GroupBy(r => r[column],StringComparer.Ordinal);
            if (!keepOrder) groups = groups.OrderBy(g => g.Key,StringComparer.Ordinal);
            var ids = groups.Select((g,i) => (g.Key,Number:i+1,Rows:g.ToArray())).ToArray();
            var index = ids.ToDictionary(g => g.Key,g => g.Number,StringComparer.Ordinal);
            PolicyIndex(field,r => index.GetValueOrDefault(r[pointColumn ?? column]));
            return ids.Select(g => (g.Number,g.Rows)).ToArray();
        }

        public void Load(string model,List<JsonElement> metadata)
        {
            points = Read("model_point_table_sec");
            if (points.Select(r => r.PointId).Distinct().Count() != points.Length)
                throw new InvalidDataException("Duplicate policy point_id");
            metadata.AddRange(points.Select(r => JsonSerializer.SerializeToElement(r.Values)));
            PolicyIndex("point_id",r => r.PointId);
            foreach (string name in new[]{"age_at_entry","duration_mth"})
                PolicyIndex(name,r => r.Int(name));
            Numbers("policy_count");
            if (model == "ulsg") { UniversalLife(); return; }
            Numbers("premium premium_tax_rate");
            var mort = Read("mort_table");
            var groups = Groups(mort,"sex","mort_schedule");
            int first = model == "va" ? mort.Min(r => r.Int("age")) : 0;
            int last = mort.Max(r => r.Int("age"));
            if (model == "va")
            {
                fields.Add("mort_age_base",(long)first);
                fields.Add("mort_last_age",(long)last);
                last = LastAge;
            }
            int width = last-first+1;
            var low = Integers("mort_age_firsts",groups.Length+1);
            var high = Integers("mort_age_lasts",groups.Length+1);
            var table = Rates("mort_table_array",groups.Length+1,width);
            if (model == "va") low[0] = 1;
            foreach (var (n,rows) in groups)
            {
                var ordered = Ordered(rows,"age");
                low[n] = ordered[0].Int("age");
                high[n] = ordered[^1].Int("age");
                foreach (var r in rows)
                    if (r.Int("age") <= last) table[n*width+r.Int("age")-first] = r.Number("mort_rate");
            }
            if (model == "va") VariableAnnuity();
            else FixedAnnuity();
        }

        private void FixedAnnuity()
        {
            PolicyIndex("guar_period",r => r.Int("guar_period"));
            Numbers("declared_rate_initial gmir mgsv_rate mgsv_annual_charge free_wd_rate mva_ref_yield_at_issue " +
                "tax_basis_pp_init av_pp_init mgsv_pp_init prem_accum_gmir_pp_init interest_credited_pp_init " +
                "interest_credited_pp_prev_anniv_init free_wd_allow_init free_wd_remain_init credit_rate_init mva_ref_yield_locked_init");
            Flag("free_wd_mva_exempt",r => r.Yes("free_wd_mva_exempt"));
            Options("mgsv_wd_convention","wd_","gross net_of_charges");
            Options("renewal_architecture","","rollover annual_redeclare");
            Options("free_wd_rule","","pct_av interest_only");
            Options("mva_family","","linear_duration geometric declared_differential");
            Options("mva_cap_rule","cap_","none sym_sc min_sc_interest asym_sc_snfl gmir_floor");

            var factors = Ordered(Read("mva_factor_table"),"years_remaining");
            int last = factors[^1].Int("years_remaining");
            fields.Add("mva_factor_last_year",(long)last);
            var mva = Rates("mva_factor_array",last+1,2);
            foreach (var r in factors)
            {
                int i = r.Int("years_remaining")*2;
                mva[i] = r.Number("factor_lo");
                mva[i+1] = r.Number("factor_hi");
            }
            var caps = Ordered(Read("surr_charge_age_cap"),"age");
            fields.Add("surr_charge_age_cap_first",(long)caps[0].Int("age"));
            fields.Add("surr_charge_age_cap_last",(long)caps[^1].Int("age"));
            var cap = Rates("surr_charge_age_cap_array",caps[^1].Int("age")+1);
            foreach (var r in caps) cap[r.Int("age")] = r.Number("surr_charge_cap");
            var charges = Read("surr_charge_table");
            int years = charges.Max(r => r.Int("contract_year"))+1;
            var rates = Rates("surr_charge_array",3,years);
            var until = Integers("surr_charge_last_years",3);
            foreach (var r in charges)
            {
                int i = r["schedule"] switch { "initial"=>1, "renewal"=>2, _=>throw new InvalidDataException("Unknown charge schedule") };
                int year = r.Int("contract_year");
                rates[i*years+year] = r.Number("surr_charge_rate");
                until[i] = Math.Max(until[i],year);
            }
            var market = Read("rate_scenario");
            int months = Math.Clamp(market.Max(r => r.Int("t")),0,1321)+1;
            fields.Add("scenario_last_mth",(long)months-1);
            var scenarios = Groups(market,"scenario_id","scenario_number");
            var starts = Integers("scenario_first_mths",scenarios.Length+1);
            var yields = Rates("mva_ref_yield_array",starts.Length,months);
            var marketRates = Rates("market_rate_array",starts.Length,months);
            foreach (var (n,rows) in scenarios)
            {
                var steps = Ordered(rows,"t");
                starts[n] = Math.Max(0,steps[0].Int("t"));
                Steps(yields,n*months,months,steps,"t","mva_ref_yield");
                Steps(marketRates,n*months,months,steps,"t","market_rate");
            }
            var wd = Read("withdrawal_table");
            int count = Math.Clamp(wd.Max(r => r.Int("t")),0,1321)+1;
            fields.Add("wd_last_mth",(long)count-1);
            var schedules = Groups(wd,"wd_schedule_id","wd_schedule_number");
            var amounts = Rates("wd_amount_array",schedules.Length+1,count);
            Array.Clear(amounts,count,amounts.Length-count);
            foreach (var (n,rows) in schedules)
                foreach (var r in Ordered(rows,"t"))
                    if ((uint)r.Int("t") < count) amounts[n*count+r.Int("t")] = r.Number("wd_amount");
        }

        // The SEC VA source defines these inclusive read limits independently
        // of a particular valuation date or the number of input policies.
        private const int LastAge = 120, LastMonth = 1141, LastFund = 9;

        private void VariableAnnuity()
        {
            const int months = LastMonth+1, funds = LastFund+1, ages = LastAge+1;
            fields.Add("read_last_age",(long)LastAge);
            fields.Add("read_last_mth",(long)LastMonth);
            fields.Add("read_last_sub_id",(long)LastFund);
            PolicyIndex("bonus_end_init",r => r.Int("bonus_end_init"));
            PolicyIndex("wd_start_age",r => r.Int("wd_start_age"));
            Numbers("wd_intensity gwb_pp_init gawa_pp_init gawa_pct_init bb_pp_init rb_pp_init np_pp_init rp_pp_init " +
                "adj_pp_init sum_wd_pp_ytd_init free_wd_used_cum_pp_ytd_init gmdb_dfd_acc_pp_ytd_init gmdb_factor_acc_ytd_init " +
                "rb_pp_prev_anniv_init stepup_base_pp_ytd_init phi_glwb_init");
            Flag("has_wd_init",r => r.Yes("has_wd_init"));
            Flag("wd_this_year_init",r => r.Yes("wd_this_year_init"));
            Flag("is_stepup_annual",r => r["glwb_stepup_basis"] == "annual_CV");
            Flag("is_stepup_highest_quarterly",r => r["glwb_stepup_basis"] == "highest_quarterly_CV");
            Options("gmdb_option","gmdb_","rollup ratchet basic");
            Options("fee_reset_rule","fee_reset_","none quinquennial vix");
            Options("rollup_rule","rollup_","fixed cmt_linked");

            var initial = Rates("sa_pp_init_array",points.Length,funds);
            for (int j=0;j<points.Length;j++)
                for (int i=1;i<funds;i++)
                {
                    string key = $"sa_pp_init_{i}";
                    initial[j*funds+i] = string.IsNullOrEmpty(points[j].Values.GetValueOrDefault(key)) ? 0 : points[j].Number(key);
                }
            var sets = Groups(Read("fund_table"),"fund_set","fund_set_number",keepOrder:true);
            int size = sets.Length+1;
            var count = Integers("fund_sub_count",size);
            var ids = Integers("fund_sub_ids",size,LastFund);
            Array.Fill(ids,-1L);
            var last = Integers("fund_sub_id_last",size);
            var held = Integers("fund_held",size,funds);
            var alloc = Rates("alloc_array",size,funds);
            var expense = Rates("fund_expense_array",size,funds);
            foreach (var (n,rows) in sets)
            {
                count[n] = rows.Length;
                int position = 0;
                foreach (var r in rows)
                {
                    int i = r.Int("sub_id");
                    last[n] = Math.Max(last[n],i);
                    if (i < 1 || i > LastFund) continue;
                    int index = n*funds+i;
                    if (held[index] != 0) throw new InvalidDataException("Repeated fund subaccount");
                    ids[n*LastFund+position++] = i;
                    held[index] = 1;
                    alloc[index] = r.Number("alloc");
                    expense[index] = r.Number("fund_expense");
                }
            }
            var returns = Groups(Read("return_scenario_sec"),"scenario_id","return_scenario_number");
            var first = Integers("return_first_mths",returns.Length+1,funds);
            Array.Fill(first,(long)months);
            var returnsByMonth = Rates("return_array",returns.Length+1,funds,months);
            foreach (var (n,rows) in returns)
                foreach (var sub in rows.GroupBy(r => r.Int("sub_id")))
                {
                    if (sub.Key < 1 || sub.Key > LastFund) continue;
                    var steps = Ordered(sub,"t");
                    int index = n*funds+sub.Key;
                    first[index] = Math.Min(steps[0].Int("t"),months);
                    Steps(returnsByMonth,index*months,months,steps,"t","gross_return");
                }
            var rates = Groups(Read("rate_scenario_sec"),"scenario_id","rate_scenario_number");
            var start = Integers("rate_first_mths",rates.Length+1);
            Array.Fill(start,(long)months);
            var cmt = Rates("cmt10_array",start.Length,months);
            var vix = Rates("vix_sq_array",start.Length,months);
            foreach (var (n,rows) in rates)
            {
                var steps = Ordered(rows,"t");
                start[n] = Math.Min(steps[0].Int("t"),months);
                Steps(cmt,n*months,months,steps,"t","cmt10");
                Steps(vix,n*months,months,steps,"t","vix_sq");
            }

            var bands = Groups(Read("gawa_pct_table"),"gawa_grid","gawa_grid_number","glwb_option");
            var pct = Rates("gawa_pct_array",bands.Length+1,ages);
            Array.Clear(pct,ages,pct.Length-ages);
            var end = Integers("gawa_last_band",bands.Length+1);
            foreach (var (n,rows) in bands)
            {
                var steps = Ordered(rows,"age_from");
                end[n] = steps[^1].Int("age_from");
                Steps(pct,n*ages,ages,steps,"age_from","gawa_pct");
            }
            var byGrid = bands.ToDictionary(g => g.Rows[0]["gawa_grid"],g => Ordered(g.Rows,"age_from"));
            Flag("gawa_pct_zero_by_point",r =>
            {
                int duration = r.Int("duration_mth");
                if (duration <= 0) return false;
                var grid = byGrid[r["glwb_option"]];
                int age = r.Int("age_at_entry");
                int final = checked(age+(duration-1)/12);
                return (grid.LastOrDefault(b => b.Int("age_from") <= age)?.Number("gawa_pct") ?? 0) == 0 ||
                    grid.Any(b => b.Int("age_from") > age && b.Int("age_from") <= final && b.Number("gawa_pct") == 0);
            });
            var charges = Groups(Read("cdsc_table"),"cdsc_schedule","cdsc_number");
            const int years = LastMonth/12+1;
            var scale = Rates("surr_charge_rate_array",charges.Length+1,years);
            var finalYear = Integers("cdsc_last_years",charges.Length+1);
            foreach (var (n,rows) in charges)
                foreach (var r in Ordered(rows,"completed_years"))
                {
                    int year = r.Int("completed_years");
                    finalYear[n] = Math.Max(finalYear[n],year);
                    if ((uint)year < years) scale[n*years+year] = r.Number("surr_charge_rate");
                }
            var transactions = Groups(Read("transaction_table"),"txn_id","txn_number");
            foreach (string column in new[]{"prem_amount","wd_amount"})
            {
                var amounts = Rates(column+"_array",transactions.Length+1,months);
                Array.Clear(amounts,months,amounts.Length-months);
                foreach (var (n,rows) in transactions)
                    foreach (var r in Ordered(rows,"t"))
                        if ((uint)r.Int("t") < months) amounts[n*months+r.Int("t")] = r.Number(column);
            }
        }

        private void UniversalLife()
        {
            PolicyIndex("guarantee_age",r => r.Int("guarantee_age"));
            PolicyIndex("grace_mth_init",r => r.Int("grace_mth_init"));
            PolicyIndex("coi_rate_dp",r => r["coi_rate_dp"] == "" ? -1 : r.Int("coi_rate_dp"));
            Numbers("sum_assured premium_pp_ann load_prem_rate av_pp_init sg_pp_init loan_bal_init cum_prem_init wd_pp");
            Add("prem_persistency_override",points.Select(r =>
                r["prem_persistency_override"] == "" ? Missing : r.Number("prem_persistency_override")).ToArray());
            Flag("has_prem_persistency_override",r => r["prem_persistency_override"] != "");
            Flag("has_surr_charge",r => r.Yes("has_surr_charge"));
            Flag("rop_elected",r => r.Yes("rop_elected"));
            foreach (string kind in new[]{"level","single","ten_pay"})
                Flag("is_"+kind+"_premium",r => r["premium_type"] == kind.ToUpperInvariant());
            PolicyIndex("premium_freq",r => r["premium_mode"] switch
            {
                "A"=>1, "S"=>2, "Q"=>4, "M"=>12, _=>throw new InvalidDataException("Invalid premium mode")
            });
            var classes = Read("class_factor_table").ToDictionary(r => r["rate_class"],r => r.Number("factor"));
            Add("class_factor",points.Select(r => classes[r["rate_class"]]).ToArray());
            var charges = Read("surr_charge_table").ToDictionary(r => r["surr_charge_id"]);
            Flag("has_surr_charge_schedule",r => charges.ContainsKey(r["surr_charge_id"]));
            foreach (var (field,col) in new[]{("surr_charge_rate_max","sc_per_1000_init"),("surr_charge_runoff_years","runoff_years")})
                Add(field,points.Select(r => charges.TryGetValue(r["surr_charge_id"],out var charge) ? charge.Number(col) :
                    r.Yes("has_surr_charge") ? throw new InvalidDataException("Unknown charge schedule") : Missing).ToArray());

            var coi = Read("coi_rates");
            var groups = coi.GroupBy(r => (Sex:r["sex"],Class:r["rate_class"]))
                .OrderBy(g => g.Key.Sex,StringComparer.Ordinal).ThenBy(g => g.Key.Class,StringComparer.Ordinal).ToArray();
            var index = groups.Select((g,i) => (g.Key,Id:i+1)).ToDictionary(g => g.Key,g => g.Id);
            PolicyIndex("coi_schedule",r => index[(r["sex"],r["rate_class"])]);
            int width = coi.Max(r => r.Int("age"))+1;
            var low = Integers("coi_rate_first_ages",groups.Length+1);
            var high = Integers("coi_rate_last_ages",groups.Length+1);
            var rates = Rates("coi_rate_array",groups.Length+1,width);
            foreach (var group in groups)
            {
                int id = index[group.Key];
                var rows = Ordered(group,"age");
                low[id] = rows[0].Int("age");
                high[id] = rows[^1].Int("age");
                foreach (var r in rows) rates[id*width+r.Int("age")] = r.Number("coi_rate_guar_ann");
            }
            foreach (var (file,axis,column,field,prefix) in new[]{
                ("corridor_factors","age","corridor_factor","corridor_factor_array","corridor_age"),
                ("mort_table","age","mort_rate","mort_table_array","mort_age"),
                ("lapse_table","policy_year","lapse_rate_ann","lapse_rate_array","lapse")})
            {
                var rows = Ordered(Read(file),axis);
                int last = rows[^1].Int(axis);
                if (axis == "age") fields.Add(prefix+"_first",(long)rows[0].Int(axis));
                fields.Add(axis == "age" ? prefix+"_last" : "lapse_last_year",(long)last);
                var a = Rates(field,last+1);
                foreach (var r in rows) a[r.Int(axis)] = r.Number(column);
            }
            var rop = Ordered(Read("rop_table"),"anniversary");
            int years = rop[^1].Int("anniversary")+1;
            fields.Add("rop_last_anniv",(long)years-1);
            var flags = Integers("rop_anniv_flags",years);
            var ratios = Rates("rop_ratio_array",years);
            var exercise = Rates("rop_rate_array",years);
            foreach (var r in rop)
            {
                int year = r.Int("anniversary");
                flags[year] = 1;
                ratios[year] = r.Number("refund_ratio");
                exercise[year] = r.Number("exercise_rate");
            }
        }
    }
}
