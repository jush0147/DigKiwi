//! Tunes the lookup values of flux.txt so that the penalized game gets dearer.
//! penalty NET train OUT WIDTH STEPS SIZE THREADS < seeds
//! penalty NET bundle OUT START.txt WIDTH STEPS RADIUS THREADS < seeds
//!   Keeps every path found. Each step moves the table, at most RADIUS away from the best one so far,
//!   to lift the cheapest kept path of every seed, by their slopes, and then searches again.
//! penalty NET score WIDTH JUDGE PAY.txt RANK.txt [ALSO.txt ..] < seeds
//!   seed,locks,fair, then the same path under the prices of every ALSO, boards, cpu seconds
//! penalty NET check JUDGE TABLE.txt < seeds      largest bias of one reveal, slope against differences
//! Offline only: it reads the future of the game. Every scored path is played again in the real game.
use block_stacker::{Config, Ruleset, Stacker};
use blockfish::{
    ai::exit::{
        limit::{search_with, Eye, Found, Knobs, Table, Tape, ENTRIES},
        Net,
    },
    decision::{Decision, Engine, Observation, Strategy},
    Input, StackerExt,
};
use std::{convert::TryInto, io::BufRead, rc::Rc};

fn tape(seed: u64) -> Tape {
    let st = Stacker::new(Rc::new(Ruleset::jstris_180()), Config::jstris_100l(Some(seed)));
    let mut rows = [0u16; 20];
    for ((i, j), _) in st.matrix() {
        rows[i as usize] |= 1 << j;
    }
    let mut holes: Vec<u64> = (0..9).map(|d| 1023 & !(rows[8 - d] as u64)).collect();
    holes.extend(st.peek_future_holes(91).iter().map(|&c| 1u64 << c));
    let id = |c: char| "IOTSZJL".find(c).unwrap() as u8;
    Tape { pieces: st.peek_future_pieces(420).iter().map(|p| id(*p)).collect(), holes }
}
/// Panics unless the path clears all 100 rows with exactly this many locks.
fn replay(seed: u64, x: &Found, engine: &mut Engine) {
    let mut st = Stacker::new(Rc::new(Ruleset::jstris_180()), Config::jstris_100l(Some(seed)));
    let mut dug = 0;
    for i in 0..x.locks {
        assert!(dug < 100 && !st.is_top_out(), "{seed} lock {i}");
        let o = observe(&st, dug, i);
        let Some(Decision::Play { inputs: mut keys, .. }) = x.inputs(i, engine, &o) else { panic!("{seed} lock {i} cannot be entered") };
        assert_eq!(keys.pop(), Some(Input::HD));
        st.run(keys);
        dug += st.hard_drop().1 as u16;
    }
    assert_eq!(dug, 100, "{seed}");
}
fn observe(st: &Stacker, dug: u16, locked: usize) -> Observation {
    let mut rows = [0u16; 20];
    for ((i, j), _) in st.matrix() {
        rows[i as usize] |= 1 << j;
    }
    Observation {
        current: st.current_piece_type().unwrap(),
        next: st.next().try_into().unwrap(),
        hold: st.held(),
        garbage_rows: st.garbage_rows() as u16,
        remaining: 100 - dug,
        locked: locked as u16,
        rows,
    }
}
fn judge(x: &str, width: usize) -> Knobs {
    let v: Vec<usize> = x.split(':').map(|x| x.parse().unwrap()).chain([0; 3]).collect();
    Knobs { width, fan: 3, eye: v[0], deep: v[1], worlds: v[2], ahead: v[3], thin: v[4], fee: [1.; 2], trust: 1., pace: 0.535, end: 0., soft: [v[5] as f32 / 100., v[6] as f32 / 100.], cap: v[7] as f32 / 100. }
}
fn read(path: &str) -> Table {
    let s = std::fs::read_to_string(path).unwrap();
    let mut t = [0i16; ENTRIES];
    let v: Vec<i16> = s.split_whitespace().map(|x| x.parse().unwrap()).collect();
    assert_eq!(v.len(), ENTRIES);
    t.copy_from_slice(&v);
    t
}
fn round(t: &[f64]) -> Table {
    std::array::from_fn(|i| t[i].round().max(-32000.).min(32000.) as i16)
}
fn write(path: &str, t: &Table) {
    let s: Vec<String> = t.chunks(16).map(|x| x.iter().map(|x| x.to_string()).collect::<Vec<_>>().join(" ")).collect();
    std::fs::write(path, s.join("\n") + "\n").unwrap()
}
fn main() {
    let a: Vec<String> = std::env::args().skip(1).collect();
    let net = Net::open(&a[0]);
    let seeds: Vec<u64> = std::io::stdin().lock().lines().map(|x| x.unwrap().trim().parse().unwrap()).collect();
    let mut engine = Engine::new(Strategy::WideV2).unwrap();
    match &a[1][..] {
        "score" => {
            let k = judge(&a[3], a[2].parse().unwrap());
            let (pay, rank) = (read(&a[4]), read(&a[5]));
            let mut eye = Eye::with(k.eye, &pay);
            let mut other = if pay != rank { Some(Eye::with(k.eye, &rank)) } else { None };
            let mut also: Vec<Eye> = a[6..].iter().map(|x| Eye::with(k.eye, &read(x))).collect();
            for seed in seeds {
                let now = std::time::Instant::now();
                let t = tape(seed);
                let Some(x) = search_with(&net, &t, &k, &mut eye, other.as_mut()) else { println!("{seed},999,999"); continue };
                replay(seed, &x, &mut engine);
                let more: String = also.iter_mut().map(|e| format!(",{:.3}", e.fair(&net, &k, &t, &x))).collect();
                println!("{},{},{:.3}{},{},{:.1}", seed, x.locks, x.fair, more, x.boards, now.elapsed().as_secs_f64())
            }
        }
        "check" => {
            let k = judge(&a[2], 20);
            let table = read(&a[3]);
            for seed in seeds {
                let t = tape(seed);
                let mut eye = Eye::with(k.eye, &table);
                let x = search_with(&net, &t, &k, &mut eye, None).unwrap();
                replay(seed, &x, &mut engine);
                let mut g = vec![0f64; ENTRIES];
                let s = eye.slope(&net, &k, &t, &x, &mut g);
                println!("{seed}: search {:.4}, price {:.4}, slope {:.4}, largest bias {:.2e}", x.fair, eye.fair(&net, &k, &t, &x), s, eye.bias(&net, &k, &t, &x));
                let mut order: Vec<usize> = (0..ENTRIES).collect();
                order.sort_by(|&i, &j| g[j].abs().total_cmp(&g[i].abs()));
                for &i in order[..12].iter().step_by(3) {
                    let mut at = |d: i16| {
                        let mut u = table;
                        u[i] += d;
                        eye.set(&u);
                        eye.fair(&net, &k, &t, &x) as f64
                    };
                    println!("  entry {i}: slope {:+.5}, differences {:+.5} at 2, {:+.5} at 8", g[i], (at(2) - at(-2)) / 4., (at(8) - at(-8)) / 16.)
                }
            }
        }
        "train" => {
            let f = |i: usize| a[i].parse::<f64>().unwrap();
            let (out, steps, size, threads) = (&a[2], f(4) as usize, f(5), f(6) as usize);
            let k = judge("16:9:0:0:0:0:0:30", f(3) as usize);
            let start: Vec<f64> = Eye::new(1).table().iter().map(|&x| x as f64).collect();
            let table = std::sync::RwLock::new(round(&start));
            let tapes: Vec<Tape> = seeds.iter().map(|&s| tape(s)).collect();
            let (gate, results) = (std::sync::Barrier::new(threads + 1), std::sync::Mutex::new(vec![]));
            std::thread::scope(|sc| {
                for n in 0..threads {
                    let (net, table, tapes, gate, results) = (&net, &table, &tapes, &gate, &results);
                    sc.spawn(move || {
                        let mut eye = Eye::new(k.eye);
                        for _ in 0..=steps {
                            gate.wait();
                            eye.set(&table.read().unwrap());
                            for i in (n..tapes.len()).step_by(threads) {
                                let x = search_with(net, &tapes[i], &k, &mut eye, None).unwrap();
                                let mut g = vec![0f64; ENTRIES];
                                eye.slope(net, &k, &tapes[i], &x, &mut g);
                                results.lock().unwrap().push((i, x.locks, x.fair, g))
                            }
                            gate.wait();
                        }
                    });
                }
                let mut now = start.clone();
                let mut mean = vec![0f64; ENTRIES];
                let mut squares = vec![0f64; ENTRIES];
                for step in 0..=steps {
                    let clock = std::time::Instant::now();
                    gate.wait();
                    gate.wait();
                    let mut r = std::mem::take(&mut *results.lock().unwrap());
                    r.sort_by_key(|x| x.0);
                    let fair = r.iter().map(|x| x.2 as f64).sum::<f64>() / r.len() as f64;
                    let g: Vec<f64> = (0..ENTRIES).map(|i| r.iter().map(|x| x.3[i]).sum::<f64>() / r.len() as f64).collect();
                    let norm = g.iter().map(|x| x * x).sum::<f64>().sqrt();
                    let far = now.iter().zip(&start).map(|(x, y)| (x - y).powi(2)).sum::<f64>().sqrt();
                    let each: Vec<String> = r.iter().map(|x| format!("{:.2}", x.2)).collect();
                    println!("{step},{fair:.3},{norm:.5},{far:.0},{:.0},{}", clock.elapsed().as_secs_f64(), each.join(","));
                    write(&format!("{out}-{step}.txt"), &round(&now));
                    if step == steps {
                        break;
                    }
                    // Every entry has its own step size, in thousandths of a row, that shrinks with use.
                    for i in 0..ENTRIES {
                        squares[i] += g[i] * g[i];
                        if squares[i] > 0. {
                            // A negative size takes plain steps of that length instead.
                            now[i] += if size > 0. { size * g[i] / (squares[i].sqrt() + 1e-3) } else { -size * g[i] / norm / ((step + 1) as f64).sqrt() }
                        }
                    }
                    if step >= steps / 2 {
                        let n = (step - steps / 2 + 1) as f64;
                        mean.iter_mut().zip(&now).for_each(|(m, x)| *m += (x - *m) / n);
                        write(&format!("{out}-mean.txt"), &round(&mean))
                    }
                    *table.write().unwrap() = round(&now)
                }
            });
        }
        "bundle" => {
            let f = |i: usize| a[i].parse::<f64>().unwrap();
            let (out, steps, mut radius, threads) = (&a[2], f(5) as usize, f(6), f(7) as usize);
            let k = judge("16:9:0:0:0:0:0:30", f(4) as usize);
            let first: Vec<f64> = read(&a[3]).iter().map(|&x| x as f64).collect();
            let tapes: Vec<Tape> = seeds.iter().map(|&s| tape(s)).collect();
            let table = std::sync::RwLock::new(round(&first));
            let best = std::sync::RwLock::new(round(&first));
            // For every seed: its paths, their pieces and slopes under the table in use, and their
            // pieces under the best table so far and under the first one.
            type Cut = (Found, f64, Vec<f64>, [f64; 2]);
            let pool: Vec<std::sync::Mutex<(f32, Vec<Cut>)>> = seeds.iter().map(|_| std::sync::Mutex::new((0., vec![]))).collect();
            let gate = std::sync::Barrier::new(threads + 1);
            std::thread::scope(|sc| {
                for n in 0..threads {
                    let (net, table, tapes, gate, pool, best) = (&net, &table, &tapes, &gate, &pool, &best);
                    let start = round(&first);
                    sc.spawn(move || {
                        let mut eye = Eye::new(k.eye);
                        for _ in 0..=steps {
                            gate.wait();
                            eye.set(&table.read().unwrap());
                            for i in (n..tapes.len()).step_by(threads) {
                                let x = search_with(net, &tapes[i], &k, &mut eye, None).unwrap();
                                let mut p = pool[i].lock().unwrap();
                                p.0 = x.fair;
                                p.1.push((x, 0., vec![], [0.; 2]));
                                for c in &mut p.1 {
                                    c.2 = vec![0.; ENTRIES];
                                    c.1 = eye.slope(net, &k, &tapes[i], &c.0, &mut c.2) as f64
                                }
                                for (j, other) in [*best.read().unwrap(), start].iter().enumerate() {
                                    eye.set(other);
                                    for c in &mut p.1 {
                                        c.3[j] = eye.fair(net, &k, &tapes[i], &c.0) as f64
                                    }
                                }
                                eye.set(&table.read().unwrap());
                                // Paths far above the cheapest rarely matter again.
                                p.1.sort_by(|a, b| a.1.min(a.3[0]).min(a.3[1]).total_cmp(&b.1.min(b.3[0]).min(b.3[1])));
                                p.1.truncate(40)
                            }
                            gate.wait();
                        }
                    });
                }
                let mut now = first.clone();
                // The best table so far, its value, and its cuts.
                let mut center: (Vec<f64>, f64) = (first.clone(), 0.);
                let mut hope = 0.;
                for step in 0..=steps {
                    let clock = std::time::Instant::now();
                    gate.wait();
                    gate.wait();
                    let mut cuts: Vec<Vec<(f64, Vec<f64>)>> = vec![];
                    let mut found = 0.;
                    let mut base = [0f64; 2];
                    for p in &pool {
                        let p = p.lock().unwrap();
                        for j in 0..2 {
                            base[j] += p.1.iter().map(|c| c.3[j]).fold(f64::MAX, f64::min) / pool.len() as f64
                        }
                        found += p.0 as f64 / pool.len() as f64;
                        cuts.push(p.1.iter().map(|c| (c.1, c.2.clone())).collect())
                    }
                    let low = |x: &Vec<(f64, Vec<f64>)>| x.iter().map(|c| c.0).fold(f64::MAX, f64::min);
                    let value = cuts.iter().map(low).sum::<f64>() / cuts.len() as f64;
                    // The same paths for both tables: a longer list makes any table look cheaper.
                    center.1 = base[0];
                    let better = step > 0 && value > center.1 + 0.1 * (hope - center.1).max(0.);
                    if better {
                        center = (now.clone(), value);
                        radius *= 1.2;
                        *best.write().unwrap() = round(&now);
                    } else if step > 0 {
                        radius *= 0.8
                    }
                    let far = now.iter().zip(&first).map(|(x, y)| (x - y).powi(2)).sum::<f64>().sqrt();
                    let each: Vec<String> = cuts.iter().map(|c| format!("{:.2}", low(c))).collect();
                    println!("{step},{value:.3},best before {:.3},first {:.3},search {found:.3},hoped {hope:.3},{},radius {radius:.0},far {far:.0},{:.0}s,{}", base[0], base[1], if better { "kept" } else { "back" }, clock.elapsed().as_secs_f64(), each.join(","));
                    if better || step == 0 {
                        write(&format!("{out}.txt"), &round(&now))
                    }
                    if step == steps {
                        break;
                    }
                    // Slopes are taken at `now`; the move stays near the center.
                    let mut to = center.0.clone();
                    for i in 0..600 {
                        let heat = 0.5 * (0.02f64 / 0.5).powf(i as f64 / 599.);
                        let mut g = vec![0f64; ENTRIES];
                        for c in &cuts {
                            let v: Vec<f64> = c.iter().map(|(v, s)| v + s.iter().zip(&to).zip(&now).map(|((s, x), y)| s * (x - y)).sum::<f64>()).collect();
                            let m = v.iter().copied().fold(f64::MAX, f64::min);
                            let w: Vec<f64> = v.iter().map(|x| ((m - x) / heat).exp()).collect();
                            let sum: f64 = w.iter().sum();
                            for (w, (_, s)) in w.iter().zip(c) {
                                g.iter_mut().zip(s).for_each(|(g, s)| *g += w / sum * s / cuts.len() as f64)
                            }
                        }
                        let norm = g.iter().map(|x| x * x).sum::<f64>().sqrt().max(1e-9);
                        let go = radius * 0.2 / (1. + i as f64 / 30.);
                        to.iter_mut().zip(&g).for_each(|(x, g)| *x += go * g / norm);
                        let off = to.iter().zip(&center.0).map(|(x, y)| (x - y).powi(2)).sum::<f64>().sqrt();
                        if off > radius {
                            to.iter_mut().zip(&center.0).for_each(|(x, y)| *x = y + (*x - y) * radius / off)
                        }
                    }
                    hope = cuts.iter().map(|c| c.iter().map(|(v, s)| v + s.iter().zip(&to).zip(&now).map(|((s, x), y)| s * (x - y)).sum::<f64>()).fold(f64::MAX, f64::min)).sum::<f64>() / cuts.len() as f64;
                    now = to;
                    *table.write().unwrap() = round(&now)
                }
            });
        }
        x => panic!("no mode {x}"),
    }
}
