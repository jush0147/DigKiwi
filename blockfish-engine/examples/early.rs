//! early NET FUTURES LOCKS MINUTES BASE FROM STEP TILT:RULE..     Betting on luck from the first lock: V2 Wide 48 Net walks LOCKS locks from a fresh start, and where `Knobs::soft` (a tilt and twelve
//! numbers with commas) takes another lock, both are played on through the same FUTURES. See `limit::early_walk`. Walks FROM, FROM + STEP, .. until the time is up; only whole walks count.
//! One line a lock, tab-separated: walk, lock, then for every rule `-`, or four lists of thousandths of a row joined by semicolons: V2 Wide's lock with the luck off and on, the rule's lock with the luck off and on.
//! A line with a walk and `end` closes a whole walk. Offline study; every player sees only what a player may see.
use blockfish::ai::{exit::{limit::early_walk, Net}, kite, Quick};
use std::{io::Write, sync::Arc, time::Instant};
fn main() {
    let a: Vec<String> = std::env::args().skip(1).collect();
    let quick = Quick::new(&a[0]).expect("not the shipped networks");
    let net = Arc::new(Net::open(&a[0]).hurry(&quick));
    let n = |i: usize| a[i].parse::<u64>().unwrap();
    let rules: Vec<_> = a[7..].iter().map(|x| x.split_once(':').unwrap()).map(|(t, r)| kite::soft(t, r)).collect();
    let (start, end) = (Instant::now(), 60. * a[3].parse::<f64>().unwrap());
    for walk in (n(5)..).step_by(n(6) as usize) {
        let list = |x: &[[f64; 2]], i: usize| x.iter().map(|c| format!("{:.0}", 1000. * c[i])).collect::<Vec<_>>().join(",");
        let whole = early_walk(&net, &quick, &rules, (n(4) ^ walk << 48).wrapping_mul(0x9e3779b97f4a7c15) >> 1, n(2), n(1), |t, found| {
            let row: Vec<String> = found.iter().map(|x| x.as_ref().map_or("-".into(), |[a, b]| [list(a, 0), list(a, 1), list(b, 0), list(b, 1)].join(";"))).collect();
            writeln!(std::io::stdout(), "{walk}\t{t}\t{}", row.join("\t")).unwrap();
            start.elapsed().as_secs_f64() < end
        });
        if !whole {
            break;
        }
        writeln!(std::io::stdout(), "{walk}\tend").unwrap()
    }
}
