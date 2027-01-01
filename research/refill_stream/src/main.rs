#![allow(dead_code, unused_imports)]
include!("../../visible_bridges/native.rs");
use std::io::{self, BufRead};

type Entry = (Vec<u16>, usize, u8, char, bool);
fn main() {
    let rules = Rc::new(Ruleset::jstris_180());
    for line in io::stdin().lock().lines() {
        let (v, g, h, p, d): Entry = serde_json::from_str(&line.unwrap()).unwrap();
        assert!(v.len() <= 5 && g <= 9);
        let mut b = [0; 9];
        b[..v.len()].copy_from_slice(&v);
        let result: Vec<_> = native(&rules, b, h, g, p, d)
            .into_iter()
            .map(|(x, key)| {
                let n = x.iter().rposition(|&c| c != 0).map_or(0, |i| i + 1);
                (x[..n].to_vec(), key)
            })
            .collect();
        println!("{}", serde_json::to_string(&result).unwrap());
    }
}
