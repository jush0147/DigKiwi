//! headroom_check_boards NET WORLDS EVERY < lines of `seed boards`     The boards of `headroom_check`, in the format of `headroom_boards`.
use blockfish::ai::exit::{limit::{headroom_check_boards, Trial2}, Net};
use std::{io::BufRead, sync::Arc};

fn main() {
    let a: Vec<String> = std::env::args().skip(1).collect();
    let net = Arc::new(Net::open(&a[0]));
    let x = Trial2 { worlds: 4, lean: 1, value: (64, 32), most: 0, locks: 8, fan: 6, gap: 1., trust: 0., sure: 2.5 };
    for l in std::io::stdin().lock().lines().map(|x| x.unwrap()) {
        let (seed, n) = l.split_once(' ').unwrap();
        headroom_check_boards(&net, &x, a[1].parse().unwrap(), seed.parse().unwrap(), a[2].parse().unwrap(), n.parse().unwrap(), |t, o, r| {
            let v: Vec<String> = r.iter().map(|(c, h, d, s)| format!("{c},{h},{},{s:.3}", *d as u8)).collect();
            println!("{seed}\t{t}\t{}\t{}", v.join(";"), serde_json::to_string(&o).unwrap())
        })
    }
}
