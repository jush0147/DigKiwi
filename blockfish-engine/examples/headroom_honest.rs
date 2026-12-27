//! headroom_honest NET WIDTH:AHEAD:THIN.. < lines of `headroom_boards`     Words about the measured first locks by players that never plan as if they
//! saw ahead, in the format of `headroom_words`; the names are `hWIDTH:AHEAD:THIN`.
use blockfish::ai::exit::{limit::honest_words, Net};
use std::io::BufRead;

fn main() {
    let a: Vec<String> = std::env::args().skip(1).collect();
    let net = Net::open(&a[0]);
    let set: Vec<(usize, usize, usize)> = a[1..].iter().map(|x| {
        let v: Vec<usize> = x.split(':').map(|x| x.parse().unwrap()).collect();
        (v[0], v[1], v[2])
    }).collect();
    for l in std::io::stdin().lock().lines().map(|x| x.unwrap()) {
        let p: Vec<&str> = l.split('\t').collect();
        let tried: Vec<(u64, u8, bool)> = p[2].split(';').map(|x| {
            let v: Vec<&str> = x.split(',').collect();
            (v[0].parse().unwrap(), v[1].parse().unwrap(), v[2] == "1")
        }).collect();
        let o = serde_json::from_str(p[3]).unwrap();
        let mut line = format!("{}\t{}", p[0], p[1]);
        for (x, name) in set.iter().zip(&a[1..]) {
            line += &format!("\th{name}={}", honest_words(&net, *x, &o, &tried).iter().map(|x| format!("{x:.4}")).collect::<Vec<_>>().join(","))
        }
        println!("{line}")
    }
}
