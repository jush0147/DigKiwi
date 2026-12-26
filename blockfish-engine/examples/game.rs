//! game JUDGE PLAYER UNTIL PILOT < seeds     Real 100L games, public information only.
//! PLAYER is NET:TIMES:REFINE, V2 Wide with 12 x TIMES futures. PILOT is NET:WIDTH:CHANCE:FUTURES:LOCKS: it tries its best first locks
//! out by itself and plays while at least UNTIL rows remain. 0 for UNTIL leaves everything to PLAYER.
//! PILOT may also be wide:NET:WORLDS:LEAN:WIDTH:CHANCE:FUTURES:LOCKS:FAN:GAP:TRUST, V2 Wide that tries its own locks out (`Trial2`).
//! seed, pieces (999 topped out), seconds, reveals the judge could not read, then the rows won by the luck of the pieces and of the
//! garbage while 80, 60, 40, 20, 10 and 1 rows remained, then the locks PILOT chose, for V2 Wide also how many of them it would
//! not have chosen at once, and the playouts.
use block_stacker::{Config, Ruleset, Stacker};
use blockfish::{
    ai::{
        exit::{
            limit::{Elder, Pilot, Trial2, Tryer},
            Judge, Net,
        },
        kite,
    },
    decision::{Decision, Engine, Observation, Strategy},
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
    let spec = |x: &str| {
        let (net, rest) = x.split_once(':').unwrap();
        (Arc::new(Net::open(net)), rest.split(':').map(|x| x.parse().unwrap()).collect::<Vec<usize>>())
    };
    let mut judge = Judge::new(Net::open(&a[0]), 32, 32, 1, 1);
    let ((net, n), until) = (spec(&a[1]), a[2].parse::<u16>().unwrap());
    let elder = a[3].strip_prefix("wide:").map(|x| {
        let (net, n) = spec(x);
        (net, Trial2 { worlds: n[0], lean: n[1], value: (n[2], n[3]), most: n[4], locks: n[5], fan: n[6], gap: n[7] as f64, trust: n[8] as f64, sure: 2.5 })
    });
    let (wise, h) = if elder.is_some() { (net.clone(), vec![16, 0, 0, 0]) } else { spec(&a[3]) };
    let knobs = kite::Knobs { worlds: n[0], refine: n[1], ..Default::default() };
    let rules = Rc::new(Ruleset::jstris_180());
    for line in std::io::stdin().lock().lines() {
        let seed: u64 = line.unwrap().trim().parse().unwrap();
        // Fresh players per game, so that a game depends on nothing but its seed.
        let mut engine = Engine::new(Strategy::WideV2).unwrap();
        engine.set_exit(net.clone(), None);
        engine.set_knobs(knobs);
        let mut tryer = Tryer::new(&Pilot { base: (h[0], h[1]), eye: 0, most: h[2], locks: h[3], fan: 8, gap: 1., sure: 2.5 });
        let mut elder = elder.as_ref().map(|(net, x)| Elder::new(net, x));
        let mut own = 0;
        let mut time = 0.;
        let mut st = Stacker::new(rules.clone(), Config::jstris_100l(Some(seed)));
        let (mut dug, mut locks, mut skipped, mut sum) = (0u16, 0u16, 0, [[0f64; 2]; 6]);
        while dug < 100 {
            let (o, t) = (observe(&st, dug, locks), Instant::now());
            let d = match &mut elder {
                _ if until == 0 || o.remaining < until => None,
                Some(e) => e.first(&net, &o),
                None => tryer.first(&wise, &mut engine, &o),
            };
            own += d.is_some() as usize;
            let d = d.unwrap_or_else(|| engine.decide(&o, None).unwrap());
            time += t.elapsed().as_secs_f64();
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
        let more = elder.map_or(String::new(), |e| format!(",{},{}", e.count[1], e.count[0]));
        println!("{},{},{:.1},{},{},{}{}", seed, locks, time, skipped, v.join(","), own, more);
    }
}
