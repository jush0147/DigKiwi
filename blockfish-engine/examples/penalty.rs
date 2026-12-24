//! Tunes the lookup values of flux.txt so that the penalized game gets dearer.
//! penalty NET train OUT WIDTH STEPS SIZE THREADS < seeds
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
        x => panic!("no mode {x}"),
    }
}
