//! optimality-gap PIECES WINDOW HOLES LOCKS
mod game;
mod play;
mod search;
mod solve;
use game::*;
use play::*;
use search::*;
use solve::*;

fn main() {
    let a: Vec<String> = std::env::args().skip(1).collect();
    let (m, k, locks) = (a[1].parse().unwrap(), a[2].parse().unwrap(), a[3].parse::<usize>().unwrap());
    let g = &Game::new(&a[0], m, k);
    let t = std::time::Instant::now();
    let s = &solve(g, 1e-4);
    println!("# {} window {m} holes {k}: best rate {:.5}, {:.3} locks/row, {:.0}s", a[0], s.rate, 1. / s.rate, t.elapsed().as_secs_f64());
    let r = play(g, s, 1, 1_000_000, |st, acts, _| *acts.iter().max_by(|x, y| st.worth(g, s, **x).total_cmp(&st.worth(g, s, **y))).unwrap());
    println!("# optimal player: simulated {:.5} loss {:.1e} resets {:.1e}", r.rows / r.locks, r.loss / r.locks, r.resets / r.locks);
    let seen = visits(g, s);
    let exact = Leaf::exact(g, s);
    let mut leaves = vec![];
    for (i, name) in ["cells", "flux", "rich"].iter().enumerate() {
        let (l, e) = Leaf::fit(g, &exact, &seen, i);
        println!("# leaf {name}: error {e:.3} rows");
        leaves.push((name.to_string(), l));
    }
    for sd in [0.1, 0.2, 0.4] {
        let l = leaves[1].1.noisy(g, sd, 5);
        leaves.push((format!("flux+{sd}"), l));
    }
    leaves.push(("table".into(), exact));
    println!("leaf,depth,worlds,beam,clip,loss_percent,se,rate,resets");
    let mut jobs = vec![];
    for (name, l) in &leaves {
        for d in [0, 1, 2, 3, 4, 5, 6, 8, 10] {
            // The first three leaves trace the whole curve.
            if d > 5 && !["cells", "flux", "rich"].contains(&name.as_str()) {
                continue;
            }
            jobs.push((name, l, d, 12, f32::MAX, 256))
        }
    }
    for (name, l) in [&leaves[1], &leaves[2]] {
        for d in [3, 4] {
            jobs.push((name, l, d, 48, f32::MAX, 256));
            jobs.push((name, l, d, 12, 1.1, 256));
            jobs.push((name, l, d, 12, f32::MAX, 32));
        }
    }
    for (name, l, d, worlds, clip, beam) in jobs {
        let mut parts = vec![Score::default(); 16];
        parallel(&mut parts, 1, |i, out| {
            let mut p = Search::new(g, l, d, worlds);
            p.clip = clip;
            p.beam = beam;
            out[0] = play(g, s, 1000 + i as u64, locks / 16, |st, acts, rng| p.choose(st, acts, rng))
        });
        let x: Vec<f64> = parts.iter().map(|p| 100. * p.loss / p.locks / s.rate).collect();
        let mean = x.iter().sum::<f64>() / 16.;
        let se = (x.iter().map(|v| (v - mean).powi(2)).sum::<f64>() / 240.).sqrt();
        let sum = |f: fn(&Score) -> f64| parts.iter().map(f).sum::<f64>();
        println!("{name},{d},{worlds},{beam},{},{mean:.3},{se:.3},{:.5},{:.1e}", if clip > 9. { 0. } else { clip }, sum(|p| p.rows) / sum(|p| p.locks), sum(|p| p.resets) / sum(|p| p.locks));
    }
}
