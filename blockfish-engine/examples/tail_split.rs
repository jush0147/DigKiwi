//! Offline estimate of P(finish within T locks) for deployed strategies.
//! Particles branch by redrawing only the unrevealed suffix. The policy sees Observation alone.
//! Args: seed particles tilt strategy
use block_stacker::{Config, Ruleset, Stacker};
use blockfish::{
    ai::{fast::idx_to_color, kite::Pilot, GameContext},
    decision::{Decision, Engine, Observation},
    Input, StackerExt,
};
use serde_json::json;
use std::convert::TryInto;

const LAST: usize = 154;
const END: usize = 176;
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
}
#[derive(Clone)]
struct Particle {
    st: Stacker,
    dug: u16,
    locks: u16,
    h: f64,
    root: usize,
    dead: bool,
}
impl Particle {
    fn active(&self) -> bool {
        !self.dead && self.dug < 100
    }
    fn observe(&self) -> Observation {
        let mut rows = [0u16; 20];
        for ((i, j), _) in self.st.matrix() {
            rows[i as usize] |= 1 << j;
        }
        Observation {
            current: self.st.current_piece_type().unwrap(),
            next: self.st.next().try_into().unwrap(),
            hold: self.st.held(),
            garbage_rows: self.st.garbage_rows() as u16,
            remaining: 100 - self.dug,
            locked: self.locks,
            rows,
        }
    }
    fn step(&mut self, engine: &mut Engine) {
        match engine.decide(&self.observe(), None).unwrap() {
            Decision::Play { mut inputs, .. } => {
                assert_eq!(inputs.pop(), Some(Input::HD));
                self.st.run(inputs);
                self.dug += self.st.hard_drop().1 as u16;
                self.locks += 1;
                self.dead = self.dug < 100 && self.st.is_top_out();
            }
            _ => self.dead = true,
        }
    }
    fn branch(&mut self, rng: &mut Rng) {
        if self.active() {
            let mask = self.observe().bag_mask().unwrap();
            let left = (0..7usize)
                .filter(|&i| mask & (1 << i) != 0)
                .map(|i| idx_to_color(i).as_char())
                .collect();
            self.st.resample_unseen(rng.next(), rng.next(), left);
        }
    }
    fn progress(&self, scorer: &mut Pilot) -> f64 {
        let mask = self.observe().bag_mask().unwrap();
        let ctx = GameContext {
            garbage_rows: Some(self.st.garbage_rows() as u16),
            remaining_garbage: Some(100 - self.dug),
            next_bag_mask: Some(mask),
        };
        scorer.progress(&self.st.snapshot().unwrap(), ctx)
    }
}
fn main() {
    let a: Vec<_> = std::env::args().skip(1).collect();
    let mut rng = Rng(a[0].parse().unwrap());
    let n: usize = a[1].parse().unwrap();
    let tilt: f64 = a[2].parse().unwrap();
    let mut engine = Engine::new(a[3].parse().unwrap()).unwrap();
    let mut scorer = Pilot::new(false);
    let rules = std::rc::Rc::new(Ruleset::jstris_180());
    let mut pop: Vec<_> = (0..n)
        .map(|root| Particle {
            st: Stacker::new(rules.clone(), Config::jstris_100l(Some(rng.next()))),
            dug: 0,
            locks: 0,
            h: 0.,
            root,
            dead: false,
        })
        .collect();
    let mut norm = 1.;
    let (mut ess, mut mids) = (vec![], vec![]);
    for to in (7..=LAST).step_by(7) {
        let mut w = vec![];
        let mut mid = 0.;
        for x in &mut pop {
            while x.active() && (x.locks as usize) < to {
                x.step(&mut engine);
            }
            // Finished particles keep a constant potential, so their weight stays valid.
            let h = if x.dead {
                f64::NEG_INFINITY
            } else if x.dug == 100 {
                x.h
            } else {
                tilt * (x.progress(&mut scorer) - 0.61 * to as f64)
            };
            w.push((h - x.h).exp());
            if !x.dead && x.dug as usize * 10 >= to * 6 {
                mid += norm * (-x.h).exp() / n as f64;
            }
            x.h = h;
        }
        mids.push(mid);
        let sum: f64 = w.iter().sum();
        ess.push(sum * sum / w.iter().map(|x| x * x).sum::<f64>());
        norm *= sum / n as f64;
        let (mut i, mut end, offset) = (0, w[0], rng.unit());
        pop = (0..n)
            .map(|k| {
                let at = (k as f64 + offset) * sum / n as f64;
                while i + 1 < n && at >= end {
                    i += 1;
                    end += w[i];
                }
                let mut c = pop[i].clone();
                c.branch(&mut rng);
                c
            })
            .collect();
    }
    let mut mass = vec![0.; END + 1];
    let mut hits = vec![0; END + 1];
    let mut roots = std::collections::BTreeMap::new();
    for x in &mut pop {
        while x.active() && (x.locks as usize) < END {
            x.step(&mut engine);
        }
        if x.dug == 100 {
            let m = norm * (-x.h).exp() / n as f64;
            mass[x.locks as usize] += m;
            hits[x.locks as usize] += 1;
            if x.locks <= 161 {
                *roots.entry(x.root).or_insert(0.) += m;
            }
        }
    }
    let cdf = |t: usize| mass[..=t].iter().sum::<f64>();
    println!(
        "{}",
        json!({"seed": a[0], "n": n, "tilt": tilt, "strategy": a[3],
            "p": (155..=END).map(|t| (t.to_string(), cdf(t))).collect::<std::collections::BTreeMap<_, _>>(),
            "hits": (155..=END).map(|t| (t.to_string(), hits[..=t].iter().sum::<usize>())).collect::<std::collections::BTreeMap<_, _>>(),
            "roots161": roots.len(), "min_ess": ess.iter().cloned().fold(1e9, f64::min), "mid60": mids})
    );
}
