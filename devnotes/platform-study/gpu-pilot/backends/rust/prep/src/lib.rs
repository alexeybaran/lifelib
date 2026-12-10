//! Task P2: the native data layer (general part). Reads CSV files and builds the `data.NAME` values a
//! model's Projection reads, writing them in the engine's input format (data.json + data/NAME.bin,
//! column-major float64/int64). No dependencies beyond std.
use std::collections::BTreeMap;
use std::fmt::Write as _;
use std::path::{Path, PathBuf};

/// A CSV table: header and rows of fields (RFC 4180: quoted fields, doubled quotes).
pub struct Table {
    pub path: PathBuf,
    pub header: Vec<String>,
    pub rows: Vec<Vec<String>>,
}

pub fn parse_csv(text: &str) -> Vec<Vec<String>> {
    let mut rows = Vec::new();
    let mut row = Vec::new();
    let mut f = String::new();
    let mut q = false;
    let mut it = text.chars().peekable();
    let mut any = false;
    while let Some(c) = it.next() {
        any = true;
        if q {
            if c == '"' {
                if it.peek() == Some(&'"') {
                    f.push('"');
                    it.next();
                } else {
                    q = false;
                }
            } else {
                f.push(c);
            }
        } else if c == '"' {
            q = true;
        } else if c == ',' {
            row.push(std::mem::take(&mut f));
        } else if c == '\n' || c == '\r' {
            if c == '\r' && it.peek() == Some(&'\n') {
                it.next();
            }
            row.push(std::mem::take(&mut f));
            if !(row.len() == 1 && row[0].is_empty()) {
                rows.push(std::mem::take(&mut row));
            } else {
                row.clear();
            }
            any = false;
        } else {
            f.push(c);
        }
    }
    if any {
        row.push(f);
        rows.push(row);
    }
    rows
}

impl Table {
    pub fn read(dir: &Path, name: &str) -> Table {
        let path = dir.join(name);
        let text = std::fs::read_to_string(&path).unwrap_or_else(|e| panic!("{}: {e}", path.display()));
        let mut rows = parse_csv(text.trim_start_matches('\u{feff}'));
        let header = rows.remove(0);
        Table { path, header, rows }
    }
    pub fn ci(&self, col: &str) -> usize {
        self.header.iter().position(|h| h == col).unwrap_or_else(|| panic!("{}: no column {col}", self.path.display()))
    }
    pub fn has(&self, col: &str) -> bool {
        self.header.iter().any(|h| h == col)
    }
    pub fn strs(&self, col: &str) -> Vec<String> {
        let i = self.ci(col);
        self.rows.iter().map(|r| r.get(i).cloned().unwrap_or_default()).collect()
    }
    /// Numbers of a column (empty field: NaN), as pandas reads them.
    pub fn f64s(&self, col: &str) -> Vec<f64> {
        self.strs(col).iter().map(|s| num(s)).collect()
    }
    pub fn i64s(&self, col: &str) -> Vec<i64> {
        self.f64s(col).iter().map(|&x| {
            assert!(x.fract() == 0.0, "{}: {col}: not a whole number: {x}", self.path.display());
            x as i64
        }).collect()
    }
    /// 1 where the column equals `v`, else 0.
    pub fn flag(&self, col: &str, v: &str) -> Vec<i64> {
        self.strs(col).iter().map(|s| (s == v) as i64).collect()
    }
    /// Python truthiness of the value pandas reads (True/False, numbers; empty = NaN = true).
    pub fn truthy(&self, col: &str) -> Vec<i64> {
        self.strs(col).iter().map(|s| truthy(s) as i64).collect()
    }
}

pub fn num(s: &str) -> f64 {
    let t = s.trim();
    if t.is_empty() {
        return f64::NAN;
    }
    match t {
        "True" | "TRUE" | "true" => 1.0,
        "False" | "FALSE" | "false" => 0.0,
        _ => t.parse::<f64>().unwrap_or_else(|_| panic!("not a number: {s:?}")),
    }
}

pub fn truthy(s: &str) -> bool {
    let t = s.trim();
    match t {
        "" => true, // NaN is truthy
        "True" | "TRUE" | "true" => true,
        "False" | "FALSE" | "false" => false,
        _ => t.parse::<f64>().map(|x| x != 0.0).unwrap_or(true),
    }
}

/// The group keys of a column in pandas' groupby order (sorted; numerically if every key is a number).
pub fn groups(keys: &[String]) -> Vec<String> {
    let mut u: Vec<String> = keys.iter().filter(|k| !k.is_empty()).cloned().collect();
    u.sort();
    u.dedup();
    if u.iter().all(|k| k.trim().parse::<f64>().is_ok()) {
        u.sort_by(|a, b| num(a).partial_cmp(&num(b)).unwrap());
    }
    u
}

/// Number (1-based, groupby order) of each policy's key in `order`, 0 if absent.
pub fn numbering(order: &[String], ids: &[String]) -> Vec<i64> {
    ids.iter().map(|id| order.iter().position(|k| k == id).map(|p| p as i64 + 1).unwrap_or(0)).collect()
}

/// Rows of a table whose key column equals `key`.
pub fn rows_of<'a>(keys: &'a [String], key: &'a str) -> impl Iterator<Item = usize> + 'a {
    keys.iter().enumerate().filter(move |(_, k)| k.as_str() == key).map(|(i, _)| i)
}

