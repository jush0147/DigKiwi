//! An independent simulator, and the exact loss of any player that runs in it.
use crate::{game::*, solve::*};

#[derive(Clone)]
pub struct Rng(pub u64);
impl Rng {
    pub fn next(&mut self) -> u64 {
        self.0 = self.0.wrapping_add(0x9e3779b97f4a7c15);
        let mut x = self.0;
        x = (x ^ (x >> 30)).wrapping_mul(0xbf58476d1ce4e5b9);
        x = (x ^ (x >> 27)).wrapping_mul(0x94d049bb133111eb);
        x ^ (x >> 31)
    }
    pub fn below(&mut self, n: usize) -> usize {
        ((self.next() >> 32) * n as u64 >> 32) as usize
    }
}
#[derive(Clone, Copy, Debug)]
pub struct State {
    pub cap: usize,
    pub holes: usize,
    pub hand: usize,
    pub full: usize,
}
/// A lock: whether Hold was used, and which distinct result was chosen.
pub type Act = (bool, usize);

impl State {
    pub fn acts(&self, g: &Game) -> Vec<Act> {
        let hole = g.holes[self.holes][0] as usize;
        let cur = g.full[self.full].line[0] as usize;
        let mut a: Vec<Act> = (0..g.at(self.cap, hole, cur).len()).map(|i| (false, i)).collect();
        if cur != self.hand {
            a.extend((0..g.at(self.cap, hole, self.hand).len()).map(|i| (true, i)))
        }
        a
    }
    /// Cap, dug, hand after a lock.
    pub fn after(&self, g: &Game, a: Act) -> (usize, bool, usize) {
        let hole = g.holes[self.holes][0] as usize;
        let cur = g.full[self.full].line[0] as usize;
        let (piece, keep) = if a.0 { (self.hand, cur) } else { (cur, self.hand) };
        let (c, d) = g.at(self.cap, hole, piece)[a.1];
        (c as usize, d, keep)
    }
    pub fn worth(&self, g: &Game, s: &Solution, a: Act) -> f32 {
        let (c, d, keep) = self.after(g, a);
        let p = g.drop[self.full] as usize;
        if d { 1. + s.dug[g.u1(c, g.tail[self.holes] as usize, keep, p)] } else { s.kept[g.u0(c, self.holes, keep, p)] }
    }
    pub fn step(&mut self, g: &Game, a: Option<Act>, rng: &mut Rng) -> f64 {
        let (cap, dug, hand) = match a {
            Some(a) => self.after(g, a),
            None => (0, false, self.hand),
        };
        self.cap = cap;
        self.hand = hand;
        let draw = &g.draw[g.drop[self.full] as usize];
        self.full = draw[rng.below(draw.len())].1 as usize;
        if dug {
            let f = &g.fill[g.tail[self.holes] as usize];
            self.holes = f[rng.below(f.len())] as usize;
        }
        if a.is_none() { -RESET as f64 } else { dug as u8 as f64 }
    }
}
#[derive(Default, Clone, Copy)]
pub struct Score {
    pub locks: f64,
    pub rows: f64,
    pub loss: f64,
    pub resets: f64,
}
/// Loss is averaged along the player's own path, so luck cancels exactly.
pub fn play(g: &Game, s: &Solution, seed: u64, locks: usize, mut choose: impl FnMut(&State, &[Act], &mut Rng) -> Act) -> Score {
    let mut rng = Rng(seed);
    let mut st = State { cap: 0, holes: rng.below(g.holes.len()), hand: rng.below(P), full: rng.below(g.full.len()) };
    let mut out = Score::default();
    let mut think = Rng(seed ^ 0x5555);
    for i in 0..locks + 50 {
        let acts = st.acts(g);
        let mut a = None;
        let mut loss = 0.;
        if !acts.is_empty() {
            let pick = choose(&st, &acts, &mut think);
            let top = acts.iter().map(|&a| st.worth(g, s, a)).fold(f32::MIN, f32::max);
            loss = (top - st.worth(g, s, pick)) as f64;
            a = Some(pick)
        }
        let rows = st.step(g, a, &mut rng);
        if i >= 50 {
            out.locks += 1.;
            out.rows += rows;
            out.loss += loss;
            out.resets += a.is_none() as u8 as f64;
        }
    }
    out
}
