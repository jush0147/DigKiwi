//! slow_time NET SEED SECONDS THREADS..     How long the slow player (`Slowly`) thinks on this computer: for every number of THREADS, V2 Wide 48 Net's own time a lock,
//! then the plays a second, on boards of one real 100L game, for SECONDS each. Offline; it plays V2 Wide 48 Net's locks, so that every row sees the same boards.
use blockfish::{
    ai::{exit::{limit::{Slowly, Spend}, Net}, Quick},
    decision::{Decision, Observation},
    Input, StackerExt,
};
use block_stacker::{Config, Ruleset, Stacker};
use std::{convert::TryInto, rc::Rc, sync::Arc, time::Instant};

fn observe(st: &Stacker, dug: u16, locked: u16) -> Observation {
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
        locked,
        rows,
    }
}
fn main() {
    let a: Vec<String> = std::env::args().skip(1).collect();
    let quick = Quick::new(&a[0]).expect("not the shipped networks");
    let net = Arc::new(Net::open(&a[0]).hurry(&quick));
    let (seed, seconds): (u64, f64) = (a[1].parse().unwrap(), a[2].parse().unwrap());
    println!("threads  locks  V2 Wide ms  tried ms: middle  one in ten  longest  plays a tried lock  plays in 3.5 s");
    for threads in a[3..].iter().map(|x| x.parse::<usize>().unwrap()) {
        let spend = Spend { most: 36, step: 4, cap: 80, least: 1e-6, ms: 0, threads, until: 18 };
        let (mut plain, mut slow) = (Slowly::new(&net, &quick, Spend { until: 999, threads: 1, ..spend }), Slowly::new(&net, &quick, spend));
        let mut st = Stacker::new(Rc::new(Ruleset::jstris_180()), Config::jstris_100l(Some(seed)));
        let (mut dug, mut locks, begin) = (0u16, 0u16, Instant::now());
        let (mut own, mut tried) = (vec![], vec![]);
        while dug < 80 && begin.elapsed().as_secs_f64() < seconds {
            let o = observe(&st, dug, locks);
            let t = Instant::now();
            let d = plain.decide(&net, &o).unwrap();
            let first = t.elapsed().as_secs_f64();
            own.push(1000. * first);
            let (before, t) = (slow.count, Instant::now());
            slow.decide(&net, &o).unwrap();
            if slow.count[2] > before[2] {
                tried.push((1000. * t.elapsed().as_secs_f64(), 1000. * first, slow.count[0] - before[0]))
            }
            let Decision::Play { mut inputs, .. } = d else { break };
            assert_eq!(inputs.pop(), Some(Input::HD));
            st.run(inputs);
            dug += st.hard_drop().1 as u16;
            locks += 1
        }
        own.sort_by(f64::total_cmp);
        let mut ms: Vec<f64> = tried.iter().map(|x| x.0).collect();
        ms.sort_by(f64::total_cmp);
        let plays: u64 = tried.iter().map(|x| x.2).sum();
        let play = tried.iter().map(|x| x.0 - x.1).sum::<f64>() / plays as f64;
        let mean = own.iter().sum::<f64>() / own.len() as f64;
        println!("{threads:>7}  {:>5}  {:>10.0}  {:>16.0}  {:>10.0}  {:>7.0}  {:>18.1}  {:>14.0}", own.len(), own[own.len() / 2], ms[ms.len() / 2], ms[ms.len() * 9 / 10], ms[ms.len() - 1], plays as f64 / tried.len() as f64, (3500. - mean) / play)
    }
}
