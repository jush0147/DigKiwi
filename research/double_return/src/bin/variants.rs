include!("../../../prep_timing/edges.rs");
use serde_json::{json, Value};
use std::io::{self, BufRead};
fn main() {
    let r = Ruleset::jstris_180();
    let shapes = TYPES
        .chars()
        .map(|p| (p, Shape::new(&r, p)))
        .collect::<BTreeMap<_, _>>();
    for (i, line) in io::stdin().lock().lines().enumerate() {
        let a: Value = serde_json::from_str(&line.unwrap()).unwrap();
        let g = a["holes"].as_str().unwrap();
        let t = a["tape"].as_str().unwrap().chars().collect::<Vec<_>>();
        let mut b = [0; 9];
        b[..5].copy_from_slice(&serde_json::from_value::<[u16; 5]>(a["pile"].clone()).unwrap());
        let count = |c: &Cap| c.iter().map(|v| v.count_ones()).sum::<u32>();
        let mut found = false;
        for swap in 0..=usize::from(t[0] != t[1]) {
            for (v, path) in shapes[&t[1 - swap]].moves(&b, g.as_bytes()[0] - 48, g.len(), false) {
                if count(&v) != count(&b) + 4 {
                    continue;
                }
                let mut z = a.clone();
                z["idx"] = json!(i);
                z["actual"] = json!(v);
                z["carry"] = json!(t[swap]);
                z["act"] = json!(format!("{}{}", if swap == 1 { "H" } else { "" }, path));
                let actual = z["actual"] == a["actual"] && z["carry"] == a["carry"];
                z["observed"] = json!(actual);
                found |= actual;
                println!("{z}");
            }
        }
        assert!(found)
    }
}
