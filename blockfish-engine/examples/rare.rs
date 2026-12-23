//! rare JUDGE PLAYER FIT TARGET PARTICLES < seeds      one unbiased estimate per seed
//! rare JUDGE PLAYER trace < seeds                     seed,lock,rows left,cost at every lock
//! How often does a player finish 100L within TARGET locks? Every reveal is drawn in favour of a
//! fast finish as the judge sees it, and the weights undo the favour exactly. A wrong judge costs
//! precision, never correctness. Offline only: it chooses the reveals, not the locks.
//! PLAYER is NET:TIMES:REFINE as in deep. FIT is A,B,C,S0,S1: the judge expects
//! A + B rows + C cost more locks, with a variance of S0^2 + S1^2 rows.
//! seed,effective openings,resamplings,top outs,seconds, then P(N <= t) for t = TARGET-20 ..= TARGET
use block_stacker::{Config, Ruleset, Stacker};
use blockfish::{
    ai::{
        exit::{Judge, Net},
        kite::Knobs,
    },
    decision::{Decision, Engine, Observation, Strategy},
    Input, StackerExt,
};
use std::{convert::TryInto, io::BufRead, rc::Rc, sync::Arc, time::Instant};

struct Rng(u64);
impl Rng {
    fn next(&mut self) -> u64 {
        self.0 = self.0.wrapping_add(0x9e3779b97f4a7c15);
        let mut x = self.0;
        x = (x ^ (x >> 30)).wrapping_mul(0xbf58476d1ce4e5b9);
        x = (x ^ (x >> 27)).wrapping_mul(0x94d049bb133111eb);
        x ^ (x >> 31)
    }
    fn unit(&mut self) -> f64 {
        (self.next() >> 11) as f64 / 9007199254740992.
    }
    /// An index drawn in proportion to its weight.
    fn pick(&mut self, w: &[f64]) -> usize {
        let mut u = self.unit() * w.iter().sum::<f64>();
        for (i, x) in w.iter().enumerate() {
            u -= x;
            if u < 0. {
                return i;
            }
        }
        w.iter().rposition(|&x| x > 0.).unwrap()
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
/// The normal distribution function, accurate far into the lower tail.
fn below(z: f64) -> f64 {
    if z > -5. {
        let t = 1. / (1. + 0.3275911 * z.abs() / 2f64.sqrt());
        let e = t * (0.254829592 + t * (-0.284496736 + t * (1.421413741 + t * (-1.453152027 + t * 1.061405429)))) * (-z * z / 2.).exp();
        return if z < 0. { e / 2. } else { 1. - e / 2. };
    }
    (-z * z / 2.).exp() / (2. * std::f64::consts::PI).sqrt() / -z * (1. - 1. / (z * z) + 3. / z.powi(4))
}
struct Fit([f64; 5]);
impl Fit {
    /// Chance to finish within `left` more locks with `rows` to dig and this cost on the board.
    fn hope(&self, left: f64, rows: f64, cost: f64) -> f64 {
        let [a, b, c, s0, s1] = self.0;
        below((left + 0.5 - a - b * rows - c * cost) / (s0 * s0 + s1 * s1 * rows).sqrt())
    }
}
#[derive(Clone)]
struct Particle {
    st: Stacker,
    dug: u16,
    hope: f64,
    w: f64,
    root: usize,
}
const NAMES: &str = "IJLOSTZ";
fn residual(o: &Observation) -> Vec<char> {
    let m = o.bag_mask().unwrap();
    NAMES.chars().filter(|&c| m >> blockfish::ai::fast::color_to_idx(c.try_into().unwrap()) & 1 != 0).collect()
}
fn main() {
    let a: Vec<String> = std::env::args().skip(1).collect();
    let mut judge = Judge::new(Net::open(&a[0]), 16, 0, 1, 1);
    let who: Vec<&str> = a[1].split(':').collect();
    let net = (who[0] != "none").then(|| Arc::new(Net::open(who[0])));
    let stock = Knobs::default();
    assert!(stock.worlds == 1 && !stock.even, "unset WORLDS and EVEN");
    let knobs = Knobs { worlds: who[1].parse().unwrap(), refine: who[2].parse().unwrap(), ..stock };
    let rules = Rc::new(Ruleset::jstris_180());
    let player = || {
        let mut engine = Engine::new(Strategy::WideV2).unwrap();
        if let Some(net) = &net {
            engine.set_exit(net.clone(), None)
        }
        engine.set_knobs(knobs);
        engine
    };
    let start = |seed| Stacker::new(rules.clone(), Config::jstris_100l(Some(seed)));
    for line in std::io::stdin().lock().lines() {
        let seed: u64 = line.unwrap().trim().parse().unwrap();
        let mut engine = player();
        if a[2] == "trace" {
            let (mut st, mut dug, mut n) = (start(seed), 0u16, 0u16);
            let mut rows = vec![];
            loop {
                let o = observe(&st, dug, n);
                let cost = judge.forecast(&o).map_or(f64::NAN, |v| {
                    let real = o.next[4];
                    v.iter().find(|x| x.0 == real).unwrap().1
                });
                rows.push((n, 100 - dug, cost));
                let Decision::Play { mut inputs, .. } = engine.decide(&o, None).unwrap() else { break };
                assert_eq!(inputs.pop(), Some(Input::HD));
                st.run(inputs);
                dug += st.hard_drop().1 as u16;
                n += 1;
                if dug == 100 || st.is_top_out() {
                    break;
                }
            }
            let end = if dug == 100 { n } else { 999 };
            for (k, r, c) in rows {
                println!("{seed},{end},{k},{r},{c:.3}")
            }
            continue;
        }
        let fit = Fit(a[2].split(',').map(|x| x.parse().unwrap()).collect::<Vec<f64>>().try_into().unwrap());
        let (target, size): (u16, usize) = (a[3].parse().unwrap(), a[4].parse().unwrap());
        let clock = Instant::now();
        let mut rng = Rng(seed);
        // Openings come in favour of a fast finish too, each one out of 32.
        let mut pop: Vec<Particle> = (0..size).map(|root| {
            let each: Vec<_> = (0..32).map(|_| start(rng.next())).collect();
            let hope: Vec<f64> = each.iter().map(|st| {
                let o = observe(st, 0, 0);
                judge.forecast(&o).map_or(0., |v| fit.hope(target as f64, 100., v.iter().find(|x| x.0 == o.next[4]).unwrap().1))
            }).collect();
            let i = rng.pick(&hope);
            Particle { st: each[i].clone(), dug: 0, hope: hope[i], w: hope.iter().sum::<f64>() / 32., root }
        }).collect();
        let mut norm = 1.;
        let (mut resampled, mut boxed) = (0, 0);
        let mut mass = vec![0.; target as usize + 1];
        let mut roots = vec![0.; size];
        for n in 0..target {
            for x in pop.iter_mut().filter(|x| x.w > 0.) {
                let o = observe(&x.st, x.dug, n);
                let Decision::Play { inputs: mut keys, .. } = engine.decide(&o, None).unwrap() else {
                    x.w = 0.;
                    boxed += 1;
                    continue;
                };
                assert_eq!(keys.pop(), Some(Input::HD));
                let rest = residual(&o);
                let future = |pieces: u64, holes: u64| {
                    let mut st = x.st.clone();
                    st.resample_unseen(pieces, holes, rest.clone());
                    st.run(keys.clone());
                    let dug = st.hard_drop().1 as u16;
                    (st, dug)
                };
                let (first, dug) = future(rng.next(), rng.next());
                let dug = x.dug + dug;
                if dug == 100 {
                    // Undo the favour: what is left is the honest chance of this path.
                    let m = norm * x.w / size as f64 / x.hope;
                    mass[n as usize + 1] += m;
                    roots[x.root] += m;
                    x.w = 0.;
                    continue;
                }
                if first.is_top_out() {
                    x.w = 0.;
                    boxed += 1;
                    continue;
                }
                let new = first.garbage_rows() + (dug - x.dug) as usize - o.garbage_rows as usize;
                let mut tries = vec![];
                for _ in 0..if new > 0 { 8 } else { 1 } {
                    let holes = rng.next();
                    let (st, _) = future(rng.next(), holes);
                    let next = observe(&st, dug, n + 1);
                    let left = (target - n - 1) as f64;
                    let hope: Option<Vec<(char, f64)>> = judge.forecast(&next).map(|v| v.iter().map(|&(p, c)| (p, fit.hope(left, 100. - dug as f64, c))).collect());
                    tries.push((holes, hope))
                }
                // A board the judge cannot read never depends on what was revealed.
                if tries[0].1.is_none() {
                    let (st, _) = future(rng.next(), tries[0].0);
                    x.st = st;
                    x.dug = dug;
                    continue;
                }
                let all: Vec<(u64, char, f64)> = tries.iter().flat_map(|t| t.1.as_ref().unwrap().iter().map(move |y| (t.0, y.0, y.1))).collect();
                let hope: Vec<f64> = all.iter().map(|y| y.2).collect();
                let mean = hope.iter().sum::<f64>() / hope.len() as f64;
                if mean == 0. {
                    x.w = 0.;
                    continue;
                }
                let (holes, piece, h) = all[rng.pick(&hope)];
                let st = loop {
                    let (st, _) = future(rng.next(), holes);
                    if st.next()[4] == piece {
                        break st;
                    }
                };
                x.w *= mean / x.hope;
                x.hope = h;
                x.st = st;
                x.dug = dug;
            }
            let sum: f64 = pop.iter().map(|x| x.w).sum();
            if sum == 0. {
                break;
            }
            let square: f64 = pop.iter().map(|x| x.w * x.w).sum();
            if sum * sum / square < size as f64 / 2. {
                resampled += 1;
                norm *= sum / size as f64;
                let mut u = rng.unit();
                let mut next = Vec::with_capacity(size);
                for x in &pop {
                    u += x.w / sum * size as f64;
                    while u >= 1. {
                        u -= 1.;
                        next.push(Particle { w: 1., ..x.clone() })
                    }
                }
                // Rounding may lose the last one.
                while next.len() < size {
                    let x = pop.iter().rev().find(|x| x.w > 0.).unwrap();
                    next.push(Particle { w: 1., ..x.clone() })
                }
                next.truncate(size);
                pop = next;
            }
        }
        let total: f64 = roots.iter().sum();
        let openings = if total > 0. { total * total / roots.iter().map(|x| x * x).sum::<f64>() } else { 0. };
        let mut sum = 0.;
        let tail: Vec<f64> = mass.iter().map(|x| { sum += x; sum }).collect();
        println!("{seed},{openings:.1},{resampled},{boxed},{:.0},{}", clock.elapsed().as_secs_f64(), tail[target as usize - 20..].iter().map(|x| format!("{x:.3e}")).collect::<Vec<_>>().join(","));
    }
}
