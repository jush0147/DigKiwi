//! slow_games NET MINUTES SPEND..  < seeds     Real 100L games, public information only: V2 Wide 48 Net and then the slow player (`Slowly`) on the same seed.
//! SPEND is MOST:STEP:CAP:LEAST:MS:THREADS:UNTIL. Stops starting seeds after MINUTES. `plain` is V2 Wide 48 Net.
//! player, seed, pieces (999 topped out), seconds, longest lock in ms, reveals the judge could not read, rows won by the luck of the pieces and of the garbage while
//! 80, 60, 40, 20, 10 and 1 rows remained, pieces at 80, 60, 40, 20 and 10 rows remaining, then plays, other locks, locks with a choice.
//! A seed counts only when all players finished it, so a run cut short loses nothing but its last seed.
use blockfish::{
    ai::{exit::{limit::{Slowly, Spend}, Judge, Net}, kite, Quick},
    decision::{Decision, Engine, Observation, Strategy},
    Input, StackerExt,
};
use block_stacker::{Config, Ruleset, Stacker};
use std::{convert::TryInto, io::BufRead, rc::Rc, sync::Arc, time::Instant};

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
    let minutes: f64 = a[1].parse().unwrap();
    let j: usize = std::env::var("JUDGE").map_or(32, |x| x.parse().unwrap());
    let mut judge = Judge::new(Net::open(&a[0]).hurry(&quick), j, j, 1, 1);
    let rules = Rc::new(Ruleset::jstris_180());
    let begin = Instant::now();
    for line in std::io::stdin().lock().lines() {
        let seed: u64 = line.unwrap().trim().parse().unwrap();
        if begin.elapsed().as_secs_f64() > 60. * minutes {
            break;
        }
        for spec in &a[2..] {
            // Fresh players per game, so that a game depends on nothing but its seed.
            let mut plain = Engine::new(Strategy::WideV2).unwrap();
            plain.set_exit(net.clone(), None);
            plain.set_knobs(kite::Knobs { worlds: 4, refine: 999, light: true, ..Default::default() });
            plain.hurry(&quick);
            let mut slow = (spec != "plain").then(|| {
                let v: Vec<f64> = spec.split(':').map(|x| x.parse().unwrap()).collect();
                Slowly::new(&net, &quick, Spend { most: v[0] as usize, step: v[1] as usize, cap: v[2] as usize, least: v[3], ms: v[4] as u64, threads: v[5] as usize, until: v[6] as u16 })
            });
            let mut st = Stacker::new(rules.clone(), Config::jstris_100l(Some(seed)));
            let (mut dug, mut locks, mut skipped, mut sum, mut at) = (0u16, 0u16, 0, [[0f64; 2]; 6], [0u16; 5]);
            let (mut time, mut worst, begin) = (0f64, 0f64, Instant::now());
            while dug < 100 {
                let (o, t) = (observe(&st, dug, locks), Instant::now());
                let d = match &mut slow {
                    Some(s) => s.decide(&net, &o),
                    None => plain.decide(&o, None),
                };
                let t = t.elapsed().as_secs_f64();
                time += t;
                worst = worst.max(t);
                let Ok(Decision::Play { mut inputs, .. }) = d else {
                    locks = 999;
                    break;
                };
                assert_eq!(inputs.pop(), Some(Input::HD));
                st.run(inputs);
                let before = st.garbage_rows();
                let dig = st.hard_drop().1;
                dug += dig as u16;
                locks += 1;
                for (x, r) in at.iter_mut().zip([80, 60, 40, 20, 10]) {
                    if *x == 0 && 100 - dug <= r {
                        *x = locks
                    }
                }
                if dug >= 100 {
                    break;
                }
                if st.is_top_out() {
                    locks = 999;
                    break;
                }
                let o = observe(&st, dug, locks);
                match judge.surprise(&o, o.garbage_rows as usize + dig - before) {
                    Some(z) => {
                        let slot = [80, 60, 40, 20, 10, 1].iter().position(|&r| o.remaining >= r).unwrap();
                        sum[slot][0] += z[0];
                        sum[slot][1] += z[1];
                    }
                    None => skipped += 1,
                }
            }
            let v: Vec<_> = sum.iter().flatten().map(|x| format!("{x:.3}")).chain(at.iter().map(|x| x.to_string())).collect();
            eprintln!("{spec} {seed}: {:.0} s for reading the luck", begin.elapsed().as_secs_f64() - time);
            let c = slow.map_or([0; 4], |s| s.count);
            println!("{spec},{seed},{locks},{time:.1},{:.0},{skipped},{},{},{},{}", 1000. * worst, v.join(","), c[0], c[1], c[2]);
        }
    }
}
