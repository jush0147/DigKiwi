//! deal NET:TIMES:REFINE < deals     V2 Wide in the pieces and garbage of recorded games. Offline; it sees public information only.
//! A deal is NAME, SALT, pieces and holes, by tabs, or one of our own seeds (a check). SALT gives V2 Wide other imagined futures; 0 is the live player.
//! NAME, SALT, pieces (999 topped out), seconds, then the locks after which 80, 60, 40, 20 rows remained at most.
use block_stacker::{Config, Ruleset, Stacker};
use blockfish::{
    ai::{exit::Net, kite},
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
    let a = std::env::args().nth(1).unwrap();
    let (net, rest) = a.split_once(':').unwrap();
    let (net, n) = (Arc::new(Net::open(net)), rest.split(':').map(|x| x.parse().unwrap()).collect::<Vec<usize>>());
    let rules = Rc::new(Ruleset::jstris_180());
    for line in std::io::stdin().lock().lines() {
        let line = line.unwrap();
        let v: Vec<&str> = line.split('\t').collect();
        // One of our own starts, dealt again from its own pieces and holes: the game must be the same as `game` plays.
        let own;
        let v = if v.len() > 1 { v } else {
            let st = Stacker::new(rules.clone(), Config::jstris_100l(Some(line.trim().parse().unwrap())));
            let q = st.peek_future_pieces(420);
            let mut h: Vec<u16> = (0..9).rev().map(|i| (0..10).find(|&j| !st.matrix().any(|(x, _)| x == (i, j))).unwrap()).collect();
            h.extend(st.peek_future_holes(91));
            own = [q.into_iter().collect::<String>(), h.iter().map(|x| x.to_string()).collect::<String>()];
            vec![line.trim(), "0", &own[0], &own[1]]
        };
        let mut engine = Engine::new(Strategy::WideV2).unwrap();
        engine.set_exit(net.clone(), None);
        engine.set_knobs(kite::Knobs { worlds: n[0], refine: n[1], salt: v[1].parse().unwrap(), ..Default::default() });
        let mut st = Stacker::dealt(rules.clone(), v[2].chars().collect(), v[3].bytes().map(|x| (x - b'0') as u16).collect());
        let (mut dug, mut locks, mut at, t) = (0u16, 0u16, vec![], Instant::now());
        while dug < 100 {
            let Decision::Play { mut inputs, .. } = engine.decide(&observe(&st, dug, locks), None).unwrap() else {
                locks = 999;
                break;
            };
            assert_eq!(inputs.pop(), Some(Input::HD));
            st.run(inputs);
            dug += st.hard_drop().1 as u16;
            locks += 1;
            while at.len() < 4 && 100 - dug <= [80, 60, 40, 20][at.len()] {
                at.push(locks)
            }
            if dug < 100 && st.is_top_out() {
                locks = 999;
                break;
            }
        }
        at.resize(4, 999);
        println!("{},{},{},{:.1},{}", v[0], v[1], locks, t.elapsed().as_secs_f64(), at.iter().map(|x| x.to_string()).collect::<Vec<_>>().join(","));
    }
}
