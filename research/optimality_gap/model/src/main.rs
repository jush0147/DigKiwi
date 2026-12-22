//! optimality-gap PIECES WINDOW HOLES LOCKS [BOARDS LEAF DEPTH | luck LEAF DEPTH]
mod game;
mod luck;
mod play;
mod search;
mod solve;
use game::*;
use play::*;
use search::*;
use solve::*;

/// Rehearse the rollout measurement of the real game where the truth is known.
/// The player is a sampled search, the rollouts use a weaker and cheaper one.
fn rehearse(g: &Game, s: &Solution, leaf: &Leaf, depth: usize, weak: &Leaf, boards: usize) {
    println!("board,rank,first,second,gain,var,truth");
    let mut parts = vec![String::new(); 16];
    parallel(&mut parts, 1, |part, out| {
        let mut wide = Search::new(g, leaf, depth, 12);
        let mut cheap = Search::new(g, weak, 1, 4);
        let mut n = 0;
        let mut t = 0;
        play(g, s, 500 + part as u64, boards / 16 * 7, |st, acts, rng| {
            let pick = wide.choose(st, acts, rng);
            t += 1;
            if t % 7 == 0 && acts.len() > 1 {
                let mut order: Vec<usize> = (0..acts.len()).collect();
                order.sort_by(|&a, &b| wide.total[b].total_cmp(&wide.total[a]));
                order.truncate(4);
                let best = acts.iter().map(|&a| st.worth(g, s, a)).fold(f32::MIN, f32::max);
                let runs: Vec<Vec<f64>> = order.iter().map(|&i| (0..64u64).map(|f| {
                    let mut luck = Rng((part as u64) << 40 | (n as u64) << 8 | f);
                    let mut think = Rng(!luck.next());
                    let mut x = *st;
                    let mut v = x.step(g, Some(acts[i]), &mut luck);
                    for _ in 0..12 {
                        let a = x.acts(g);
                        let c = if a.is_empty() { None } else { Some(cheap.choose(&x, &a, &mut think)) };
                        v += x.step(g, c, &mut luck);
                    }
                    let h = &g.holes[x.holes];
                    v + weak.at(x.cap, x.hand, [h[0] as usize, h[1] as usize]) as f64
                }).collect()).collect();
                let mean = |v: &[f64]| v.iter().sum::<f64>() / v.len() as f64;
                for (rank, r) in runs.iter().enumerate() {
                    let d: Vec<f64> = r.iter().zip(&runs[0]).map(|(a, b)| a - b).collect();
                    let m = mean(&d);
                    let var = d.iter().map(|x| (x - m).powi(2)).sum::<f64>() / 63.;
                    out[0] += &format!("{},{rank},{:.5},{:.5},{m:.5},{var:.5},{:.5}\n", part * 100000 + n, mean(&r[..32]), mean(&r[32..]), st.worth(g, s, acts[order[rank]]) - best)
                }
                n += 1;
            }
            pick
        });
    });
    print!("{}", parts.concat());
}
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
    if a.get(4).map_or(false, |x| x == "luck") {
        let find = |n: &str| &leaves.iter().find(|l| l.0 == n).unwrap().1;
        let judges: Vec<_> = ["cells", "flux+0.4", "flux+0.2", "flux", "rich", "table"].iter().flat_map(|n| [false, true].map(|b| (format!("{n}{}", if b { ", next piece averaged" } else { "" }), find(n), b))).collect();
        return luck::compare(g, s, (find(&a[5]), a[6].parse().unwrap()), &judges, 185, locks / 185);
    }
    if let Some(boards) = a.get(4) {
        let i = leaves.iter().position(|l| l.0 == a[5]).unwrap();
        return rehearse(g, s, &leaves[i].1, a[6].parse().unwrap(), &leaves[1].1, boards.parse().unwrap());
    }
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
