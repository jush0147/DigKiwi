//! headroom_ends NET WORLDS DRAWS LOCKS < lines of `headroom_boards`     Every measured first lock followed to the end of V2 Wide's best plan in each
//! imagined future, and that end priced by the net, by a look with fresh queues, and by V2 Wide playing on without seeing ahead. In thousandths of a row.
//! One line per board: seed, lock, then for each first lock `net,look,played;net,look,played;..`, one group per future, `-` where no plan was left.
//! With DRAWS 0 it writes the same ends themselves: `ordinary board,Hold,rows dug,bag,hole columns from the lowest row up`.
use blockfish::ai::exit::{limit::{Elder, Trial2}, Net};
use std::{io::BufRead, sync::Arc};

fn main() {
    let a: Vec<String> = std::env::args().skip(1).collect();
    let net = Arc::new(Net::open(&a[0]));
    let n: Vec<usize> = a[1..].iter().map(|x| x.parse().unwrap()).collect();
    let mut e = Elder::new(&net, &Trial2 { worlds: 4, lean: 1, value: (64, 32), most: 0, locks: n[2], fan: 6, gap: 1., trust: 0., sure: 2.5 });
    for l in std::io::stdin().lock().lines().map(|x| x.unwrap()) {
        let p: Vec<&str> = l.split('\t').collect();
        let tried: Vec<(u64, u8, bool)> = p[2].split(';').map(|x| {
            let v: Vec<&str> = x.split(',').collect();
            (v[0].parse().unwrap(), v[1].parse().unwrap(), v[2] == "1")
        }).collect();
        let salt = (p[0].parse::<u64>().unwrap() ^ p[1].parse::<u64>().unwrap() << 40).wrapping_mul(0xa24baed4963ee407);
        if n[1] == 0 {
            let r = e.ends(&serde_json::from_str(p[3]).unwrap(), &tried, n[0], salt);
            let one = |x: &Option<(u64, u8, u8, u8, Vec<u32>)>| x.as_ref().map_or("-".to_string(), |x| format!("{},{},{},{},{}", x.0, x.1, x.2, x.3, x.4.iter().take(9).map(|h| h.to_string()).collect::<String>()));
            println!("{}\t{}\t{}", p[0], p[1], r.iter().map(|v| v.iter().map(one).collect::<Vec<_>>().join(";")).collect::<Vec<_>>().join("\t"));
            continue;
        }
        let r = e.follow(&net, &serde_json::from_str(p[3]).unwrap(), &tried, n[0], n[1], salt);
        let one = |x: &[f64; 3]| if x[0].is_nan() { "-".to_string() } else { x.map(|v| format!("{:.0}", v * 1000.)).join(",") };
        println!("{}\t{}\t{}", p[0], p[1], r.iter().map(|v| v.iter().map(one).collect::<Vec<_>>().join(";")).collect::<Vec<_>>().join("\t"))
    }
}
