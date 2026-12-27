//! lucky_words NET boards THETA COPIES:EVERY:TRUST_PERCENT SKIP:GAP LAST < seed     The boards of `lucky_boards` again, up to lock LAST, in the format of `headroom_boards`.
//! lucky_words NET N < those boards     The cost of every first lock in each of N imagined futures of V2 Wide's own search, nothing cut, in thousandths of a row.
//! No play at all: this is what the shipped player works out anyway before it averages. One line a board: seed, lock, then a tab and N numbers for each lock.
use blockfish::ai::{exit::{limit::{lucky_look, Words}, Net}, kite::Knobs, Quick};
use std::{io::BufRead, sync::Arc};

fn main() {
    let a: Vec<String> = std::env::args().skip(1).collect();
    let quick = Quick::new(&a[0]).expect("not the shipped networks");
    let net = Arc::new(Net::open(&a[0]).hurry(&quick));
    let lines = std::io::stdin().lock().lines().map(|x| x.unwrap()).collect::<Vec<_>>();
    if a[1] == "boards" {
        let v = |i: usize| a[i].split(':').map(|x| x.parse::<usize>().unwrap()).collect::<Vec<_>>();
        let (n, t, last) = (v(3), v(4), a[5].parse::<usize>().unwrap());
        let seed = lines[0].trim().parse::<u64>().unwrap();
        lucky_look(&net, &quick, seed, a[2].parse().unwrap(), (n[0], n[1], n[2] as f64 / 100.), (t[0], t[1]), |t, o, r| {
            let v: Vec<String> = r.iter().map(|(c, h, d, s)| format!("{c},{h},{},{s:.3}", *d as u8)).collect();
            println!("{seed}\t{t}\t{}\t{}", v.join(";"), serde_json::to_string(&o).unwrap());
            t < last
        });
        return;
    }
    let k = [Knobs { worlds: 4, refine: 999, ..Default::default() }];
    let mut w = Words::new(&net, &k);
    w.hurry(&quick, &k);
    for l in lines {
        let p: Vec<&str> = l.split('\t').collect();
        let tried: Vec<(u64, u8, bool)> = p[2].split(';').filter(|x| !x.is_empty()).map(|x| {
            let v: Vec<&str> = x.split(',').collect();
            (v[0].parse().unwrap(), v[1].parse().unwrap(), v[2] == "1")
        }).collect();
        if tried.len() < 2 {
            continue;
        }
        let all = w.apart(0, &serde_json::from_str(p[3]).unwrap(), &tried, a[1].parse().unwrap(), 0x2545f4914f6cdd1c);
        println!("{}\t{}\t{}", p[0], p[1], all.iter().map(|v| v.iter().map(|x| format!("{:.0}", 1000. * x)).collect::<Vec<_>>().join(",")).collect::<Vec<_>>().join("\t"))
    }
}
