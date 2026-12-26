//! arena NAME [LOCKS] [SEED]   Score one formula: pieces per 100 garbage rows, lower is better.
//! arena all [LOCKS] [SEED]    Every formula.
//! arena net:SMALL+DENSE ..    The network, for comparison.
//! arena tune NAME C0,C1,.. MINUTES [LOCKS]   Look for better constants, starting from these. Prints the best found so far.
//! arena fit NAME C0,C1,.. NET [LOCKS]       Constants that agree best with the network on good boards. Seconds, not minutes.
//! arena boards NET LOCKS SEED FILE            Boards and what the network says of them, to study elsewhere.
//! arena tables NET LOCKS SEED FILE NAME       The same for the tables of opus_b or opus_c.
//! With NAME PLAYER at its end, the formula PLAYER plays instead and the boards that its plans end on are added.
//! Constants written as 0 stay 0, so that parts can be left out.
//! arena duel-judges NET SEED LOCKS [NET2@]WIDTH:CHANCE..   What other searches say about the same duels.
//! arena duel-calm NET SEED LOCKS FUTURES MORE   The same duels played on without luck.
//! arena strong NET SEED WIDTH:CHANCE FUTURES DUELS WIDTH:CHANCE..   Duels of a stronger player, played on by itself.
//! arena wide NET SEED WIDTH:CHANCE LOCKS TIMES..   What V2 Wide with 12 x TIMES futures says about the same duels.
//! arena duel-ends NET SEED   Every last board behind the two choices of the same duels.
//! arena errors NET SEED BOARDS FUTURES LOCKS NAME..   How wrong the network and formulas are, four threads. See `arena::errors`.
//! arena swaps NET SEED SWAPS FUTURES LOCKS   With MEND=FILE. See `arena::swaps`.
//! arena duels NET SEED FUTURES LOCKS   Until it is stopped. See `arena::duels`.
//! arena at NAME C0,C1,.. [LOCKS] [SEED]      Score a formula with these constants.
//! An endless game with public information only, the same search of width 16 for everyone. LOCKS is per thread, four threads.
//! 20,000 locks tell formulas apart that differ by 1. The table in research/arena/README.md uses 240,000.
use blockfish::ai::exit::{arena, measure, Net};
/// Many noisy tries around a center that moves toward the better half of them.
fn tune(name: &str, mut center: Vec<f32>, minutes: f64, locks: u64, set: &dyn Fn(&[f32])) {
    let net = &Net::ruled(arena::ALL.iter().find(|x| x.0 == name).expect("no such formula").1);
    let clock = std::time::Instant::now();
    let mut dice = 0x9e3779b97f4a7c15u64;
    let mut roll = || {
        // The sum of twelve even draws is close enough to a normal one.
        (0..12).map(|_| { dice ^= dice << 13; dice ^= dice >> 7; dice ^= dice << 17; (dice >> 40) as f32 / (1u64 << 24) as f32 }).sum::<f32>() - 6.
    };
    let score = |x: &[f32], seed: u64| -> f64 {
        set(x);
        let digs: u64 = std::thread::scope(|s| {
            let hs: Vec<_> = (0..4u64).map(|k| s.spawn(move || measure(net, (seed << 20 | k).wrapping_mul(0xd1342543de82ef95), locks, 16, 0, 0.53).digs)).collect();
            hs.into_iter().map(|h| h.join().unwrap()).sum()
        });
        400. * locks as f64 / digs.max(1) as f64
    };
    let mut step = 0.3;
    for round in 0.. {
        if clock.elapsed().as_secs_f64() > 60. * minutes {
            break;
        }
        // Mirrored pairs on the same game.
        let mut tries: Vec<(f64, Vec<f32>)> = vec![];
        for _ in 0..5 {
            let d: Vec<f32> = center.iter().map(|c| { let x = roll(); if *c == 0. { 0. } else { step * (c.abs() + 0.02) * x } }).collect();
            for side in [1., -1.] {
                let x: Vec<f32> = center.iter().zip(&d).map(|(c, d)| c + side * d).collect();
                tries.push((score(&x, 1000 + round), x))
            }
        }
        tries.sort_by(|x, y| x.0.total_cmp(&y.0));
        let w = [0.4, 0.27, 0.18, 0.1, 0.05];
        center = (0..center.len()).map(|i| 0.3 * center[i] + 0.7 * tries.iter().zip(w).map(|(t, w)| w * t.1[i]).sum::<f32>()).collect();
        step = f32::max(step * 0.96, 0.08);
        println!("{:.0}s round {round}: tries {:.1} to {:.1}, center {}", clock.elapsed().as_secs_f64(), tries[0].0, tries[9].0, center.iter().map(|x| format!("{x:.4}")).collect::<Vec<_>>().join(","))
    }
}
/// Weighted least squares by Gauss and Newton, so that a formula need not be linear in its constants.
fn fit(name: &str, mut c: Vec<f32>, net: &Net, locks: usize, set: &dyn Fn(&[f32])) {
    let rule = arena::ALL.iter().find(|x| x.0 == name).expect("no such formula").1;
    let (learn, test) = (arena::Lessons::new(net, 77, locks), arena::Lessons::new(net, 78, locks));
    // The share of the network's spread that the formula explains, a constant aside.
    let share = |l: &arena::Lessons, f: &[f64]| {
        let w: f64 = l.said.iter().map(|x| x[1]).sum();
        let mean = |g: &dyn Fn(usize) -> f64| (0..f.len()).map(|i| l.said[i][1] * g(i)).sum::<f64>() / w;
        let (a, b) = (mean(&|i| l.said[i][0]), mean(&|i| l.said[i][0] - f[i]));
        1. - mean(&|i| (l.said[i][0] - f[i] - b).powi(2)) / mean(&|i| (l.said[i][0] - a).powi(2))
    };
    for round in 0..6 {
        set(&c);
        let f = learn.ask(rule);
        println!("round {round}: explains {:.1}% of what the network says, {:.1}% on other boards, constants {}", 100. * share(&learn, &f), 100. * share(&test, &test.ask(rule)), c.iter().map(|x| format!("{x:.4}")).collect::<Vec<_>>().join(","));
        let used: Vec<usize> = (0..c.len()).filter(|&i| c[i] != 0.).collect();
        let n = used.len() + 1;
        let mut cols = vec![vec![1.; f.len()]];
        for &i in &used {
            let h = 0.01 * c[i].abs() + 1e-3;
            let mut x = c.clone();
            x[i] += h;
            set(&x);
            cols.push(learn.ask(rule).iter().zip(&f).map(|(y, f)| (y - f) / h as f64).collect())
        }
        let mut m = vec![vec![0.; n + 1]; n];
        for i in 0..n {
            for j in 0..=n {
                m[i][j] = (0..f.len()).map(|b| learn.said[b][1] * cols[i][b] * if j < n { cols[j][b] } else { learn.said[b][0] - f[b] }).sum()
            }
            m[i][i] *= 1. + 1e-6;
            m[i][i] += 1e-6
        }
        for i in 0..n {
            let p = (i..n).max_by(|x, y| m[*x][i].abs().total_cmp(&m[*y][i].abs())).unwrap();
            m.swap(i, p);
            for j in 0..n {
                if j != i {
                    let q = m[j][i] / m[i][i];
                    for k in i..=n {
                        m[j][k] -= q * m[i][k]
                    }
                }
            }
        }
        for i in 1..n {
            c[used[i - 1]] += (m[i][n] / m[i][i]) as f32
        }
    }
}
fn main() {
    let a: Vec<String> = std::env::args().skip(1).collect();
    let n = |i: usize, d: u64| a.get(i).map_or(d, |x| x.parse().unwrap());
    let list = |x: &str| -> Vec<f32> { x.split(',').map(|x| x.parse().unwrap()).collect() };
    let set = |x: &[f32]| (0..arena::TRIAL.len()).for_each(|i| arena::TRIAL[i].store(x.get(i).map_or(u32::MAX, |x| x.to_bits()), std::sync::atomic::Ordering::Relaxed));
    if a[0] == "fit" {
        return fit(&a[1], list(&a[2]), &Net::open(a[3].strip_prefix("net:").unwrap_or(&a[3])), n(4, 3000) as usize, &set);
    }
    if a[0] == "boards" || a[0] == "tables" {
        let net = &Net::open(&a[1]);
        let l = match a.get(6) {
            Some(x) => arena::Lessons::own(net, arena::ALL.iter().find(|y| y.0 == x).expect("no such formula").1, n(3, 1), n(2, 1000) as usize),
            None => arena::Lessons::new(net, n(3, 1), n(2, 1000) as usize),
        };
        return l.print(&mut std::io::BufWriter::new(std::fs::File::create(&a[4]).unwrap()), a.get(5).map_or("", |x| x)).unwrap();
    }
    if a[0] == "errors" {
        let net = &Net::open(&a[1]);
        let rules: &Vec<_> = &a[6..].iter().map(|x| arena::ALL.iter().find(|y| y.0 == x).expect("no such formula").1).collect();
        let n = |i: usize| a[i].parse::<usize>().unwrap();
        let (seed, boards, futures, locks) = (n(2) as u64, n(3), n(4), n(5));
        std::thread::scope(|s| for k in 0..4 {
            s.spawn(move || arena::errors(net, rules, (seed << 8 | k).wrapping_mul(0xd1342543de82ef95), boards, futures, locks, |b, said, paid| {
                let said = said.iter().map(|x| format!("{x:.4}")).collect::<Vec<_>>().join(",");
                if futures == 0 { println!("{k},{b},{said}") } else { println!("{k},{b},{said},{:.4},{:.4}", paid[0], paid[1]) }
            }));
        });
        return;
    }
    if a[0] == "swaps" {
        let net = &Net::open(&a[1]);
        let n = |i: usize| a[i].parse::<usize>().unwrap();
        let (seed, swaps, futures, locks) = (n(2) as u64, n(3), n(4), n(5));
        std::thread::scope(|s| for k in 0..4 {
            s.spawn(move || arena::swaps(net, (seed << 8 | k).wrapping_mul(0xd1342543de82ef95), swaps, futures, locks, |t, d, more| {
                println!("{k},{t},{},{},{:.4},{:.4}", d[0] as u8, d[1] as u8, more[0], more[1])
            }));
        });
        return;
    }
    if a[0] == "duels" {
        let net = &Net::open(&a[1]);
        let n = |i: usize| a[i].parse::<usize>().unwrap();
        let (seed, futures, locks) = (n(2) as u64, n(3), n(4));
        std::thread::scope(|s| for k in 0..4 {
            s.spawn(move || arena::duels(net, (seed << 8 | k).wrapping_mul(0xd1342543de82ef95), futures, locks, |t, d, more| {
                println!("{k},{t},{},{:.4},{:.4}", d.iter().map(|x| format!("{}", (x * 1e4).round() / 1e4)).collect::<Vec<_>>().join(","), more[0], more[1])
            }));
        });
        return;
    }
    // ONLY names a file of duels (thread,lock) and leaves out all others.
    let only: std::collections::HashSet<(usize, usize)> = std::env::var("ONLY").map_or(Default::default(), |f| std::fs::read_to_string(f).unwrap().lines().map(|l| { let mut v = l.split(',').map(|x| x.parse().unwrap()); (v.next().unwrap(), v.next().unwrap()) }).collect());
    let only = &only;
    if a[0] == "duel-judges" {
        let (net, seed, most) = (&Net::open(&a[1]), a[2].parse::<u64>().unwrap(), a[3].parse::<usize>().unwrap());
        // WIDTH:CHANCE, or NET@WIDTH:CHANCE for another network than the one that plays.
        let nets: Vec<Option<Net>> = a[4..].iter().map(|x| x.split_once('@').map(|y| Net::open(y.0))).collect();
        let judges: &Vec<(&Net, usize, usize)> = &a[4..].iter().zip(&nets).map(|(x, n)| x.rsplit('@').next().unwrap().split_once(':').map(|(w, c)| (n.as_ref().unwrap_or(net), w.parse().unwrap(), c.parse().unwrap())).unwrap()).collect();
        std::thread::scope(|s| for k in 0..4 {
            s.spawn(move || arena::duel_judges(net, judges, (seed << 8 | k).wrapping_mul(0xd1342543de82ef95), most, &|t| only.is_empty() || only.contains(&(k as usize, t)), |t, d| println!("{k},{t},{}", d.iter().map(|x| format!("{x:.4}")).collect::<Vec<_>>().join(","))));
        });
        return;
    }
    if a[0] == "duel-calm" {
        let net = &Net::open(&a[1]);
        let n = |i: usize| a[i].parse::<usize>().unwrap();
        let (seed, most, futures, locks) = (n(2) as u64, n(3), n(4), n(5));
        std::thread::scope(|s| for k in 0..4 {
            s.spawn(move || arena::duel_calm(net, (seed << 8 | k).wrapping_mul(0xd1342543de82ef95), most, &|t| only.is_empty() || only.contains(&(k as usize, t)), futures, locks, |t, d| println!("{k},{t},{}", d.iter().map(|x| format!("{x:.4}")).collect::<Vec<_>>().join(","))));
        });
        return;
    }
    if a[0] == "strong" {
        let net = &Net::open(&a[1]);
        let two = |x: &str| x.split_once(':').map(|(w, c)| (w.parse::<usize>().unwrap(), c.parse::<usize>().unwrap())).unwrap();
        let (seed, base, futures, most) = (a[2].parse::<u64>().unwrap(), two(&a[3]), a[4].parse::<usize>().unwrap(), a[5].parse::<usize>().unwrap());
        let judges: &Vec<(usize, usize)> = &a[6..].iter().map(|x| two(x)).collect();
        std::thread::scope(|s| for k in 0..4 {
            s.spawn(move || arena::strong(net, base, judges, (seed << 8 | k).wrapping_mul(0xd1342543de82ef95), futures, most, |t, d| println!("{k},{t},{}", d.iter().map(|x| format!("{x:.4}")).collect::<Vec<_>>().join(","))));
        });
        return;
    }
    if a[0] == "wide" {
        let net = &std::sync::Arc::new(Net::open(&a[1]));
        let base = a[3].split_once(':').map(|(w, c)| (w.parse::<usize>().unwrap(), c.parse::<usize>().unwrap())).unwrap();
        let (seed, most) = (a[2].parse::<u64>().unwrap(), a[4].parse::<usize>().unwrap());
        let more: &Vec<usize> = &a[5..].iter().map(|x| x.parse().unwrap()).collect();
        std::thread::scope(|s| for k in 0..4 {
            s.spawn(move || arena::wide(net, base, more, (seed << 8 | k).wrapping_mul(0xd1342543de82ef95), most, &|t| only.is_empty() || only.contains(&(k as usize, t)), |t, d| println!("{k},{t},{}", d.iter().map(|x| format!("{x:.4}")).collect::<Vec<_>>().join(","))));
        });
        return;
    }
    if a[0] == "duel-ends" {
        let (net, seed) = (&Net::open(&a[1]), a[2].parse::<u64>().unwrap());
        std::thread::scope(|s| for k in 0..4 {
            s.spawn(move || arena::duel_ends(net, (seed << 8 | k).wrapping_mul(0xd1342543de82ef95), |t, d| println!("{k},{t},{}", d.iter().map(|x| format!("{}", (x * 1e4).round() / 1e4)).collect::<Vec<_>>().join(","))));
        });
        return;
    }
    if a[0] == "tune" {
        return tune(&a[1], list(&a[2]), a[3].parse().unwrap(), n(4, 4000), &set);
    }
    let (at, a) = if a[0] == "at" { (list(&a[2]), [&a[1..2], &a[3..]].concat()) } else { (vec![], a.clone()) };
    set(&at);
    let n = |i: usize, d: u64| a.get(i).map_or(d, |x| x.parse().unwrap());
    let (locks, seed) = (n(1, 20000), n(2, 1));
    let who: Vec<(&str, Net)> = match a[0].strip_prefix("net:") {
        Some(x) => vec![("network", Net::open(x))],
        None => arena::ALL.iter().filter(|x| a[0] == "all" || a[0] == x.0).map(|x| (x.0, Net::ruled(x.1))).collect(),
    };
    assert!(!who.is_empty(), "no formula called {}", a[0]);
    for (name, net) in &who {
        let clock = std::time::Instant::now();
        // Eight stretches: their spread gives the error.
        let r: Vec<(f64, u64)> = std::thread::scope(|s| {
            let hs: Vec<_> = (0..4u64).map(|k| s.spawn(move || {
                [0, 1].map(|j| {
                    let t = measure(net, (seed << 32 | k << 1 | j).wrapping_mul(0xd1342543de82ef95), locks / 2, 16, 0, 0.53);
                    (100. * t.locks as f64 / t.digs.max(1) as f64, t.resets)
                })
            })).collect();
            hs.into_iter().flat_map(|h| h.join().unwrap()).collect()
        });
        let m = r.iter().map(|x| x.0).sum::<f64>() / 8.;
        let e = (r.iter().map(|x| (x.0 - m).powi(2)).sum::<f64>() / 56.).sqrt();
        println!("{name:16} {m:8.2} +- {e:.2} pieces per 100 rows, boxed in {} times, {:.2} ms a lock", r.iter().map(|x| x.1).sum::<u64>(), clock.elapsed().as_secs_f64() * 1000. / (locks as f64))
    }
}
