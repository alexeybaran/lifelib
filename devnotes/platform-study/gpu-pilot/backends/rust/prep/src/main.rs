//! Task P2: `prep MODEL MODEL_DIR WORK_DIR` builds the Data values of MODEL (myga, ulsg, va) from the CSVs beside
//! MODEL_DIR and writes WORK_DIR/data.json and WORK_DIR/data/*.bin.
//! `prep dv01 MYGA_MODEL_DIR WORK_DIR SHIPPED_DIR`: DV01's policy and table fields are MYGA's (the same 14 model
//! points and tables): they come from the MYGA data layer. What the data layer does not produce is copied from the
//! shipped DV01 inputs (SHIPPED_DIR = round2/pilot-inputs/dv01: its data.json fields, and esg_P.bin, the ESG prices
//! P(i, j), float64 [41, 601]); no ESG scenario is generated. The copied fields are printed.
mod myga;
mod ulsg;
mod va;
use std::path::PathBuf;
use std::time::Instant;

fn main() {
    let a: Vec<String> = std::env::args().collect();
    if a.len() < 4 {
        eprintln!("usage: prep MODEL MODEL_DIR WORK_DIR");
        std::process::exit(2);
    }
    let t0 = Instant::now();
    let md = PathBuf::from(&a[2]);
    let work = PathBuf::from(&a[3]);
    let vals = match a[1].as_str() {
        "myga" | "dv01" => myga::build(&md),
        "ulsg" => ulsg::build(&md),
        "va" => va::build(&md),
        m => panic!("no data layer for model {m}"),
    };
    prep::write(&work, &vals);
    if a[1] == "dv01" {
        let shipped = PathBuf::from(a.get(4).expect("dv01: SHIPPED_DIR"));
        let copied = shipped_fields(&work, &shipped, &vals);
        eprintln!("prep dv01: from the shipped DV01 inputs: {}", copied.join(", "));
    }
    eprintln!("prep {}: {} values in {:.4} s", a[1], vals.len(), t0.elapsed().as_secs_f64());
}

/// Fields of the shipped DV01 inputs that the data layer does not produce, added to WORK_DIR (data.json and
/// data/*.bin), plus esg_P. Returns their names.
fn shipped_fields(work: &std::path::Path, shipped: &std::path::Path, vals: &std::collections::BTreeMap<String, prep::Val>) -> Vec<String> {
    let rd = |p: &std::path::Path| -> serde_json::Value {
        serde_json::from_str(&std::fs::read_to_string(p).unwrap_or_else(|e| panic!("{}: {e}", p.display()))).unwrap()
    };
    let mut out = rd(&work.join("data.json"));
    let sh = rd(&shipped.join("data.json"));
    let mut copied = Vec::new();
    for (name, meta) in sh.as_object().unwrap() {
        if vals.contains_key(name) {
            continue;
        }
        if meta["kind"] == "array" {
            std::fs::copy(shipped.join("data").join(format!("{name}.bin")), work.join("data").join(format!("{name}.bin"))).unwrap();
        }
        out[name] = meta.clone();
        copied.push(name.clone());
    }
    std::fs::copy(shipped.join("esg_P.bin"), work.join("data").join("esg_P.bin")).unwrap();
    out["esg_P"] = serde_json::json!({"kind": "array", "dtype": "float64", "shape": [41, 601]});
    copied.push("esg_P".into());
    std::fs::write(work.join("data.json"), serde_json::to_string_pretty(&out).unwrap()).unwrap();
    copied
}
