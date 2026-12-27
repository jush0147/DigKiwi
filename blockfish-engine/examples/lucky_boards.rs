//! lucky_boards NET THETA COPIES:EVERY:TRUST_PERCENT SKIP:GAP FUTURES MINUTES < seeds     What the first locks cost on boards of the games that go well: copies of a
//! player in endless garbage, the lucky ones copied on in proportion to exp(THETA * rows). See `limit::lucky_boards`. Offline study; every player sees
//! only what a player may see. One line a board, tab-separated: seed, lock number, share of useful copies, seconds, then for each first lock (V2 Wide 48 Net's
//! own first) its word, a semicolon and four lists of costs in thousandths of a row, one number a future: the cheap follower with the luck taken off, the same with the luck
//! left in, V2 Wide's own kind with the luck taken off, the same with the luck left in.
use blockfish::ai::{exit::{limit::lucky_boards, Net}, Quick};
use std::{io::BufRead, io::Write, sync::Arc, time::Instant};

fn main() {
    let a: Vec<String> = std::env::args().skip(1).collect();
    let quick = Quick::new(&a[0]).expect("not the shipped networks");
    let net = Arc::new(Net::open(&a[0]).hurry(&quick));
    let v = |i: usize| a[i].split(':').map(|x| x.parse::<usize>().unwrap()).collect::<Vec<_>>();
    let (n, t) = (v(2), v(3));
    let seed = std::io::stdin().lock().lines().next().unwrap().unwrap().trim().parse::<u64>().unwrap();
    let (start, end) = (Instant::now(), 60. * a[5].parse::<f64>().unwrap());
    let mut last = 0.;
    lucky_boards(&net, &quick, seed, a[1].parse().unwrap(), (n[0], n[1], n[2] as f64 / 100.), (t[0], t[1]), a[4].parse().unwrap(), |t, useful, costs| {
        let now = start.elapsed().as_secs_f64();
        let mut line = format!("{seed}\t{t}\t{useful:.2}\t{:.1}", now - last);
        last = now;
        for (word, c) in costs {
            line += &format!("\t{word:.3}");
            for (k, q) in [(0, 0), (0, 1), (1, 0), (1, 1)] {
                line += &format!(";{}", c[k].iter().map(|x| format!("{:.0}", 1000. * x[q])).collect::<Vec<_>>().join(","))
            }
        }
        writeln!(std::io::stdout(), "{line}").unwrap();
        now < end
    })
}
