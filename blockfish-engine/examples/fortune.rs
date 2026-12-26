//! fortune JUDGE < lines     How much luck a recorded game had: the rows won by the reveals of pieces and of garbage, by the scores of 64:32
//! kind of play. A line is: name, garbage rows that came in after the lock, the observation after it as JSON, with tabs between.
use blockfish::{ai::exit::{Judge, Net}, decision::Observation};
use std::{collections::BTreeMap, io::BufRead};

fn main() {
    let mut judge = Judge::new(Net::open(&std::env::args().nth(1).unwrap()), 32, 32, 1, 1);
    let mut sum: BTreeMap<String, [f64; 4]> = BTreeMap::new();
    for l in std::io::stdin().lock().lines().map(|x| x.unwrap()) {
        let v: Vec<&str> = l.split('\t').collect();
        let o: Observation = serde_json::from_str(v[2]).unwrap();
        let s = sum.entry(v[0].into()).or_default();
        match judge.surprise(&o, v[1].parse().unwrap()) {
            Some(z) => {
                s[0] += z[0];
                s[1] += z[1];
                s[2] += 1.
            }
            None => s[3] += 1.,
        }
    }
    for (k, s) in sum {
        println!("{k},{:.3},{:.3},{},{}", s[0], s[1], s[2], s[3])
    }
}
