//! second_sight FIRST:LAST THREADS LOCKS:WIDTH.. < boards-all     What a small search that sees the whole future pays for every candidate lock in the futures of
//! `second_level` (SALT as there): seed, lock number, then LOOK:place=costs in rows. Offline only. A look may also be a follower's trial, `usual:LOCKS` or `cheap:LOCKS` (that
//! of #411): it is given twice, with the luck of the reveals taken off and left in (`usual:LOCKS:off`, `usual:LOCKS:in`).
use blockfish::decision::{Engine, SteadyForm, Strategy, USUAL};
use std::{io::BufRead, sync::Mutex, time::Instant};
/// The trial of #411 and its network.
const CHEAP: SteadyForm = SteadyForm { locks: 4, beams: (64, 24), worlds: 4, ahead: 9, last: 16, luck: 8, top: 2, end: (32, 8), lite: 7 };
static LITE: &[u8] = include_bytes!("../src/ai/flux/lite.bin");
fn main() {
    let a: Vec<String> = std::env::args().skip(1).collect();
    let two = |x: &str| { let (p, q) = x.split_once(':').unwrap(); (p.parse::<usize>().unwrap(), q.parse::<usize>().unwrap()) };
    let (from, to) = two(&a[0]);
    let looks: Vec<(usize, usize)> = a[2..].iter().filter(|x| x.as_bytes()[0].is_ascii_digit()).map(|x| two(x)).collect();
    let tried: Vec<(String, usize)> = a[2..].iter().filter(|x| !x.as_bytes()[0].is_ascii_digit()).map(|x| { let (p, q) = x.split_once(':').unwrap(); (p.into(), q.parse().unwrap()) }).collect();
    let salt = 0x452821e638d01377 ^ std::env::var("SALT").map_or(0, |x| x.parse::<u64>().unwrap() << 40);
    let lines = Mutex::new(std::io::stdin().lock().lines().map(|x| x.unwrap()).collect::<Vec<_>>().into_iter());
    let spent = Mutex::new((0usize, 0f64));
    std::thread::scope(|s| {
        for _ in 0..a[1].parse().unwrap() {
            s.spawn(|| {
                let mut e = Engine::new(Strategy::WideV2).unwrap();
                e.sample(4, 1);
                e.learn();
                let mut t = e.steady_table(USUAL, None);
                let mut play: Vec<_> = tried.iter().map(|(n, locks)| match n.as_str() {
                    "usual" => e.steady_table(SteadyForm { locks: *locks, ..USUAL }, None),
                    "cheap" => e.steady_table(SteadyForm { locks: *locks, ..CHEAP }, Some(LITE)),
                    _ => panic!("look"),
                }).collect();
                loop {
                    let Some(l) = lines.lock().unwrap().next() else { break };
                    let p: Vec<&str> = l.split('\t').collect();
                    let list: Vec<(u64, u8, bool)> = p[2].split(';').map(|x| { let v: Vec<&str> = x.split(',').collect(); (v[0].parse().unwrap(), v[1].parse().unwrap(), v[2] == "1") }).collect();
                    let start = Instant::now();
                    let c = t.foresight(&serde_json::from_str(p[4]).unwrap(), &list, from as u64..to as u64, salt, &looks);
                    { let mut x = spent.lock().unwrap(); x.0 += list.len() * (to - from); x.1 += start.elapsed().as_secs_f64() }
                    let mut out = format!("{}\t{}", p[0], p[1]);
                    for (j, c) in c.iter().enumerate() {
                        for (i, k) in looks.iter().enumerate() {
                            out += &format!("\t{}:{}:{j}={}", k.0, k.1, c.iter().map(|v| format!("{:.3}", v[i])).collect::<Vec<_>>().join(","))
                        }
                    }
                    for (t, (n, locks)) in play.iter_mut().zip(&tried) {
                        for (j, c) in t.both(&serde_json::from_str(p[4]).unwrap(), &list, from as u64..to as u64, salt).iter().enumerate() {
                            for (i, how) in ["off", "in"].iter().enumerate() {
                                out += &format!("\t{n}:{locks}:{how}:{j}={}", c.iter().map(|v| format!("{:.3}", v[i])).collect::<Vec<_>>().join(","))
                            }
                        }
                    }
                    println!("{out}")
                }
            });
        }
    });
    let x = spent.into_inner().unwrap();
    eprintln!("{} futures of a lock, {:.3} ms each on one thread for all looks", x.0, 1000. * x.1 / x.0 as f64)
}
