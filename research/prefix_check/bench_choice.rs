//! bench_choice VARIANT.. < lines of `headroom_boards`     What Neon's players of #283, built as in `prefix_prior_bench`, play on the measured boards.
//! One line a board: seed, lock, the measured locks, the observation, then for each variant `NAME=milliseconds decision`. No play, only public information.
use blockfish::decision::{Engine, Observation, Strategy};
use std::{io::BufRead, time::Instant};

fn main() {
    let names: Vec<String> = std::env::args().skip(1).collect();
    let mut players: Vec<Engine> = names.iter().map(|n| {
        let (funnel, prior, net) = match n.as_str() {
            "shipped" => (false, None, false),
            "base" => (true, None, false),
            "p0" => (true, Some(0), false),
            "p15_net" => (true, Some(15), true),
            "p40" => (true, Some(40), false),
            "p40_net" => (true, Some(40), true),
            "p80_net" => (true, Some(80), true),
            _ => panic!("{n}"),
        };
        let mut e = Engine::new(Strategy::WideV2).unwrap();
        e.sample(4, 1);
        e.learn();
        if funnel {
            e.set_funnel(192, 48, 24)
        }
        e.set_prefix_prior(None, prior, net);
        e
    }).collect();
    for l in std::io::stdin().lock().lines().map(|x| x.unwrap()) {
        let p: Vec<&str> = l.split('\t').collect();
        let o: Observation = serde_json::from_str(p[3]).unwrap();
        let mut line = p[..4].join("\t");
        for (n, e) in names.iter().zip(&mut players) {
            let t = Instant::now();
            let d = e.decide(&o, None).unwrap();
            let ms = t.elapsed().as_secs_f64() * 1000.;
            line += &format!("\t{n}={ms:.1} {}", serde_json::to_string(&d).unwrap())
        }
        println!("{line}")
    }
}
