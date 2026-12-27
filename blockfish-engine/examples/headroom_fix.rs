//! headroom_fix FIX < lines of `headroom_boards`     What the learned correction adds to every lock tried, by its line alone and with its networks.
use blockfish::ai::exit::limit::{fixes, Fix};
use std::io::BufRead;

fn main() {
    let fix = Fix::open(&std::env::args().nth(1).unwrap());
    for l in std::io::stdin().lock().lines().map(|x| x.unwrap()) {
        let p: Vec<&str> = l.split('\t').collect();
        let tried: Vec<(u64, u8, bool)> = p[2].split(';').map(|x| {
            let v: Vec<&str> = x.split(',').collect();
            (v[0].parse().unwrap(), v[1].parse().unwrap(), v[2] == "1")
        }).collect();
        let v = fixes(&fix, &serde_json::from_str(p[3]).unwrap(), &tried);
        println!("{}\t{}\t{}", p[0], p[1], v.iter().map(|x| format!("{:.5},{:.5}", x[0], x[1])).collect::<Vec<_>>().join("\t"))
    }
}