/// An n-dimensional array, row-major here (last index fastest), written column-major.
#[derive(Clone)]
pub enum Val {
    F(Vec<usize>, Vec<f64>),
    I(Vec<usize>, Vec<i64>),
    Fs(f64),
    Is(i64),
}

pub fn full_f(shape: &[usize], x: f64) -> Val {
    Val::F(shape.to_vec(), vec![x; shape.iter().product()])
}
pub fn full_i(shape: &[usize], x: i64) -> Val {
    Val::I(shape.to_vec(), vec![x; shape.iter().product()])
}
impl Val {
    fn off(shape: &[usize], ix: &[usize]) -> usize {
        let mut o = 0;
        for (d, &i) in ix.iter().enumerate() {
            assert!(i < shape[d], "index {ix:?} outside {shape:?}");
            o = o * shape[d] + i;
        }
        o
    }
    pub fn setf(&mut self, ix: &[usize], x: f64) {
        if let Val::F(s, v) = self {
            let o = Self::off(s, ix);
            v[o] = x;
        } else {
            panic!("setf on a non-float array")
        }
    }
    pub fn seti(&mut self, ix: &[usize], x: i64) {
        if let Val::I(s, v) = self {
            let o = Self::off(s, ix);
            v[o] = x;
        } else {
            panic!("seti on a non-int array")
        }
    }
}

/// Write the values as the engine's inputs: WORK/data.json and WORK/data/NAME.bin (column-major).
pub fn write(work: &Path, vals: &BTreeMap<String, Val>) {
    std::fs::create_dir_all(work.join("data")).unwrap();
    let mut js = String::from("{\n");
    let mut first = true;
    for (name, v) in vals {
        if !first {
            js += ",\n";
        }
        first = false;
        match v {
            Val::Fs(x) => {
                let _ = write!(js, " \"{name}\": {{\"kind\": \"scalar\", \"value\": {}}}", fnum(*x));
            }
            Val::Is(x) => {
                let _ = write!(js, " \"{name}\": {{\"kind\": \"scalar\", \"value\": {x}}}");
            }
            Val::F(s, d) => {
                let b: Vec<u8> = colmajor(s, d).iter().flat_map(|x| x.to_le_bytes()).collect();
                std::fs::write(work.join("data").join(format!("{name}.bin")), b).unwrap();
                let _ = write!(js, " \"{name}\": {{\"kind\": \"array\", \"dtype\": \"float64\", \"shape\": {s:?}}}");
            }
            Val::I(s, d) => {
                let b: Vec<u8> = colmajor(s, d).iter().flat_map(|x| x.to_le_bytes()).collect();
                std::fs::write(work.join("data").join(format!("{name}.bin")), b).unwrap();
                let _ = write!(js, " \"{name}\": {{\"kind\": \"array\", \"dtype\": \"int64\", \"shape\": {s:?}}}");
            }
        }
    }
    js += "\n}\n";
    std::fs::write(work.join("data.json"), js).unwrap();
}

fn fnum(x: f64) -> String {
    if x.is_finite() { format!("{x:?}") } else { "NaN".into() }
}

fn colmajor<T: Copy>(shape: &[usize], v: &[T]) -> Vec<T> {
    let n = v.len();
    let mut out = Vec::with_capacity(n);
    let nd = shape.len();
    let mut ix = vec![0usize; nd];
    for _ in 0..n {
        // ix in column-major order (first index fastest)
        let mut o = 0;
        for d in 0..nd {
            o = o * shape[d] + ix[d];
        }
        out.push(v[o]);
        for d in 0..nd {
            ix[d] += 1;
            if ix[d] < shape[d] {
                break;
            }
            ix[d] = 0;
        }
    }
    out
}

/// The plain number References of a Data module (`name = 123` lines), e.g. read_last_mth.
pub fn data_refs(model_dir: &Path) -> BTreeMap<String, f64> {
    let src = std::fs::read_to_string(model_dir.join("Data").join("__init__.py")).unwrap();
    let mut m = BTreeMap::new();
    for l in src.lines() {
        if l.starts_with(' ') || l.starts_with('#') {
            continue;
        }
        if let Some((k, v)) = l.split_once(" = ") {
            let k = k.trim();
            if k.chars().all(|c| c.is_ascii_alphanumeric() || c == '_') && !k.starts_with('_') {
                if let Ok(x) = v.trim().parse::<f64>() {
                    m.insert(k.to_string(), x);
                }
            }
        }
    }
    m
}

/// The `name = 'file.csv'` References of a Data module.
pub fn data_files(model_dir: &Path) -> BTreeMap<String, String> {
    let src = std::fs::read_to_string(model_dir.join("Data").join("__init__.py")).unwrap();
    let mut m = BTreeMap::new();
    for l in src.lines() {
        if let Some((k, v)) = l.split_once(" = ") {
            let v = v.trim();
            if !l.starts_with(' ') && (v.starts_with('\'') || v.starts_with('"')) && v.ends_with(".csv'") || v.ends_with(".csv\"") {
                m.insert(k.trim().to_string(), v.trim_matches(|c| c == '\'' || c == '"').to_string());
            }
        }
    }
    m
}
