//! endless SEED MINUTES PLAYER..     The shipped players in garbage without end, a hundred locks each in turn, every one in its own game, until the time is up. Offline.
//! PLAYER: plain (V2 Wide 48 Net), trial (V2 Wide 48 Trial), luck (plain that bets on luck at every lock, as V2 Wide 48 Luck with `--early` does before its line; target 165).
//! CHECK=N follows the first player for N locks and only prints how often each of the others would lock another way on the same boards.
//! One line a hundred locks: player, rows dug, rows won by luck, games lost, seconds. The first sixty locks of a game count for nothing.
use blockfish::{ai::Endless, decision::{Engine, Strategy}};
use std::{io::Write, time::{Duration, Instant}};
fn main() {
    let a: Vec<String> = std::env::args().skip(1).collect();
    let (seed, end) = (a[0].parse::<u64>().unwrap(), 60. * a[1].parse::<f64>().unwrap());
    let start = Instant::now();
    let mut seats: Vec<_> = a[2..].iter().enumerate().map(|(i, name)| {
        let mut e = Engine::new(Strategy::WideV2).unwrap();
        e.sample(4, 1);
        e.learn();
        match &name[..] {
            "plain" => {}
            "trial" => e.set_selective_v2(true),
            "luck" => e.patience(0, 165, 1, Duration::ZERO, true),
            _ => panic!("no such player"),
        }
        let mut x = Endless::new(&e, seed.wrapping_add(i as u64).wrapping_mul(0x9e3779b97f4a7c15)).unwrap();
        for _ in 0..60 {
            x.step(&mut e);
        }
        (name, e, x)
    }).collect();
    if let Ok(n) = std::env::var("CHECK") {
        let n: u32 = n.parse().unwrap();
        let mut other = vec![0; seats.len()];
        for _ in 0..n {
            let (first, rest) = seats.split_first_mut().unwrap();
            let own = first.2.ask(&mut first.1);
            for (k, (_, e, _)) in rest.iter_mut().enumerate() {
                other[k + 1] += (first.2.ask(e) != own) as u32
            }
            first.2.step(&mut first.1);
        }
        for (x, k) in seats.iter().zip(other) {
            println!("{}: {k} of {n}", x.0)
        }
        return;
    }
    while start.elapsed().as_secs_f64() < end {
        for (name, e, x) in &mut seats {
            let (t, mut sum, mut lost) = (Instant::now(), [0.; 2], 0);
            for _ in 0..100 {
                match x.step(e) {
                    Some(v) => sum = [sum[0] + v[0], sum[1] + v[1]],
                    None => lost += 1,
                }
            }
            writeln!(std::io::stdout(), "{name},{},{:.4},{lost},{:.1}", sum[0], sum[1], t.elapsed().as_secs_f64()).unwrap()
        }
    }
}
