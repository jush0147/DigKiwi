//! select_choice VARIANT.. < lines of `headroom_boards`     What Neon's players of #284, built as in `selective_bench`, play on the measured boards.
//! One line a board: seed, lock, the measured locks, the observation, then for each variant `NAME=milliseconds decision`. No play, only public information.
use blockfish::decision::{Engine, Observation, Strategy};
use std::{io::BufRead, time::Instant};

fn main() {
    let names: Vec<String> = std::env::args().skip(1).collect();
    let mut players: Vec<Engine> = names.iter().map(|n| {
        let mut e = Engine::new(Strategy::WideV2).unwrap();
        e.sample(4, std::env::var("THREADS").map_or(1, |x| x.parse().unwrap()));
        e.learn();
        assert!(["shipped", "base", "sel_v2", "sel_wide"].contains(&n.as_str()));
        e.set_funnel(n == "base" || n == "sel_v2");
        e.set_selective_v2(n.starts_with("sel"));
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
