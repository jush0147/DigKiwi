//! oncr_boards < lines of `headroom_boards`     Neon's ONCR (#234), exactly as frozen in 4b4f0d17, on the measured boards of #212.
//! Writes seed, lock, the places of its two best locks among the measured ones (-1: not measured), the lead, what the rollouts said, and whether it changed its mind.
use blockfish::decision::{Decision, Engine, Observation, Strategy};
use std::io::BufRead;

fn main() {
    std::env::set_var("KITE_ONCR", "1");
    let mut e = Engine::new(Strategy::WideV2).unwrap();
    e.sample(4, 1);
    e.learn();
    for l in std::io::stdin().lock().lines().map(|x| x.unwrap()) {
        let v: Vec<&str> = l.split('\t').collect();
        let tried: Vec<(u64, u8, u8)> = v[2]
            .split(';')
            .map(|x| {
                let f: Vec<&str> = x.split(',').collect();
                (f[0].parse().unwrap(), f[1].parse().unwrap(), f[2].parse().unwrap())
            })
            .collect();
        let o: Observation = serde_json::from_str(v[3]).unwrap();
        let before = e.oncr_stats().1;
        assert!(matches!(e.decide(&o, None), Ok(Decision::Play { .. })));
        if let Some(c) = e.last_close() {
            let at = |x: (u64, u8, u8)| tried.iter().position(|y| *y == x).map_or(-1, |i| i as i32);
            println!(
                "{}\t{}\t{}\t{}\t{:.3}\t{:.5}\t{}",
                v[0],
                v[1],
                at((c.cap0, c.hand0, c.dug0)),
                at((c.cap1, c.hand1, c.dug1)),
                c.gap_milli,
                e.last_dd(),
                e.oncr_stats().1 - before
            );
        }
    }
}
