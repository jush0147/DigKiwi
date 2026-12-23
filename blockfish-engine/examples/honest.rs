//! honest JUDGE LOCKS PLAYER < seeds     An endless race, public information only.
//! PLAYER is wide=NET:TIMES:REFINE (V2 Wide with 12 x TIMES futures), shallow=NET:WIDTH:CHANCE, or
//! honest=NET:WIDTH:AHEAD:THIN[:FINE] (the exact average over the next AHEAD unseen pieces).
//! seed,locks,rows,luck of the pieces in rows,luck of the garbage in rows,resets,player seconds
use blockfish::{
    ai::{
        exit::{
            limit::{endless, Honest, Knobs, Player},
            Judge, Net, Planner,
        },
        kite,
    },
    decision::{Engine, Strategy},
};
use std::{io::BufRead, sync::Arc};

fn main() {
    let a: Vec<String> = std::env::args().skip(1).collect();
    let (kind, rest) = a[2].split_once('=').unwrap();
    let v: Vec<&str> = rest.split(':').collect();
    let n: Vec<usize> = v[1..].iter().map(|x| x.parse().unwrap()).collect();
    let locks = a[1].parse().unwrap();
    let net = Arc::new(Net::open(v[0]));
    let mut judge = Judge::new(Net::open(&a[0]), 32, 32, 1, 1);
    let mut engine = Engine::new(Strategy::WideV2).unwrap();
    for seed in std::io::stdin().lock().lines() {
        let seed: u64 = seed.unwrap().trim().parse().unwrap();
        let mut player = match kind {
            "wide" => {
                engine = Engine::new(Strategy::WideV2).unwrap();
                engine.set_exit(net.clone(), None);
                engine.set_knobs(kite::Knobs { worlds: n[0], refine: n[1], ..Default::default() });
                Player::Engine(&mut engine)
            }
            "shallow" => Player::Shallow(Planner::new(n[0], n[1]), &net),
            "honest" => Player::Honest(
                Honest::new(Knobs { width: 0, fan: 0, eye: n[0], deep: 9, worlds: 0, ahead: n[1], thin: n[2], fee: [1.; 2], trust: 1., pace: 0.535, end: 0., soft: [0.; 2], cap: 0., fine: *n.get(3).unwrap_or(&1) }),
                &net,
            ),
            _ => panic!("{kind}"),
        };
        let (dug, luck, resets, time) = endless(&mut player, &mut judge, seed, locks);
        println!("{},{},{},{:.3},{:.3},{},{:.1}", seed, locks, dug, luck[0], luck[1], resets, time);
    }
}
