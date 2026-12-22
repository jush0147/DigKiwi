//! Why does V2 Wide miss the locks that rollouts find?
//! autopsy NET RESIDUAL BOARDS LEAST FUTURES LOCKS THREADS < seeds
//! One line per large mistake: seed,board,hoped,cap,queue,bag,holes,picks,gains. A pick is an index
//! into the gains: V2 Wide, rollouts, then the variants below. A gain is half:all:variance.
use blockfish::{
    ai::{
        exit::{autopsy, Net, Plan2},
        kite::Knobs,
        v2_eval::V2_TOTAL_SIZE,
    },
    decision::{Engine, Strategy},
};
use std::{convert::TryInto, io::BufRead, sync::Arc};

fn main() {
    let a: Vec<String> = std::env::args().skip(1).collect();
    let n = |i: usize| a[i].parse::<usize>().unwrap();
    let open = || {
        let net = Net::new(false);
        net.load(&a[0]);
        net
    };
    let delta: Vec<i16> = std::fs::read_to_string(&a[1]).unwrap().split_whitespace().map(|x| x.parse().unwrap()).collect();
    let delta: Box<[i16; V2_TOTAL_SIZE]> = Box::new(delta.try_into().unwrap());
    let stock = Knobs::default();
    assert!(stock.worlds == 1 && !stock.even, "unset WORLDS and EVEN");
    let many = Knobs { worlds: 16, ..stock };
    let mut variants: Vec<Engine> = [
        Knobs { salt: 0x9e3779b97f4a7c15, ..stock },
        Knobs { even: true, ..stock },
        Knobs { worlds: 4, ..stock },
        many,
        Knobs { worlds: 64, ..stock },
        Knobs { beams: 4, ..stock },
        Knobs { beams: 4, ..many },
        Knobs { deeper: 4, ..many },
        Knobs { beams: 4, margin: 3000, ..many },
    ].iter().map(|&k| {
        let mut e = Engine::new(Strategy::WideV2).unwrap();
        e.set_knobs(k);
        e
    }).collect();
    let mut e = Engine::new(Strategy::WideV2).unwrap();
    e.set_exit(Arc::new(open()), None);
    e.set_knobs(many);
    variants.push(e);
    let mut e = Engine::new_v2_eval(delta, 35, false).unwrap();
    e.set_knobs(many);
    variants.push(e);
    let net = open();
    // The chooser of the rollout player: 64 futures, 10 locks, five candidates, width 32.
    let plan = Plan2 { boards: n(2) as u64, futures: 64, locks: 10, candidates: 5, width: 32, shallow: false };
    for line in std::io::stdin().lock().lines() {
        let seed: u64 = line.unwrap().trim().parse().unwrap();
        let (v, t) = autopsy(&net, seed, &plan, a[3].parse().unwrap(), &mut variants, [n(4), n(5)], n(6));
        for x in v {
            let list = |v: &[u8]| v.iter().map(|x| x.to_string()).collect::<Vec<_>>().join(" ");
            let gain: Vec<_> = x.gain.iter().map(|g| format!("{:.4}:{:.4}:{:.4}", g[0], g[1], g[2])).collect();
            let picks: Vec<_> = x.picks.iter().map(|x| x.to_string()).collect();
            println!("{},{},{:.5},{:x},{},{},{},{},{}", seed, x.board, x.hoped, x.cap, list(&x.q), x.bag, list(&x.holes), picks.join(" "), gain.join(" "));
        }
        println!("{},end,{},{},{},{}", seed, plan.boards, t.locks, t.digs, t.resets);
    }
}
