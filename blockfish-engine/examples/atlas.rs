//! Solves the endless game on a list of boards. See research/atlas/LOG.md.
//! atlas solve CAPS N OUT PIECES PLAYS ROUNDS SEED [START]
//! atlas walk OUT NET WIDTH LOCKS_PER_THREAD SEED   writes the board after every lock (u64)
//! CAPS from research/atlas/caps.py, its first N boards. Each round looks PIECES ahead in PLAYS dealt sequences.
//! NET=TABLES lets a lock leave the atlas for what that net says plus FEE rows, 0.5 unless set.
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
        let all: Vec<Vec<u64>> = std::thread::scope(|s| {
            let hs: Vec<_> = (0..4).map(|k| { let (l, w, sd) = (n(4), n(3), ((n(5) as u64) << 32 | k).wrapping_mul(0x9fb21c651e98df25)); s.spawn(move || walk(net, sd, l, w)) }).collect();
            hs.into_iter().map(|h| h.join().unwrap()).collect()
        });
        std::fs::write(&a[1], all.concat().iter().flat_map(|x| x.to_le_bytes()).collect::<Vec<u8>>()).unwrap();
        return;
    }
    assert_eq!(a[0], "solve");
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
    for round in 0..n(6) {
        // Seeing one piece at a time needs no sampling.
        let q: Vec<Vec<usize>> = if pieces == 1 { (0..7).map(|p| vec![p]).collect() } else { (0..plays).map(|_| deal(&mut rng, pieces)).collect() };
        let (rate, moved) = w.turn(&at, &m, &mut v, &q, &weight);
        println!("round {round}: {rate:.5} rows/lock, {:.2} pieces/100 rows, values moved {moved:.4}, stuck {:.4}, {:.0}s", 100. / rate, stuck(&v, &weight), start.elapsed().as_secs_f64(), round = round, rate = rate, moved = moved)
    }
    v.save(&at, &a[3])
}
