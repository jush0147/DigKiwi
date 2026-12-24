//! limit NET search WIDTH FAN FEE_PIECE FEE_GARBAGE TRUST JUDGE < seeds
//! limit NET gauge JUDGE.. < seeds
//! limit NET doubts LOCKS WIDTH CHANCE NET=JUDGE.. < seeds
//! With WIDTH 0 the last judge plays.
//! limit NET shift BOARDS WIDTH EYE [PUPIL] < seeds
//! limit NET teach BASE OUT BOARDS EYE REVEALS LAMBDA < seeds (OUT and OUT.aim as train.py reads
//! them, BOARDS for each seed, one thread each. What the second part should say on top of BASE.)
//! limit NET says LOG   (writes LOG.says, the value of every board)
//! limit NET ask LOG QUESTIONS PIECES WIDTH   (writes LOG.PIECES: the best plan with that many pieces known, four threads)
//! limit NET chain LOG   (writes LOG.chain: four likely locks from every board)
//! limit NET bring LOG QUESTIONS PIECES   (writes LOG.bring: the pieces and nine holes of ask)
//! limit NET noise BOARDS FUTURES LOCKS WIDTH CANDIDATES < seeds
//! Error of the board value after looking 0, 2 and 4 pieces past the Next-5: two independent
//! readings each, with later contradictions in full and at 0.7 per reveal.
//! A judge is EYE:DEEP:WORLDS:AHEAD:THIN[:SOFT_PLANS:SOFT_FIRST:CAP]. Gauge prints seed,locks and both kinds of luck per
//! judge for a game of V2 Wide.
//! seed,locks,fair,boards,cpu seconds. Offline only: it reads the future of the game.
//! TRACE=1 also prints the rows charged up to each lock, on stderr.
//! Every path is played again in the real game, input by input.
use block_stacker::{Config, Ruleset, Stacker};
use blockfish::{
    ai::exit::{
        limit::{doubts, noise, search, ask, bring, chain, says, shift, teach, Found, Gauge, Knobs, Tape},
        Net, Rec,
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
    Knobs { width: 0, fan: 0, eye: v[0], deep: v[1], worlds: v[2], ahead: v[3], thin: v[4], fee: [1.; 2], trust: 1., pace: 0.535, end: 0., soft: [v[5] as f32 / 100., v[6] as f32 / 100.], cap: v[7] as f32 / 100., fine: 1, guess: 0, stop: false }
}
fn main() {
    let a: Vec<String> = std::env::args().skip(1).collect();
    let net = Net::open(&a[0]);
    let mut engine = Engine::new(Strategy::WideV2).unwrap();
    let seeds = std::io::stdin().lock().lines().map(|x| x.unwrap().trim().parse::<u64>().unwrap());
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
        let pupil = a.get(5).map(|x| Net::open(x));
        for seed in seeds {
            for row in shift(&net, pupil.as_ref(), seed, n(2), &[0, 2, 4], n(3), n(4), &[1., 0.7]) {
                println!("{}", row.iter().flatten().map(|x| format!("{:.4}", x)).collect::<Vec<_>>().join(","))
            }
        }
        return;
    }
    if ["says", "ask", "chain", "bring"].contains(&a[1].as_str()) {
        let v = std::fs::read(&a[2]).unwrap();
        let mut log: Vec<Rec> = Vec::with_capacity(v.len() / 16);
        unsafe {
            std::ptr::copy_nonoverlapping(v.as_ptr(), log.as_mut_ptr() as *mut u8, v.len() / 16 * 16);
            log.set_len(v.len() / 16)
        }
        if a[1] == "bring" {
            std::fs::write(format!("{}.bring", a[2]), bring(&log, a[3].parse().unwrap(), a[4].parse().unwrap())).unwrap();
            return;
        }
        if a[1] == "chain" {
            let (size, net) = ((log.len() + 3) / 4, &net);
            let all: Vec<_> = std::thread::scope(|s| {
                let hs: Vec<_> = log.chunks(size).enumerate().map(|(k, x)| s.spawn(move || chain(net, x, k * size))).collect();
                hs.into_iter().flat_map(|h| h.join().unwrap()).collect()
            });
            let mut out = Vec::with_capacity(all.len() * 24);
            for (act, v, r) in &all {
                out.extend(act.to_le_bytes());
                out.extend(v.to_le_bytes());
                out.extend(unsafe { std::slice::from_raw_parts(r as *const Rec as *const u8, 16) });
            }
            std::fs::write(format!("{}.chain", a[2]), out).unwrap();
            return;
        }
        if a[1] == "ask" {
            let n = |i: usize| a[i].parse::<usize>().unwrap();
            let (questions, pieces, width, size, net) = (n(3), n(4), n(5), (log.len() + 3) / 4, &net);
            let all: Vec<f32> = std::thread::scope(|s| {
                let hs: Vec<_> = log.chunks(size).enumerate().map(|(k, x)| s.spawn(move || ask(net, x, k * size, questions, pieces, width))).collect();
                hs.into_iter().flat_map(|h| h.join().unwrap()).collect()
            });
            std::fs::write(format!("{}.{pieces}", a[2]), all.iter().flat_map(|x| x.to_le_bytes()).collect::<Vec<_>>()).unwrap();
            return;
        }
        std::fs::write(format!("{}.says", a[2]), says(&net, &log).iter().flat_map(|x| x.to_le_bytes()).collect::<Vec<_>>()).unwrap();
        return;
    }
    if a[1] == "teach" {
        let n = |i: usize| a[i].parse::<usize>().unwrap();
        let base = Net::open(&a[2]);
        let (net, base) = (&net, &base);
        let (boards, eye, reveals, lambda) = (n(4), n(5), n(6), a[7].parse().unwrap());
        let seeds: Vec<u64> = seeds.collect();
        let all: Vec<_> = std::thread::scope(|s| {
            let hs: Vec<_> = seeds.iter().map(|&seed| s.spawn(move || teach(net, base, seed, boards, 4, eye, reveals, lambda))).collect();
            hs.into_iter().map(|h| h.join().unwrap()).collect::<Vec<_>>().concat()
        });
        let (recs, aim): (Vec<_>, Vec<f32>) = all.into_iter().unzip();
        std::fs::write(&a[3], unsafe { std::slice::from_raw_parts(recs.as_ptr() as *const u8, std::mem::size_of_val(&recs[..])) }).unwrap();
        std::fs::write(format!("{}.aim", a[3]), aim.iter().flat_map(|x| x.to_le_bytes()).collect::<Vec<_>>()).unwrap();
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
                if std::env::var("TRACE").is_ok() {
                    eprintln!("{}", x.paid.iter().map(|x| format!("{:.3}", x)).collect::<Vec<_>>().join(","))
                }
            }
            None => println!("{},999,999,0,{:.1}", seed, t.elapsed().as_secs_f64()),
        }
    }
}
