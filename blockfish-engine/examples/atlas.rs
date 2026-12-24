//! Solves the endless game on a list of boards. See research/atlas/LOG.md.
//! atlas solve CAPS N OUT PIECES PLAYS ROUNDS SEED [START]
//! atlas film CAPS N OUT STEPS BURN KNOWN SEED [START]
//!   The value when all later pieces are known, from one sequence of STEPS played backwards after BURN more.
//!   With KNOWN steps the later holes are known too, dealt anew after so many steps. KNOWN 0 sees two holes.
//! atlas futures CAPS N OUT PIECES PLAYS BOARDS SEED START
//!   The first BOARDS boards against PLAYS dealt futures of PIECES pieces and all holes, START after them:
//!   f32, future by future, board by board, eight Holds and holes each.
//! atlas teach CAPS N OUT NET   writes what a net that gives the whole value says, in the same form
//! atlas walk OUT NET WIDTH LOCKS_PER_THREAD SEED [BLOCK [HOLES]]   writes the board after every lock (u64).
//!   With BLOCK the player sees that many pieces, plays them, then sees the next; it sees HOLES holes
//! CAPS from research/atlas/caps.py, its first N boards. Each round looks PIECES ahead in PLAYS dealt sequences.
//! NET=TABLES lets a lock leave the atlas for what that net says plus FEE rows, 0.5 unless set.
//! KNOWN=1 lets the solver see all holes of a block as well.
//! OUT, and START, hold N, the boards and their values in 1/2048 rows.
use blockfish::ai::exit::atlas::*;
use std::convert::TryInto;
use std::time::Instant;

fn caps(path: &str, n: usize) -> (Vec<u64>, Vec<f32>) {
    let v = std::fs::read(path).unwrap();
    let all = v.len() / 12;
    let n = n.min(all);
    let caps = (0..n).map(|i| u64::from_le_bytes(v[8 * i..][..8].try_into().unwrap())).collect();
    let count = (0..n).map(|i| u32::from_le_bytes(v[8 * all + 4 * i..][..4].try_into().unwrap()) as f32).collect();
    (caps, count)
}
fn main() {
    let a: Vec<String> = std::env::args().skip(1).collect();
    let n = |i: usize| a[i].parse::<usize>().unwrap();
    if a[0] == "walk" {
        let net = &blockfish::ai::exit::Net::open(&a[2]);
        let (block, holes) = (a.get(6).map_or(0, |x| x.parse().unwrap()), a.get(7).map_or(9, |x| x.parse().unwrap()));
        let all: Vec<(Vec<u64>, usize)> = std::thread::scope(|s| {
            let hs: Vec<_> = (0..4).map(|k| { let (l, w, sd) = (n(4), n(3), ((n(5) as u64) << 32 | k).wrapping_mul(0x9fb21c651e98df25)); s.spawn(move || walk(net, sd, l, w, block, holes)) }).collect();
            hs.into_iter().map(|h| h.join().unwrap()).collect()
        });
        std::fs::write(&a[1], all.iter().flat_map(|x| x.0.iter().flat_map(|x| x.to_le_bytes())).collect::<Vec<u8>>()).unwrap();
        let rate = all.iter().map(|x| x.1).sum::<usize>() as f64 / all.iter().map(|x| x.0.len()).sum::<usize>() as f64;
        println!("{:.5} rows/lock, {:.2} pieces/100 rows", rate, 100. / rate);
        return;
    }
    if a[0] == "teach" {
        let at = Atlas::new(caps(&a[1], n(2)).0);
        let mut v = Values::new(at.len());
        v.taught(&at, &blockfish::ai::exit::Net::open(&a[4]));
        return v.save(&at, &a[3]);
    }
    assert!(["solve", "film", "futures"].contains(&&a[0][..]));
    let start = Instant::now();
    let (list, count) = caps(&a[1], n(2));
    // Both images of a board that is its own mirror image share a number, the second place stays empty.
    let weight: Vec<f32> = list.iter().zip(&count).flat_map(|(&c, &w)| if c == flip(c) { [w, 0.] } else { [w / 2.; 2] }).collect();
    let at = Atlas::new(list);
    let net = std::env::var("NET").ok().map(|f| blockfish::ai::exit::Net::open(&f));
    let fee = std::env::var("FEE").map_or(0.5, |x| x.parse().unwrap());
    let m = Moves::new(&at, net.as_ref().map(|n| (n, fee)));
    drop(net);
    println!("{} boards, {:?} locks kept, {:.3} of all legal ones, {:.0}s", at.caps.len(), m.len(), m.kept[0] as f64 / m.kept[1] as f64, start.elapsed().as_secs_f64());
    let mut v = Values::new(at.len());
    if let Some(f) = a.get(8) {
        v.load(&at, f)
    }
    let mut w = Work::new(at.len());
    let mut rng = n(7) as u64;
    let (pieces, plays) = (n(4), n(5));
    if a[0] == "futures" {
        let mut out = vec![];
        for _ in 0..plays {
            let q = deal(&mut rng, pieces);
            let hands: Vec<usize> = (0..8).map(|_| loop {
                let x = deal(&mut rng, 7).iter().take(4).fold(0, |s, p| s * 7 + p) * 37 % 700;
                if x / 10 % 10 != x % 10 { break x }
            }).collect();
            let x = w.futures(&at, &m, &v, &q, &third(&mut rng), n(6), &hands);
            out.extend(x.iter().flat_map(|x| x.to_le_bytes()))
        }
        std::fs::write(&a[3], out).unwrap();
        return println!("{:.0}s", start.elapsed().as_secs_f64());
    }
    if a[0] == "film" {
        let rates = {
            let q = deal(&mut rng, pieces + plays);
            w.film(&at, &m, &mut v, &q, plays, a[6].parse().unwrap_or(0), &mut rng)
        };
        let mean = rates.iter().sum::<f64>() / 4.;
        println!("{:.5} rows/lock, {:.2} pieces/100 rows, by quarter {:.1?}, {:.0}s", mean, 100. / mean, rates.iter().map(|x| 100. / x).collect::<Vec<_>>(), start.elapsed().as_secs_f64());
        return v.save(&at, &a[3]);
    }
    let known = std::env::var("KNOWN").is_ok();
    for round in 0..n(6) {
        // Seeing one piece at a time needs no sampling.
        let q: Vec<_> = if pieces == 1 && !known { (0..7).map(|p| (vec![p], None)).collect() } else { (0..plays).map(|_| (deal(&mut rng, pieces), if known { Some(third(&mut rng)) } else { None })).collect() };
        // The dealt sequences differ from round to round, so later rounds only correct the average.
        let step = if pieces == 1 && !known { 1. } else { 2. / (round + 2) as f32 };
        let (rate, moved) = w.turn(&at, &m, &mut v, &q, &weight, step);
        println!("round {round}: {rate:.5} rows/lock, {:.2} pieces/100 rows, values moved {moved:.4}, stuck {:.4}, {:.0}s", 100. / rate, stuck(&v, &weight), start.elapsed().as_secs_f64(), round = round, rate = rate, moved = moved)
    }
    v.save(&at, &a[3])
}
