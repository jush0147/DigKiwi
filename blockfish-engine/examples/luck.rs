//! Where the luck of a 100L game sits.
//! luck streams < seeds       holes and pieces every game with that seed will meet
//! luck trace STRATEGY SEED GAMES ALTERNATIVES   luck of every reveal, judged by the public score
//! luck cross STRATEGY SEED BLOCKS   four games per block from two piece orders and two garbage orders
use block_stacker::{Config, Ruleset, Stacker};
use blockfish::{
    ai::{fast::idx_to_color, kite::Pilot, GameContext},
    decision::{Decision, Engine, Observation},
    Input, StackerExt,
};
use std::{convert::TryInto, io::BufRead, rc::Rc};

struct Rng(u64);
impl Rng {
    fn next(&mut self) -> u64 {
        self.0 = self.0.wrapping_add(0x9e3779b97f4a7c15);
        let mut x = self.0;
        x = (x ^ (x >> 30)).wrapping_mul(0xbf58476d1ce4e5b9);
        x = (x ^ (x >> 27)).wrapping_mul(0x94d049bb133111eb);
        x ^ (x >> 31)
    }
    fn below(&mut self, n: u64) -> u16 {
        (self.next() % n) as u16
    }
}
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
/// Locks used, or 999 after a top out.
fn play(engine: &mut Engine, mut st: Stacker) -> u16 {
    let (mut dug, mut locks) = (0, 0);
    while dug < 100 {
        match engine.decide(&observe(&st, dug, locks), None).unwrap() {
            Decision::Play { mut inputs, .. } => {
                assert_eq!(inputs.pop(), Some(Input::HD));
                st.run(inputs);
                dug += st.hard_drop().1 as u16;
                locks += 1;
                if dug < 100 && st.is_top_out() {
                    return 999;
                }
            }
            _ => return 999,
        }
    }
    locks
}
fn row(st: &Stacker, i: u16) -> u16 {
    (0..10).find(|&j| st.matrix().all(|(at, _)| at != (i, j))).unwrap()
}
/// Holes from the top row down, and pieces in spawn order.
fn streams(rules: &Rc<Ruleset>, seed: u64) -> (Vec<u16>, Vec<char>) {
    let st = Stacker::new(rules.clone(), Config::jstris_100l(Some(seed)));
    let mut holes: Vec<u16> = (0..9).rev().map(|i| row(&st, i)).collect();
    holes.extend(st.peek_future_holes(91));
    (holes, st.peek_future_pieces(220))
}
/// Play whole games and compare every visible hole and preview with the claimed streams.
fn check(rules: &Rc<Ruleset>) {
    let mut engine = Engine::new("flux".parse().unwrap()).unwrap();
    for seed in 1..=3 {
        let (holes, pieces) = streams(rules, seed);
        for mut st in [Stacker::new(rules.clone(), Config::jstris_100l(Some(seed))), Stacker::crossed(rules.clone(), seed, seed)] {
            let (mut dug, mut locks) = (0usize, 0usize);
            while dug < 100 {
                let g = st.garbage_rows();
                for i in 0..g {
                    assert_eq!(row(&st, (g - 1 - i) as u16), holes[dug + i]);
                }
                let at = locks + st.held().is_some() as usize;
                assert_eq!(st.current_piece_type().unwrap(), pieces[at]);
                assert_eq!(st.next(), &pieces[at + 1..at + 6]);
                if let Decision::Play { mut inputs, .. } = engine.decide(&observe(&st, dug as u16, locks as u16), None).unwrap() {
                    inputs.pop();
                    st.run(inputs);
                    dug += st.hard_drop().1;
                    locks += 1;
                }
            }
            println!("seed {} done in {} locks, streams agree", seed, locks);
        }
    }
}
fn score(p: &mut Pilot, o: &Observation) -> f64 {
    let ctx = GameContext { garbage_rows: Some(o.garbage_rows), remaining_garbage: Some(o.remaining), next_bag_mask: Some(o.bag_mask().unwrap()) };
    p.progress(&o.snapshot().unwrap(), ctx)
}
/// Mean score over every piece that could have appeared, and the score of the one that did.
fn over_pieces(p: &mut Pilot, o: &Observation) -> (f64, f64) {
    let last = (0..7).find(|&i| idx_to_color(i).as_char() == o.next[4]).unwrap();
    let left = o.bag_mask().unwrap();
    let could = if left == 127 { 0 } else { left } | 1 << last;
    let (mut sum, mut real) = (0., 0.);
    for i in (0..7).filter(|i| could & 1 << i != 0) {
        let mut x = o.clone();
        x.next[4] = idx_to_color(i).as_char();
        let v = score(p, &x);
        sum += v;
        if i == last {
            real = v
        }
    }
    (sum / could.count_ones() as f64, real)
}
/// One game. For each lock: score, surprise in the new piece, surprise in the new garbage.
/// Both surprises average zero whatever the player does, because only hidden draws are varied.
fn trace(engine: &mut Engine, p: &mut Pilot, mut st: Stacker, rng: &mut Rng, tries: usize) -> (u16, Vec<[f64; 3]>) {
    let (mut dug, mut locks, mut out) = (0, 0, vec![]);
    while dug < 100 {
        let Decision::Play { mut inputs, .. } = engine.decide(&observe(&st, dug, locks), None).unwrap() else { return (999, out) };
        inputs.pop();
        st.run(inputs);
        let before = st.garbage_rows();
        let dig = st.hard_drop().1;
        dug += dig as u16;
        locks += 1;
        if dug == 100 {
            break;
        }
        if st.is_top_out() {
            return (999, out);
        }
        let o = observe(&st, dug, locks);
        let (mean, real) = over_pieces(p, &o);
        let new = o.garbage_rows as usize + dig - before;
        let mut garbage = 0.;
        if new > 0 && tries > 0 {
            let above = row(&st, new as u16);
            for _ in 0..tries {
                let (mut x, mut last) = (o.clone(), above);
                for i in (0..new).rev() {
                    last = loop {
                        let u = rng.below(18);
                        let c = if u == 17 { 9 } else { (u + 1) / 2 };
                        if c != last {
                            break c;
                        }
                    };
                    x.rows[i] = 1023 ^ 1 << last;
                }
                garbage += (mean - over_pieces(p, &x).0) / tries as f64;
            }
        }
        out.push([real, real - mean, garbage]);
    }
    (locks, out)
}
fn main() {
    let a: Vec<_> = std::env::args().skip(1).collect();
    let rules = Rc::new(Ruleset::jstris_180());
    if a[0] == "streams" {
        for line in std::io::stdin().lock().lines() {
            let seed: u64 = line.unwrap().parse().unwrap();
            let (holes, pieces) = streams(&rules, seed);
            println!("{},{},{}", seed, holes.iter().map(|h| h.to_string()).collect::<String>(), pieces.iter().collect::<String>());
        }
        return;
    }
    if a[0] == "check" {
        return check(&rules);
    }
    if a[0] == "heights" {
        let mut engine = Engine::new(a[1].parse().unwrap()).unwrap();
        let mut count = [0; 21];
        for seed in 1..=a[2].parse().unwrap() {
            let mut st = Stacker::new(rules.clone(), Config::jstris_100l(Some(seed)));
            let (mut dug, mut locks) = (0, 0);
            while dug < 100 {
                let o = observe(&st, dug, locks);
                count[o.rows.iter().filter(|&&r| r != 0).count() - o.garbage_rows as usize] += 1;
                let Decision::Play { mut inputs, .. } = engine.decide(&o, None).unwrap() else { break };
                inputs.pop();
                st.run(inputs);
                dug += st.hard_drop().1 as u16;
                locks += 1;
            }
        }
        return println!("ordinary rows above the garbage at each spawn: {:?}", count);
    }
    let mut engine = Engine::new(a[1].parse().unwrap()).unwrap();
    let base: u64 = a[2].parse().unwrap();
    if a[0] == "trace" {
        let (mut rng, mut p) = (Rng(base), Pilot::new(false));
        for _ in 0..a[3].parse().unwrap() {
            let seed = rng.next();
            let st = Stacker::new(rules.clone(), Config::jstris_100l(Some(seed)));
            let (n, t) = trace(&mut engine, &mut p, st, &mut rng, a[4].parse().unwrap());
            let t: Vec<_> = t.iter().map(|x| x.map(|v| (v * 1000.).round() / 1000.)).collect();
            println!("{}", serde_json::json!({"seed": seed, "locks": n, "trace": t}));
        }
        return;
    }
    let mix = |k: u64| (base ^ k.wrapping_mul(0x9e3779b97f4a7c15)).wrapping_mul(0xbf58476d1ce4e5b9) ^ base.rotate_left(29);
    for block in 0..a[3].parse().unwrap() {
        let s = |k: u64| mix(block * 4 + k + 1);
        let n: Vec<_> = [(0, 2), (0, 3), (1, 2), (1, 3)]
            .iter()
            .map(|&(p, h)| play(&mut engine, Stacker::crossed(rules.clone(), s(p), s(h))).to_string())
            .collect();
        println!("{},{}", block, n.join(","));
    }
}
