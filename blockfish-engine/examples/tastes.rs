//! tastes NET FUTURES SKIP:EVERY:BOARDS MINUTES BASE FROM STEP TASTE:PULL..     V2 Wide's next lock on boards it would not come to by itself. Walk number FROM, FROM + STEP, .. takes
//! the tastes in turn, each on its own seed, until the time is up. See `limit::strange_walk`. Offline study in endless garbage; every player sees only what a player may see.
//! tastes NET FUTURES games < lines     The same for boards of recorded games: name, the ordinary board its player made, 1 if it dug, the observation as JSON, with tabs between.
//! tastes NET FUTURES price < lines     What boards cost, in thousandths of a row for every future, luck off and then on: a number for the futures first, anything, the observation last. LOCKS=N: N locks by the hand before the network's word, not 8.
//! tastes NET LOCKS boards SEED     The boards after each of LOCKS locks of one walk with 12 futures: lock, 1 if it dug, board.
//! One line a board, tab-separated: taste, pull, walk, lock, seconds, locks so far, rows dug, the same with the luck off, board, Hold, holes from the top, place of the walker's lock,
//! then for each first lock (V2 Wide's own first) board, Hold, dig, word, a semicolon and its cost in thousandths of a row in every future.
use blockfish::ai::{exit::{limit::{plain_boards, strange_walk, Judge, Strange}, Net}, kite::Taste, Quick};
use std::{io::{BufRead, Write}, sync::Arc, time::Instant};

fn line(head: String, x: Strange) -> String {
    let mut line = format!("{head}\t{}\t{}\t{:.3}\t{}\t{}\t{}\t{}", x.locks, x.dug, x.fair, x.cap, x.hand, x.holes.iter().map(|h| h.to_string()).collect::<String>(), x.pick.map_or(-1, |p| p as i64));
    for (c, hand, dig, word, costs) in x.tried {
        line += &format!("\t{c},{hand},{},{word:.3};{}", dig as u8, costs.iter().map(|x| format!("{:.0}", 1000. * x)).collect::<Vec<_>>().join(","))
    }
    line
}
fn main() {
    let a: Vec<String> = std::env::args().skip(1).collect();
    let quick = Quick::new(&a[0]).expect("not the shipped networks");
    let net = Arc::new(Net::open(&a[0]).hurry(&quick));
    let n = |i: usize| a[i].parse::<u64>().unwrap();
    if a[2] == "boards" {
        plain_boards(&net, &quick, n(3), n(1), |t, dug, cap| writeln!(std::io::stdout(), "{t}\t{}\t{cap}", dug as u8).unwrap());
        return;
    }
    if a[2] == "price" {
        let mut judge = Judge::new(&net, &quick, n(1)).longer(std::env::var("LOCKS").map_or(8, |x| x.parse().unwrap()));
        for l in std::io::stdin().lock().lines().map(|x| x.unwrap()) {
            // The two players of a world get the same futures.
            let (head, o) = l.rsplit_once('\t').unwrap();
            let salt = head.split('\t').next().unwrap().parse::<u64>().unwrap().wrapping_mul(0xd1342543de82ef95) ^ 0x5851f42d4c957f2d;
            let costs = judge.price(&net, &serde_json::from_str(o).unwrap(), salt);
            let list = |i: usize| costs.iter().flatten().map(|c| format!("{:.0}", 1000. * c[i])).collect::<Vec<_>>().join(",");
            writeln!(std::io::stdout(), "{head}\t{}\t{}", list(0), list(1)).unwrap()
        }
        return;
    }
    if a[2] == "games" {
        let mut judge = Judge::new(&net, &quick, n(1));
        for l in std::io::stdin().lock().lines().map(|x| x.unwrap()) {
            let (v, t0) = (l.split('\t').collect::<Vec<_>>(), Instant::now());
            let salt = v[0].bytes().fold(0x5851f42d4c957f2d, |s: u64, b| (s ^ b as u64).wrapping_mul(0xd1342543de82ef95));
            let (game, lock) = v[0].split_once('-').unwrap();
            if let Some(x) = judge.board(&net, &serde_json::from_str(v[3]).unwrap(), (v[1].parse().unwrap(), v[2] == "1"), salt) {
                writeln!(std::io::stdout(), "{}", line(format!("game\t0\t{game}\t{lock}\t{:.1}", t0.elapsed().as_secs_f64()), x)).unwrap()
            }
        }
        return;
    }
    let v: Vec<u64> = a[2].split(':').map(|x| x.parse().unwrap()).collect();
    let set: Vec<(Taste, f32)> = a[7..].iter().map(|x| {
        let (h, p) = x.split_once(':').unwrap();
        (*Taste::ALL.iter().find(|y| format!("{y:?}").to_lowercase() == h).expect("no such taste"), p.parse().unwrap())
    }).collect();
    let (start, end) = (Instant::now(), 60. * a[3].parse::<f64>().unwrap());
    let mut last = 0.;
    for walk in (n(5)..).step_by(n(6) as usize) {
        let (h, p) = set[walk as usize % set.len()];
        let seed = (n(4) ^ walk << 48).wrapping_mul(0x9e3779b97f4a7c15) >> 1;
        let more = strange_walk(&net, &quick, (h, p), seed, (v[0], v[1]), v[2] as usize, n(1), |t, x| {
            let now = start.elapsed().as_secs_f64();
            writeln!(std::io::stdout(), "{}", line(format!("{}\t{p}\t{walk}\t{t}\t{:.1}", format!("{h:?}").to_lowercase(), now - last), x)).unwrap();
            last = now;
            now < end
        });
        if !more || start.elapsed().as_secs_f64() > end {
            break;
        }
    }
}
