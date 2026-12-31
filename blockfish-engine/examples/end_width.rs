//! end_width FROM FUTURES THREADS WIDTH.. < seeds
//! Whole games of 100 rows. V2 Wide 48 Net plays until at most FROM rows remain. From there FUTURES times: new pieces and holes for what nobody has seen
//! yet, the same for every WIDTH, and the same player with beams WIDTH times as wide plays on to the end.
//! Offline only. Players see public information only.
//! seed,future,locks before,rows left there, then for every WIDTH: locks to the end,seconds a lock,longest second. A game that tops out has 999 locks.
use block_stacker::{Config, Ruleset, Stacker};
use blockfish::{
    decision::{Decision, Engine, Observation, Strategy},
    Input, StackerExt,
};
use std::{convert::TryInto, io::BufRead, rc::Rc, sync::Mutex, time::Instant};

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
/// Plays until at most `left` rows remain. False when the game tops out. `most` is the longest decision in seconds.
fn play(e: &mut Engine, st: &mut Stacker, dug: &mut u16, n: &mut u16, left: u16, most: &mut f64) -> bool {
    while 100 - *dug > left {
        let t = Instant::now();
        let d = e.decide(&observe(st, *dug, *n), None);
        *most = most.max(t.elapsed().as_secs_f64());
        let Ok(Decision::Play { inputs: mut keys, .. }) = d else { return false };
        assert_eq!(keys.pop(), Some(Input::HD));
        st.run(keys);
        *dug += st.hard_drop().1 as u16;
        *n += 1;
        if *dug < 100 && st.is_top_out() {
            return false;
        }
    }
    true
}
fn main() {
    let a: Vec<usize> = std::env::args().skip(1).map(|x| x.parse().unwrap()).collect();
    let (from, futures, threads, widths) = (a[0] as u16, a[1], a[2], &a[3..]);
    let seeds = Mutex::new(std::io::stdin().lock().lines().map(|x| x.unwrap().trim().parse::<u64>().unwrap()).collect::<Vec<_>>().into_iter());
    let engine = |wide: usize| {
        let mut e = Engine::new(Strategy::WideV2).unwrap();
        e.sample(4, 1);
        e.learn();
        e.widen(wide);
        e
    };
    std::thread::scope(|s| {
        for _ in 0..threads {
            s.spawn(|| {
                let mut usual = engine(1);
                let mut all: Vec<_> = widths.iter().map(|&w| engine(w)).collect();
                loop {
                    let Some(seed) = seeds.lock().unwrap().next() else { break };
                    let mut st = Stacker::new(Rc::new(Ruleset::jstris_180()), Config::jstris_100l(Some(seed)));
                    let (mut dug, mut n) = (0, 0);
                    if !play(&mut usual, &mut st, &mut dug, &mut n, from, &mut 0.) {
                        println!("{seed},topped out before");
                        continue;
                    }
                    let mask = observe(&st, dug, n).bag_mask().unwrap();
                    let rest: Vec<_> = "IJLOSTZ".chars().filter(|&c| mask >> blockfish::ai::fast::color_to_idx(c.try_into().unwrap()) & 1 != 0).collect();
                    for k in 0..futures as u64 {
                        let mut from = st.clone();
                        let r = seed.wrapping_mul(0x9e3779b97f4a7c15).wrapping_add(k.wrapping_mul(0xbf58476d1ce4e5b9));
                        from.resample_unseen(r ^ (r >> 31), (r ^ (r >> 29)).wrapping_mul(0x94d049bb133111eb), rest.clone());
                        let mut line = format!("{seed},{k},{n},{}", 100 - dug);
                        for e in &mut all {
                            let (mut st, mut d, mut m, mut most, t) = (from.clone(), dug, n, 0., Instant::now());
                            let ok = play(e, &mut st, &mut d, &mut m, 0, &mut most);
                            line += &format!(",{},{:.3},{most:.3}", if ok { m - n } else { 999 }, t.elapsed().as_secs_f64() / (m - n).max(1) as f64);
                        }
                        println!("{line}")
                    }
                }
            });
        }
    })
}
