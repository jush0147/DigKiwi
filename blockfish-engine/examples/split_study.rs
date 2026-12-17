//! Offline rare-event estimator. Produces weighted estimates, never a
//! qualifying seed, input trace, or choice of action for an actual game.
use block_stacker::{Config, Ruleset, Stacker};
use blockfish::{
    ai::{self, fast::idx_to_color, BagTracker, GameContext},
    Input, StackerExt,
};
use serde_json::json;

#[path = "support/contest.rs"]
mod contest;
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
    bag: BagTracker,
    d: u16,
    h: f64,
    root: usize,
    mask: u8,
    dead: bool,
    dig_at: Vec<usize>,
}
impl Particle {
    fn ctx(&self) -> GameContext {
        GameContext {
            garbage_rows: Some(self.st.garbage_rows() as u16),
            remaining_garbage: Some(100 - self.d),
            next_bag_mask: Some(self.mask),
        }
    }
    fn observe(&mut self) {
        let s = self.st.snapshot().unwrap();
        self.mask = self.bag.observe(s.hold, &s.queue);
    }
    fn branch(&mut self, rng: &mut Rng) {
        if self.dead || self.d == 100 {
            return;
        }
        let residual = (0..7)
            .filter(|&i| self.mask & (1 << i) != 0)
            .map(|i| idx_to_color(i).as_char())
            .collect();
        self.st.resample_unseen(rng.next(), rng.next(), residual);
    }
}
fn main() {
    let args: Vec<_> = std::env::args().skip(1).collect();
    let seed = args[0].parse::<u64>().unwrap();
    let n = args[1].parse::<usize>().unwrap();
    let tilt = args[2].parse::<f64>().unwrap();
    let mut player = contest::Player::new(&args[3]);
    assert!(n >= 2 && (0.0..=2.5).contains(&tilt));
    let rules = std::rc::Rc::new(Ruleset::jstris_180());
    let mut rng = Rng(seed);
    let mut pop: Vec<_> = (0..n)
        .map(|root| {
            let mut x = Particle {
                st: Stacker::new(rules.clone(), Config::jstris_100l(Some(rng.next()))),
                bag: BagTracker::new(),
                d: 0,
                h: 0.,
                root,
                mask: 127,
                dead: false,
                dig_at: Vec::new(),
            };
            x.observe();
            x
        })
        .collect();
    let mut norm = 1.;
    let mut from = 0;
    let start = ai::zero_profile::cpu_us();
    for to in (7..=147).step_by(7).chain([161]) {
        // Potential H = exp(tilt*(score - 0.61*locks)), H_0=H_161=1.
        // Multiply the normalizer by mean H_new/H_parent before resampling.
        // At a checkpoint divide each mass by H_new to undo the change of measure.
        let mut weights = vec![];
        let mut counters = [0usize; 101];
        let mut families = vec![0; n];
        let mut est = [0.; 101];
        let mut winners = vec![];
        for x in &mut pop {
            for p in from..to {
                if x.dead || x.d == 100 {
                    break;
                }
                let s = x.st.snapshot().unwrap();
                let Some((_, mut keys, _, _)) = player.decide(&s, x.ctx(), p) else {
                    x.dead = true;
                    break;
                };
                assert_eq!(keys.pop(), Some(Input::HD));
                x.st.run(keys);
                let dug = x.st.hard_drop().1;
                assert!(dug <= 1);
                if dug == 1 {
                    x.d += 1;
                    x.dig_at.push(p + 1);
                }
                if x.st.is_top_out() {
                    x.dead = true;
                    break;
                }
                if x.d < 100 {
                    x.observe()
                }
            }
            let potential = if x.dead {
                0.
            } else if x.d == 100 {
                100.
            } else if to == 161 {
                0.
            } else {
                player.progress(&x.st.snapshot().unwrap(), x.ctx())
            };
            let h = if to == 161 || x.dead {
                0.
            } else {
                tilt * (potential - 0.61 * to as f64)
            };
            let w = if x.dead { 0. } else { (h - x.h).exp() };
            x.h = h;
            weights.push(w);
            if !x.dead {
                counters[x.d as usize] += 1;
                families[x.root] += 1;
                let mass = norm * w * (-h).exp() / n as f64;
                est[x.d as usize] += mass;
                if to == 161 && x.d == 100 {
                    // Sufficient statistics for session time gates, not game records.
                    winners.push(json!({"mass":mass,"dig_at":x.dig_at,"family":x.root}));
                }
            }
        }
        let sum = weights.iter().sum::<f64>();
        let ess = if sum == 0. {
            0.
        } else {
            sum * sum / weights.iter().map(|a| a * a).sum::<f64>()
        };
        norm *= sum / n as f64;
        let mean = pop.iter().map(|x| x.d as f64).sum::<f64>() / n as f64;
        println!(
            "{}",
            json!({"locks":to,"cpu_us":ai::zero_profile::cpu_us()-start,"mean":mean,"ess":ess,"norm":norm,"families":families.iter().filter(|&&n|n>0).count(),"hits":counters[100],"winners":winners,"check":est[(to*6+9)/10..].iter().sum::<f64>(),"p":est[100],"tail":(90..=100).map(|i|est[i..].iter().sum::<f64>()).collect::<Vec<_>>() })
        );
        if to == 161 || sum == 0. {
            break;
        }
        let mut next = vec![];
        let mut i = 0;
        let mut end = weights[i];
        let offset = rng.unit();
        // Systematic resampling. Only the unobserved suffix is replaced.
        for k in 0..n {
            let at = (k as f64 + offset) * sum / n as f64;
            while i + 1 < n && at >= end {
                i += 1;
                end += weights[i]
            }
            let mut child = pop[i].clone();
            child.branch(&mut rng);
            next.push(child)
        }
        pop = next;
        from = to;
    }
}

#[test]
fn suffix_resampling_preserves_public_state_and_residual_bag() {
    let mut rng = Rng(77);
    let st = Stacker::new(
        Ruleset::jstris_180().into(),
        Config::jstris_100l(Some(9811)),
    );
    let mut x = Particle {
        st,
        bag: BagTracker::new(),
        d: 0,
        h: 0.,
        root: 0,
        mask: 127,
        dead: false,
        dig_at: vec![],
    };
    x.observe();
    let mut player = contest::Player::new("kite");
    for turn in 0..16 {
        let s = x.st.snapshot().unwrap();
        for _ in 0..16 {
            let mut y = x.clone();
            y.branch(&mut rng);
            assert_eq!(y.st.snapshot(), Some(s.clone()));
            let bits = y.mask;
            let mut legally_possible = bits;
            for _ in 0..bits.count_ones().min(4) {
                y.st.hard_drop();
                let last = *y.st.next().last().unwrap();
                let bit = 1u8 << "IOTSZJL".find(last).unwrap();
                assert_ne!(legally_possible & bit, 0);
                legally_possible ^= bit;
            }
        }
        let (_, mut keys, _, _) = player.decide(&s, x.ctx(), turn).unwrap();
        keys.pop();
        x.st.run(keys);
        x.d += x.st.hard_drop().1 as u16;
        x.observe();
    }
}
