//! limit NET search WIDTH FAN FEE_PIECE FEE_GARBAGE TRUST JUDGE < seeds
//! limit CAPS atlas N THREADS LIMIT REPLAYS < seeds
//!   The fewest locks of a game known in full, among those that stay on the first N boards of CAPS.
//!   Exact, no beam. The first REPLAYS seeds are played again in the real game.
//! limit NET crossed WIDTH FAN < lines of PIECES_SEED HOLES_SEED
//! limit NET glimpse AHEAD DEEP JUDGE [NEST] < seeds
//!   A player that knows its next AHEAD pieces and DEEP rows, and plans afresh at every lock. 6 and 0 are public.
//! limit NET regions JUDGE AHEAD BOARDS LOCKS < seeds
//!   Seed, pieces known to who walked there, board, cost said and cost paid after everything hidden is dealt anew.
//! limit NET lucky WIDTH:CHANCE THETA COPIES:EVERY:TRUST_PERCENT SKIP:LOCKS < seeds
//! limit NET slips WIDTH:CHANCE[:WIDTH:CHANCE of who walks] BOARDS BLOCKS:FUTURES:LOCKS FAN:GAP < seeds
//! limit NET missed WIDTH:CHANCE BOARDS GAP TRIES:KEEP[:TRIES:KEEP].. GATE:FUTURES:LOCKS < seeds
//!   What an endless player loses by its next lock, played on by itself. Seed, board, first lock, cost said
//!   beyond its choice, then per block the rows gained after half of LOCKS and after all of them.
//! limit NET gauge JUDGE.. < seeds
//! limit NET doubts LOCKS WIDTH CHANCE NET=JUDGE.. < seeds
//! With WIDTH 0 the last judge plays.
//! limit NET shift BOARDS WIDTH EYE < seeds
//! limit NET noise BOARDS FUTURES LOCKS WIDTH CANDIDATES < seeds
//! Error of the board value after looking 0, 2 and 4 pieces past the Next-5: two independent
//! readings each, with later contradictions in full and at 0.7 per reveal.
//! A judge is EYE:DEEP:WORLDS:AHEAD:THIN[:SOFT_PLANS:SOFT_FIRST:CAP]. Gauge prints seed,locks and both kinds of luck per
//! judge for a game of V2 Wide.
//! seed,locks,fair,boards,cpu seconds. Offline only: it reads the future of the game.
//! BOARDS=1 also prints the board above the garbage after every lock, on stderr.
//! TRACE=1 also prints the rows charged up to each lock, on stderr.
//! Every path is played again in the real game, input by input.
use block_stacker::{Config, Ruleset, Stacker};
use blockfish::{
    ai::exit::{
        limit::{doubts, glimpse, lucky, missed, noise, regions, search, slips, shift, Found, Gauge, Knobs, Tape},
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
fn judge(x: &str) -> Knobs {
    // The last three, in hundredths of a row, are optional.
    let v: Vec<usize> = x.split(':').map(|x| x.parse().unwrap()).chain([0; 3]).collect();
    Knobs { width: 0, fan: 0, eye: v[0], deep: v[1], worlds: v[2], ahead: v[3], thin: v[4], fee: [1.; 2], trust: 1., pace: 0.535, end: 0., soft: [v[5] as f32 / 100., v[6] as f32 / 100.], cap: v[7] as f32 / 100. }
}
fn known(a: &[String]) {
    use blockfish::ai::exit::atlas::{fewest, fewest_game, Atlas, Moves};
    let n = |i: usize| a[i].parse::<usize>().unwrap();
    let start = std::time::Instant::now();
    let v = std::fs::read(&a[0]).unwrap();
    let caps = (0..n(2).min(v.len() / 12)).map(|i| u64::from_le_bytes(v[8 * i..][..8].try_into().unwrap())).collect();
    let at = Atlas::new(caps);
    let m = Moves::new(&at, None);
    eprintln!("{} boards, {:?} locks, {:.0}s", at.caps.len(), m.len(), start.elapsed().as_secs_f64());
    let seeds: Vec<u64> = std::io::stdin().lock().lines().map(|x| x.unwrap().trim().parse().unwrap()).collect();
    let mut engine = Engine::new(Strategy::WideV2).unwrap();
    for &seed in &seeds[..n(5).min(seeds.len())] {
        let x = fewest_game(&at, &m, &tape(seed), n(4)).unwrap();
        replay(seed, &x, &mut engine);
        eprintln!("{} replayed with {} locks, {:.0}s", seed, x.locks, start.elapsed().as_secs_f64())
    }
    let next = std::sync::atomic::AtomicUsize::new(0);
    println!("seed,locks");
    std::thread::scope(|s| {
        for _ in 0..n(3) {
            s.spawn(|| loop {
                let i = next.fetch_add(1, std::sync::atomic::Ordering::Relaxed);
                let Some(&seed) = seeds.get(i) else { break };
                println!("{},{}", seed, fewest(&at, &m, &tape(seed), n(4)).unwrap_or(0))
            });
        }
    });
    eprintln!("{:.0}s", start.elapsed().as_secs_f64())
}
fn main() {
    let a: Vec<String> = std::env::args().skip(1).collect();
    if a[1] == "atlas" {
        return known(&a);
    }
    let net = Net::open(&a[0]);
    let mut engine = Engine::new(Strategy::WideV2).unwrap();
    if a[1] == "crossed" {
        // Pieces of one seed, holes of another. Not a real game, so nothing to play again.
        let k = Knobs { width: a[2].parse().unwrap(), fan: a[3].parse().unwrap(), fee: [0.; 2], trust: 1., ..judge("0:0:0:0:0") };
        for l in std::io::stdin().lock().lines() {
            let v: Vec<u64> = l.unwrap().split_whitespace().map(|x| x.parse().unwrap()).collect();
            let t = Tape { pieces: tape(v[0]).pieces, holes: tape(v[1]).holes };
            // HOLES=1 also prints the hole columns, first to last.
            let holes = if std::env::var("HOLES").is_ok() { t.holes.iter().fold(",".to_string(), |s, h| s + &h.trailing_zeros().to_string()) } else { String::new() };
            println!("{},{},{}{}", v[0], v[1], search(&net, &t, &k).map_or(999, |x| x.locks), holes)
        }
        return;
    }
    let seeds = std::io::stdin().lock().lines().map(|x| x.unwrap().trim().parse::<u64>().unwrap());
    if a[1] == "glimpse" {
        let v: Vec<usize> = a[2..4].iter().map(|x| x.parse().unwrap()).collect();
        let k = judge(&a[4]);
        for seed in seeds {
            let clock = std::time::Instant::now();
            let x = glimpse(&net, &tape(seed), v[0], v[1], &k, a.get(5).map_or(0, |x| x.parse().unwrap()));
            if let Some(x) = &x {
                replay(seed, x, &mut engine)
            }
            println!("{},{},{:.1}", seed, x.map_or(999, |x| x.locks), clock.elapsed().as_secs_f64())
        }
        return;
    }
    if a[1] == "regions" {
        let v: Vec<usize> = a[3..6].iter().map(|x| x.parse().unwrap()).collect();
        for seed in seeds {
            regions(&net, &judge(&a[2]), seed, v[0], v[1], v[2], |sight, cap, h, said, cost| println!("{seed},{sight},{cap},{},{},{},{},{said:.4},{cost:.4}", h[0], h[1], h[2], h[3]))
        }
        return;
    }
    if a[1] == "lucky" {
        let f = |i: usize| -> Vec<usize> { a[i].split(':').map(|x| x.parse().unwrap()).collect() };
        let (w, n, t) = (f(2), f(4), f(5));
        for seed in seeds {
            let x = lucky(&net, seed, (w[0], w[1]), a[3].parse().unwrap(), (n[0], n[1], n[2] as f64 / 100.), (t[0], t[1]));
            println!("{},{},{},{seed},{:.6},{:.6},{:.4},{}", a[2], a[3], a[4], x[0], x[1], x[2], x[3])
        }
        return;
    }
    if a[1] == "missed" {
        let f = |i: usize| -> Vec<usize> { a[i].split(':').map(|x| x.parse().unwrap()).collect() };
        let (w, n, last) = (f(2), f(5), f(6));
        let rounds: Vec<(usize, usize)> = n.chunks(2).map(|x| (x[0], x[1])).collect();
        for seed in seeds {
            missed(&net, seed, (w[0], w[1]), a[3].parse().unwrap(), a[4].parse().unwrap(), &rounds, (last[0], last[1], last[2]), |board, all, far, rows| {
                for (i, (said, first, x)) in rows.iter().enumerate() {
                    let part = |k: usize| x.iter().map(|x| format!("{:.3}", x[k])).collect::<Vec<_>>().join(" ");
                    println!("{seed},{board},{all},{far},{i},{said:.4},{first:.4},{},{}", part(0), part(1))
                }
            })
        }
        return;
    }
    if a[1] == "slips" {
        let f = |i: usize| -> Vec<f32> { a[i].split(':').map(|x| x.parse().unwrap()).collect() };
        let (w, r, c) = (f(2), f(4), f(5));
        for seed in seeds {
            slips(&net, seed, (w[0] as usize, w[1] as usize), if w.len() > 2 { (w[2] as usize, w[3] as usize) } else { (0, 0) }, a[3].parse().unwrap(), (r[0] as usize, r[1] as usize, r[2] as usize), (c[0] as usize, c[1]), |board, i, said, got| {
                let x: Vec<String> = got.iter().map(|x| format!("{:.4},{:.4}", x[0], x[1])).collect();
                println!("{seed},{board},{i},{said:.4},{}", x.join(","))
            })
        }
        return;
    }
    if a[1] == "gauge" {
        let mut judges: Vec<Gauge> = a[2..].iter().map(|x| Gauge::new(judge(x))).collect();
        for seed in seeds {
            let t = tape(seed);
            let mut st = Stacker::new(Rc::new(Ruleset::jstris_180()), Config::jstris_100l(Some(seed)));
            let (mut dug, mut locks, mut shown) = (0, 0, 9);
            let mut sum = vec![[0f32; 2]; judges.len()];
            while dug < 100 {
                let Decision::Play { mut inputs, .. } = engine.decide(&observe(&st, dug, locks), None).unwrap() else { break };
                assert_eq!(inputs.pop(), Some(Input::HD));
                st.run(inputs);
                dug += st.hard_drop().1 as u16;
                locks += 1;
                if dug == 100 || st.is_top_out() {
                    break;
                }
                let o = observe(&st, dug, locks);
                for (s, j) in sum.iter_mut().zip(&mut judges) {
                    if let Some(z) = j.read(&net, &t, locks, &o, shown) {
                        s[0] += z[0];
                        s[1] += z[1];
                    }
                }
                shown = dug as usize + o.garbage_rows as usize;
            }
            let v: Vec<_> = sum.iter().flatten().map(|x| format!("{:.3}", x)).collect();
            println!("{},{},{}", seed, if dug == 100 { locks } else { 999 }, v.join(","));
        }
        return;
    }
    if a[1] == "shift" {
        let n = |i: usize| a[i].parse::<usize>().unwrap();
        for seed in seeds {
            for row in shift(&net, seed, n(2), &[0, 2, 4], n(3), n(4), &[1., 0.7]) {
                println!("{}", row.iter().flatten().map(|x| format!("{:.4}", x)).collect::<Vec<_>>().join(","))
            }
        }
        return;
    }
    if a[1] == "noise" {
        let n = |i: usize| a[i].parse::<usize>().unwrap();
        for seed in seeds {
            for row in noise(&net, seed, n(2), n(3), n(4), n(5), n(6)) {
                println!("{}", row.iter().flatten().map(|x| format!("{:.4}", x)).collect::<Vec<_>>().join(","))
            }
        }
        return;
    }
    if a[1] == "doubts" {
        let nets: Vec<(Net, Knobs)> = a[5..].iter().map(|x| x.split_once('=').unwrap()).map(|(n, j)| (Net::open(n), judge(j))).collect();
        let judges: Vec<_> = nets.iter().map(|x| (&x.0, x.1)).collect();
        let n = |i: usize| a[i].parse::<usize>().unwrap();
        for seed in seeds {
            let (rows, dug) = doubts((&net, n(3), n(4)), &judges, seed, n(2));
            eprintln!("{},{},{}", seed, rows.len(), dug);
            for row in rows {
                println!("{}", row.iter().flatten().map(|x| format!("{:.4}", x)).collect::<Vec<_>>().join(","))
            }
        }
        return;
    }
    let f = |i: usize| a[i].parse::<f32>().unwrap();
    let k = Knobs { width: a[2].parse().unwrap(), fan: a[3].parse().unwrap(), fee: [f(4), f(5)], trust: f(6), ..judge(&a[7]) };
    for seed in seeds {
        let t = std::time::Instant::now();
        match search(&net, &tape(seed), &k) {
            Some(x) => {
                let cpu = t.elapsed().as_secs_f64();
                replay(seed, &x, &mut engine);
                println!("{},{},{:.3},{},{:.1}", seed, x.locks, x.fair, x.boards, cpu);
                if std::env::var("BOARDS").is_ok() {
                    eprintln!("{}", x.caps().iter().map(|x| x.to_string()).collect::<Vec<_>>().join(" "))
                }
                if std::env::var("TRACE").is_ok() {
                    eprintln!("{}", x.paid.iter().map(|x| format!("{:.3}", x)).collect::<Vec<_>>().join(","))
                }
            }
            None => println!("{},999,999,0,{:.1}", seed, t.elapsed().as_secs_f64()),
        }
    }
}
