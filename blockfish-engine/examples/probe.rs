//! probe NET FUTURES CANDIDATES LOCKS WIDTH UNTIL SALT [THREADS [TIMES]] < seeds
//! Real 100L games where V2 Wide proposes first locks and rollouts choose. Zero futures is V2 Wide.
//! seed,locks (999 after a top out),locks spent before UNTIL,tried,changed,rows hoped for,skipped
//! reveals, cpu seconds of the player, then the luck of every reveal as in fair.
use block_stacker::{Config, Ruleset, Stacker};
use blockfish::{
    ai::exit::{Judge, Net, Plan2, Probe},
    decision::{Decision, Observation},
    Input, StackerExt,
};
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
    let n = |i: usize| a[i].parse::<usize>().unwrap();
    let open = || {
        let net = Net::new(false);
        net.load(&a[0]);
        net
    };
    let mut judge = Judge::new(open(), 32, 32, 1, 1);
    let net = Arc::new(open());
    let until = n(5) as u16;
    let rules = Rc::new(Ruleset::jstris_180());
    for line in std::io::stdin().lock().lines() {
        let seed: u64 = line.unwrap().trim().parse().unwrap();
        let plan = Plan2 { boards: 0, futures: n(1), locks: n(3), candidates: n(2), width: n(4), shallow: false };
        // The player's dice depend on the salt and the number of the lock, not on the game.
        let mut player = Probe::new(net.clone(), plan, until, a[6].parse().unwrap(), a.get(7).map_or(1, |x| x.parse().unwrap()));
        let mut st = Stacker::new(rules.clone(), Config::jstris_100l(Some(seed)));
        let (mut dug, mut locks, mut early, mut skipped, mut sum) = (0u16, 0u16, 0, 0, [[0f64; 2]; 6]);
        let mut time = 0.;
        while dug < 100 {
            let t = Instant::now();
            let d = player.decide(&observe(&st, dug, locks));
            time += t.elapsed().as_secs_f64();
            if let Some(path) = a.get(8) {
                let mut f = std::fs::OpenOptions::new().create(true).append(true).open(path).unwrap();
                std::io::Write::write_all(&mut f, format!("{} {:.4}\n", locks, t.elapsed().as_secs_f64()).as_bytes()).unwrap()
            }
            let Decision::Play { mut inputs, .. } = d else {
                locks = 999;
                break;
            };
            assert_eq!(inputs.pop(), Some(Input::HD));
            st.run(inputs);
            let before = st.garbage_rows();
            let dig = st.hard_drop().1;
            dug += dig as u16;
            locks += 1;
            if 100 - dug >= until {
                early = locks
            }
            if dug == 100 {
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
        let v: Vec<_> = sum.iter().flatten().map(|x| format!("{:.3}", x)).collect();
        println!("{},{},{},{},{},{:.3},{},{:.1},{}", seed, locks, early, player.tried, player.changed, player.hoped, skipped, time, v.join(","));
    }
}
