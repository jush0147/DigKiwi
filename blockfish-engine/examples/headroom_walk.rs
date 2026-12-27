//! headroom_walk NET SEED LOCKS WORLDS OUT     V2 Wide of twelve futures plays on, and every lock is written down with what it had said about it.
//! Twenty bytes a lock, little endian: u64 board after the lock (60 bits), Hold (3), dig (1); u64 rows in sight as hole columns, topmost first, four
//! bits each and 15 for none (36), the five pieces to come (15), the rest of the bag (7), lines cleared (3), first lock of a stretch (1); i16 the word
//! and i16 the luck of the reveal after it, in thousandths of a row.
use blockfish::ai::exit::{limit::headroom_walk, Net};
use std::{io::Write, sync::Arc};

fn main() {
    let a: Vec<String> = std::env::args().skip(1).collect();
    let net = Arc::new(Net::open(&a[0]));
    let mut out = std::io::BufWriter::new(std::fs::File::create(&a[4]).unwrap());
    let milli = |x: f64| (1000. * x).round().clamp(-32768., 32767.) as i16;
    let mut n = 0;
    headroom_walk(&net, a[1].parse().unwrap(), a[2].parse().unwrap(), a[3].parse().unwrap(), |s| {
        let one = s.cap | (s.hand as u64) << 60 | (s.dig as u64) << 63;
        let mut two = (0..9).fold(0, |b, i| b | s.holes.get(i).copied().unwrap_or(15) << 4 * i);
        two |= s.q.iter().take(5).enumerate().fold(0, |b, (i, p)| b | (*p as u64) << 36 + 3 * i);
        two |= (s.bag as u64) << 51 | (s.lines as u64) << 58 | (s.fresh as u64) << 61;
        for b in [&one.to_le_bytes()[..], &two.to_le_bytes()[..], &milli(s.said).to_le_bytes()[..], &milli(s.luck).to_le_bytes()[..]] {
            out.write_all(b).unwrap()
        }
        n += 1;
        if n % 100 == 0 {
            out.flush().unwrap()
        }
    });
    out.flush().unwrap()
}
