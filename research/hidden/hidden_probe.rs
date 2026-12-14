use blockfish::ai::{
    fast::FastBoard,
    spatial_val::{extract_spatial_features_ex, DENSE_DIM, SPARSE_DIM},
};
use serde_json::{json, Value};
use std::io::{self, BufRead};
fn main() {
    for line in io::stdin().lock().lines() {
        let t: Value = serde_json::from_str(&line.unwrap()).unwrap();
        if t.get("turn").is_none() {
            continue;
        }
        let mut b = FastBoard::empty();
        b.garbage_rows = t["g"].as_u64().unwrap() as u8;
        for (i, row) in t["rows"].as_array().unwrap().iter().enumerate() {
            let bits = row.as_u64().unwrap() as u16;
            b.data[i] |= bits;
            if bits != 0 {
                b.rows = (i + 1) as u8;
            }
        }
        let held = t["hold"].as_str().map(|s| "IOTSZJL".find(s).unwrap() as u8);
        let mask = t["mask"].as_u64().unwrap() as u8;
        let mut active = [0u16; SPARSE_DIM];
        let mut dense = [0.; DENSE_DIM];
        let n = extract_spatial_features_ex(
            &b,
            t["remaining"].as_u64().unwrap() as u16,
            held,
            mask,
            false,
            &mut active,
            &mut dense,
        );
        println!("{}", json!([&active[..n], &dense[..]]));
    }
}
