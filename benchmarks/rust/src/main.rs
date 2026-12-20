// Scores the Rust crates packageurl and purl on the official PURL test suite, per test group.
// Run: cargo run --release -- ../../tests/spec
use std::{collections::BTreeMap, fs, str::FromStr};
fn files(dir: &std::path::Path, out: &mut Vec<std::path::PathBuf>) { for e in fs::read_dir(dir).unwrap() { let p = e.unwrap().path(); if p.is_dir() { files(&p, out) } else if p.extension().map_or(false, |x| x == "json") { out.push(p) } } }
fn norm(t: Option<String>, ns: Option<String>, n: Option<String>, v: Option<String>, q: BTreeMap<String, String>, s: Option<String>) -> serde_json::Value {
    serde_json::json!({"type": t, "namespace": ns, "name": n, "version": v, "qualifiers": if q.is_empty() { None } else { Some(q) }, "subpath": s})
}
fn exp_norm(e: &serde_json::Value) -> serde_json::Value {
    let mut e = e.clone();
    if let Some(q) = e.get_mut("qualifiers").and_then(|q| q.as_object_mut()) { q.retain(|_, v| !v.is_null()); }
    if e.get("qualifiers").and_then(|q| q.as_object()).map_or(true, |o| o.is_empty()) { e["qualifiers"] = serde_json::Value::Null }
    e
}
fn s(v: &serde_json::Value, k: &str) -> Option<String> { v.get(k).and_then(|x| x.as_str()).map(str::to_owned) }
fn run(label: &str, which: u8, all: &[serde_json::Value]) {
    let mut res: BTreeMap<String, (u32, u32)> = BTreeMap::new();
    for t in all {
        let ty = t["test_type"].as_str().unwrap();
        let got: Result<serde_json::Value, ()> = std::panic::catch_unwind(|| -> Result<serde_json::Value, ()> {
            match (which, ty) {
                (0, "parse") => { let p = packageurl::PackageUrl::from_str(t["input"].as_str().unwrap()).map_err(|_| ())?;
                    Ok(norm(Some(p.ty().to_string()), p.namespace().map(|x| x.to_string()), Some(p.name().to_string()), p.version().map(|x| x.to_string()), p.qualifiers().iter().map(|(k, v)| (k.to_string(), v.to_string())).collect(), p.subpath().map(|x| x.to_string()))) }
                (0, "validate") => Ok(serde_json::json!(packageurl::PackageUrl::from_str(t["input"].as_str().unwrap()).map_err(|_| ())?.to_string())),
                (0, _) => { let i = &t["input"]; let mut p = packageurl::PackageUrl::new(s(i, "type").ok_or(())?, s(i, "name").ok_or(())?).map_err(|_| ())?;
                    if let Some(x) = s(i, "namespace") { p.with_namespace(x).map_err(|_| ())?; } if let Some(x) = s(i, "version") { p.with_version(x).map_err(|_| ())?; }
                    if let Some(x) = s(i, "subpath") { p.with_subpath(x).map_err(|_| ())?; }
                    if let Some(q) = i["qualifiers"].as_object() { for (k, v) in q { p.add_qualifier(k.clone(), v.as_str().unwrap().to_owned()).map_err(|_| ())?; } }
                    Ok(serde_json::json!(p.to_string())) }
                (_, "parse") => { let p = purl::GenericPurl::<String>::from_str(t["input"].as_str().unwrap()).map_err(|_| ())?;
                    Ok(norm(Some(p.package_type().to_string()), p.namespace().map(|x| x.to_string()), Some(p.name().to_string()), p.version().map(|x| x.to_string()), p.qualifiers().iter().map(|(k, v)| (k.to_string(), v.to_string())).collect(), p.subpath().map(|x| x.to_string()))) }
                (_, "validate") => Ok(serde_json::json!(purl::GenericPurl::<String>::from_str(t["input"].as_str().unwrap()).map_err(|_| ())?.to_string())),
                (_, _) => { let i = &t["input"]; let mut b = purl::GenericPurlBuilder::new(s(i, "type").ok_or(())?, s(i, "name").ok_or(())?);
                    if let Some(x) = s(i, "namespace") { b = b.with_namespace(x); } if let Some(x) = s(i, "version") { b = b.with_version(x); } if let Some(x) = s(i, "subpath") { b = b.with_subpath(x); }
                    if let Some(q) = i["qualifiers"].as_object() { for (k, v) in q { b = b.with_qualifier(k.clone(), v.as_str().unwrap().to_owned()).map_err(|_| ())?; } }
                    Ok(serde_json::json!(b.build().map_err(|_| ())?.to_string())) }
            }
        }).unwrap_or(Err(()));
        let ok = if t["expected_failure"].as_bool().unwrap_or(false) { got.is_err() } else {
            let e = &t["expected_output"]; match got { Ok(g) => if e.is_object() { g == exp_norm(e) } else { &g == e }, Err(_) => false } };
        let _ = ty; let k = t["test_group"].as_str().unwrap().to_owned(); let r = res.entry(k).or_default(); r.1 += 1; if ok { r.0 += 1 }
    }
    let (p, n) = res.values().fold((0, 0), |a, b| (a.0 + b.0, a.1 + b.1));
    println!("{label}: {res:?} TOTAL {p}/{n}");
}
fn main() {
    let mut fs_ = Vec::new(); files(std::path::Path::new(&std::env::args().nth(1).unwrap_or_else(|| "../../tests/spec".into())), &mut fs_); fs_.sort();
    let all: Vec<serde_json::Value> = fs_.iter().flat_map(|f| serde_json::from_str::<serde_json::Value>(&fs::read_to_string(f).unwrap()).unwrap()["tests"].as_array().unwrap().clone()).collect();
    std::panic::set_hook(Box::new(|_| {}));
    run("packageurl 0.7.1", 0, &all); run("purl 0.2.0", 1, &all);
}
