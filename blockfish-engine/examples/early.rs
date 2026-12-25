//! early C FREE CAP THREADS < seeds   100L games of V2 Wide 48 Net that stops sampling early. CAP 0 is the usual player.
//! Prints seed,locks,mean futures above 18 rows,seconds,slowest lock in ms,locks over 250 ms.
//! With MOVES=1 the line ends with the keys of every lock, for the luck judge.
//! With TRACE=1 the usual player plays, and one line per lock shows what both would do:
//! T,seed,lock,remaining,futures,early lock,usual lock
use block_stacker::{Config, Ruleset, Stacker};
use blockfish::{
    decision::{Decision, Engine, Observation, Strategy},
    Input, StackerExt,
};
use std::{convert::TryInto, io::BufRead, rc::Rc};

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
fn player(times: usize, threads: usize) -> Engine {
    let mut e = Engine::new(Strategy::WideV2).unwrap();
    e.learn();
    e.sample(times, threads);
    e
}
fn main() {
    let a: Vec<f64> = std::env::args().skip(1).map(|x| x.parse().unwrap()).collect();
    let (mut early, mut usual) = (player(4, a[3] as usize), player(4, a[3] as usize));
    early.stop_early(Some((a[0], a[1], a[2] as usize)).filter(|x| x.2 > 0));
    let trace = std::env::var("TRACE").is_ok();
    for seed in std::io::stdin().lock().lines() {
        let seed: u64 = seed.unwrap().trim().parse().unwrap();
        let mut st = Stacker::new(Rc::new(Ruleset::jstris_180()), Config::jstris_100l(Some(seed)));
        let (mut dug, mut locks, mut used, mut asked, mut time) = (0, 0, 0, 0, vec![]);
        let mut moves = String::new();
        while dug < 100 && !st.is_top_out() {
            let o = observe(&st, dug, locks);
            let clock = std::time::Instant::now();
            let mut play = early.decide(&o, None).unwrap();
            time.push(clock.elapsed().as_secs_f64());
            if o.remaining > 18 {
                used += early.used();
                asked += 1
            }
            if trace {
                let show = |x: &Decision| match x {
                    Decision::Play { piece, row, column, .. } => format!("{piece}{row}/{column}"),
                    _ => "none".into(),
                };
                let other = usual.decide(&o, None).unwrap();
                println!("T,{seed},{locks},{},{},{},{}", o.remaining, early.used(), show(&play), show(&other));
                play = other
            }
            let Decision::Play { inputs, .. } = play else { break };
            let mut keys = inputs;
            assert_eq!(keys.pop(), Some(Input::HD));
            moves += &format!(" {}", keys.iter().map(|k| format!("{k:?}")).collect::<Vec<_>>().join("."));
            st.run(keys);
            dug += st.hard_drop().1 as u16;
            locks += 1;
        }
        println!(
            "{seed},{},{:.2},{:.1},{:.0},{}{}",
            if dug >= 100 { locks } else { 999 },
            used as f64 / asked as f64,
            time.iter().sum::<f64>(),
            time.iter().fold(0., |a: f64, &b| a.max(b)) * 1e3,
            time.iter().filter(|&&x| x > 0.25).count(),
            if std::env::var("MOVES").is_ok() { format!("|{moves}") } else { String::new() }
        );
    }
}
