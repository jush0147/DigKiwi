//! What winning games look like on the way, and when ordinary games could be dropped.
//! restart_trails split SEED PARTICLES TILT: weighted trails of games within 166 locks.
//! restart_trails plain SEED GAMES: ordinary games, with the first lock at which the
//! deployed proof (Bound with Combo) rules out 159 and 161. V2 Wide throughout.
use block_stacker::{Config, Ruleset, Stacker};
use blockfish::{
    ai::{fast::idx_to_color, kite::Pilot, GameContext},
    decision::{Bound, Decision, Engine, Observation},
    Input, StackerExt,
};
use serde_json::json;
use std::convert::TryInto;

const LAST: usize = 154;
const END: usize = 166;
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
    /// Rows dug and public progress score every seven locks.
    trail: Vec<(u16, f64)>,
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
fn note(x: &mut Particle, scorer: &mut Pilot) -> f64 {
    let v = x.progress(scorer);
    x.trail.push((x.dug, (v * 1000.).round() / 1000.));
    v
}
fn plain(seed: u64, games: usize) {
    let mut rng = Rng(seed);
    let mut engine = Engine::new("wide_v2".parse().unwrap()).unwrap();
    let mut scorer = Pilot::new(false);
    let rules = std::rc::Rc::new(Ruleset::jstris_180());
    for game in 0..games {
        let mut x = fresh(&rules, rng.next(), game);
        let mut proof = [0u16; 2];
        while x.active() && x.locks < 400 {
            for (p, target) in proof.iter_mut().zip([159, 161]) {
                if *p == 0 && x.locks < target {
                    let obs = x.observe();
                    if (Bound { target }).upper(&obs).unwrap() < obs.remaining {
                        *p = x.locks
                    }
                } else if *p == 0 {
                    *p = target
                }
            }
            x.step(&mut engine);
            if x.active() && x.locks % 7 == 0 && x.locks as usize <= LAST {
                note(&mut x, &mut scorer);
            }
        }
        println!("{}", json!({"seed": seed, "game": game, "locks": x.locks, "done": x.dug == 100, "proof159": proof[0], "proof161": proof[1], "trail": x.trail}));
    }
}
fn fresh(rules: &std::rc::Rc<Ruleset>, seed: u64, root: usize) -> Particle {
    Particle { st: Stacker::new(rules.clone(), Config::jstris_100l(Some(seed))), dug: 0, locks: 0, h: 0., root, dead: false, trail: vec![] }
}
fn main() {
    let a: Vec<_> = std::env::args().skip(1).collect();
    let seed: u64 = a[1].parse().unwrap();
    let n: usize = a[2].parse().unwrap();
    if a[0] == "plain" {
        return plain(seed, n);
    }
    let mut rng = Rng(seed);
    let tilt: f64 = a[3].parse().unwrap();
    let mut engine = Engine::new("wide_v2".parse().unwrap()).unwrap();
    let mut scorer = Pilot::new(false);
    let rules = std::rc::Rc::new(Ruleset::jstris_180());
    let mut pop: Vec<_> = (0..n)
        .map(|root| fresh(&rules, rng.next(), root))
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
                tilt * (note(x, &mut scorer) - 0.61 * to as f64)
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
    for x in &mut pop {
        while x.active() && (x.locks as usize) < END {
            x.step(&mut engine);
        }
        if x.dug == 100 {
            let mass = norm * (-x.h).exp() / n as f64;
            println!("{}", json!({"seed": seed, "root": x.root, "locks": x.locks, "mass": mass, "trail": x.trail}));
        }
    }
    eprintln!("{} min ess {:.1} fast {:.1e}", seed, ess.iter().cloned().fold(1e9, f64::min), mids.last().unwrap());
}
