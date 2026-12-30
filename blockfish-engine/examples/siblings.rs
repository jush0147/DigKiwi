//! siblings SEED MINUTES GAP FAN FUTURES WIDE EYE OUT     Lessons in how far apart the first locks of ONE board really are. V2 Wide 48 Net walks garbage without end; on every board with a choice each lock
//! at most GAP rows behind its best, FAN at the most, is played on for four locks in FUTURES futures they share, by V2 Wide of twelve futures with beams WIDE and EYE. Offline; every player sees only the
//! public view. Prints locks, boards with a choice, plays, games lost, seconds.
//! OUT, little endian. A board: u64 cells (60 bits) and the number of locks (4); u64 Hold, Current and Next (three bits each), the rest of the bag (7), nine hole columns from the top (four bits each, 15 for
//! none). Then each lock, V2 Wide's own first: u64 cells after it (60), Hold (3), dig (1); i16 rows behind by V2 Wide's word, and an i16 for the rows paid in each future, all in thousandths.
use blockfish::{ai::{Endless, Follow}, decision::{Engine, Strategy}};
use std::{io::Write, time::Instant};
fn main() {
    let a: Vec<String> = std::env::args().skip(1).collect();
    let n = |i: usize| a[i].parse::<u64>().unwrap();
    let (seed, end) = (n(0), 60. * a[1].parse::<f64>().unwrap());
    let start = Instant::now();
    let mut e = Engine::new(Strategy::WideV2).unwrap();
    e.sample(4, 1);
    e.learn();
    let mut who = Follow::new(&e, (n(5) as usize, n(6) as usize)).unwrap();
    let mut x = Endless::new(&e, seed).unwrap();
    let mut out = std::io::BufWriter::new(std::fs::File::create(&a[7]).unwrap());
    let milli = |x: f64| (1000. * x).round().clamp(-32768., 32767.) as i16;
    let (mut locks, mut boards, mut plays, mut lost) = (0u64, 0u64, 0u64, 0u64);
    while start.elapsed().as_secs_f64() < end {
        let sound = x.think(&mut e);
        if locks >= 60 && sound {
            let salt = (seed ^ locks << 40).wrapping_mul(0xd1342543de82ef95);
            if let Some(x) = x.lesson(&e, &mut who, (a[2].parse().unwrap(), n(3) as usize), n(4), salt) {
                boards += 1;
                plays += x.tried.len() as u64 * n(4);
                let two = x.q.iter().enumerate().fold(0u64, |b, (i, p)| b | (*p as u64) << 3 * i) | (x.bag as u64) << 21 | (0..9).fold(0u64, |b, i| b | (x.holes.get(i).copied().unwrap_or(15) as u64) << 28 + 4 * i);
                out.write_all(&(x.cap | (x.tried.len() as u64) << 60).to_le_bytes()).unwrap();
                out.write_all(&two.to_le_bytes()).unwrap();
                for (cap, hand, dig, said, costs) in x.tried {
                    out.write_all(&(cap | (hand as u64) << 60 | (dig as u64) << 63).to_le_bytes()).unwrap();
                    for v in std::iter::once(said).chain(costs) {
                        out.write_all(&milli(v).to_le_bytes()).unwrap()
                    }
                }
            }
        }
        lost += x.go(&e, sound).is_none() as u64;
        locks += 1
    }
    out.flush().unwrap();
    println!("{locks},{boards},{plays},{lost},{:.0}", start.elapsed().as_secs_f64())
}
