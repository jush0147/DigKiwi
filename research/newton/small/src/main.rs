//! newton PIECES [WINDOW HOLES]: can a player tell how far it is from the best one, from nothing but its own play?
//!
//! For any player, (best rate) - (its rate) is the mean, over the boards the BEST player meets, of what
//! that player would lose by its own next lock if it played every later lock itself. The mean of the
//! same slip over the boards the player itself meets is something that can be measured in the real game.
//! Here both are exact, but for the walk that averages them.
#[allow(dead_code)]
#[path = "../../../optimality_gap/model/src/game.rs"]
mod game;
#[allow(dead_code)]
#[path = "../../../optimality_gap/model/src/play.rs"]
mod play;
#[allow(dead_code)]
#[path = "../../../optimality_gap/model/src/search.rs"]
mod search;
#[allow(dead_code)]
#[path = "../../../optimality_gap/model/src/solve.rs"]
mod solve;
use game::*;
use play::*;
use search::*;
use solve::*;

/// A value for every public position, and its mean before the reveal.
struct Value {
    v: Vec<f32>,
    kept: Vec<f32>,
    dug: Vec<f32>,
}
const DUG: u32 = 1 << 31;
const LOST: u32 = 1 << 30;
fn unit(g: &Game) -> usize {
    g.holes.len() * P * g.full.len()
}
fn state(g: &Game, i: usize) -> State {
    let nf = g.full.len();
    State { cap: i / unit(g), holes: i % unit(g) / nf / P, hand: i / nf % P, full: i % nf }
}
fn index(g: &Game, s: &State) -> usize {
    ((s.cap * g.holes.len() + s.holes) * P + s.hand) * g.full.len() + s.full
}
/// Where every lock leads: an index into `dug` or `kept`.
fn doors(g: &Game, s: &State) -> Vec<u32> {
    let p = g.drop[s.full] as usize;
    let a: Vec<u32> = s.acts(g).into_iter().map(|a| {
        let (c, d, keep) = s.after(g, a);
        if d { g.u1(c, g.tail[s.holes] as usize, keep, p) as u32 | DUG } else { g.u0(c, s.holes, keep, p) as u32 }
    }).collect();
    if a.is_empty() { vec![g.u0(0, s.holes, s.hand, p) as u32 | LOST] } else { a }
}
impl Value {
    fn new(g: &Game, v: Vec<f32>) -> Self {
        let mut x = Self { v, kept: vec![0.; g.caps.len() * g.holes.len() * P * g.post.len()], dug: vec![0.; g.caps.len() * g.tails.len() * P * g.post.len()] };
        x.close(g);
        x
    }
    fn close(&mut self, g: &Game) {
        let (nh, nt, nf, np) = (g.holes.len(), g.tails.len(), g.full.len(), g.post.len());
        let v = &self.v;
        parallel(&mut self.kept, P * np, |i, out| {
            for (j, x) in out.iter_mut().enumerate() {
                let row = &v[(i * P + j / np) * nf..][..nf];
                let d = &g.draw[j % np];
                *x = d.iter().map(|d| row[d.1 as usize]).sum::<f32>() / d.len() as f32
            }
        });
        let kept = &self.kept;
        parallel(&mut self.dug, P * np, |i, out| {
            out.fill(0.);
            for &h in &g.fill[i % nt] {
                let from = &kept[((i / nt) * nh + h as usize) * P * np..][..P * np];
                for (x, y) in out.iter_mut().zip(from) {
                    *x += y / (W - 1) as f32
                }
            }
        });
    }
    fn worth(&self, door: u32) -> f32 {
        let i = (door & !(DUG | LOST)) as usize;
        if door & DUG != 0 { 1. + self.dug[i] } else if door & LOST != 0 { self.kept[i] - RESET } else { self.kept[i] }
    }
    /// The lock that a player takes who believes this value.
    fn player(&self, g: &Game) -> Vec<u32> {
        let mut out = vec![0u32; self.v.len()];
        parallel(&mut out, unit(g), |cap, out| for (i, x) in out.iter_mut().enumerate() {
            *x = doors(g, &state(g, cap * unit(g) + i)).into_iter().max_by(|a, b| self.worth(*a).total_cmp(&self.worth(*b))).unwrap()
        });
        out
    }
    /// One more lock of honest lookahead.
    fn deepen(&self, g: &Game) -> Self {
        let mut v = vec![0f32; self.v.len()];
        parallel(&mut v, unit(g), |cap, out| for (i, x) in out.iter_mut().enumerate() {
            *x = doors(g, &state(g, cap * unit(g) + i)).into_iter().map(|a| self.worth(a)).fold(f32::MIN, f32::max)
        });
        Self::new(g, v)
    }
}
/// The rate of a player and what every position is worth to it.
fn price(g: &Game, player: &[u32]) -> (f64, Value) {
    let mut x = Value::new(g, vec![0.; player.len()]);
    let mut rate = 0f64;
    for sweep in 0.. {
        let range = std::sync::Mutex::new((f32::MAX, f32::MIN));
        let mut v = std::mem::take(&mut x.v);
        parallel(&mut v, unit(g), |cap, out| {
            let (mut lo, mut hi) = (f32::MAX, f32::MIN);
            for (i, y) in out.iter_mut().enumerate() {
                let d = x.worth(player[cap * unit(g) + i]) - *y;
                lo = lo.min(d);
                hi = hi.max(d);
                *y += 0.6 * (d - rate as f32)
            }
            let mut r = range.lock().unwrap();
            *r = (r.0.min(lo), r.1.max(hi))
        });
        x.v = v;
        x.close(g);
        let (lo, hi) = range.into_inner().unwrap();
        rate = (lo as f64 + hi as f64) / 2.;
        if hi - lo < 1e-4 || sweep > 3000 {
            break;
        }
    }
    (rate, x)
}
/// Mean of `f` over the boards a player meets, with its standard error over 16 walks.
fn walk(g: &Game, player: &[u32], f: impl Fn(usize) -> f32 + Sync) -> (f64, f64) {
    let mut parts = vec![0f64; 16];
    const LOCKS: usize = 250_000;
    parallel(&mut parts, 1, |k, out| {
        let mut rng = Rng(77 + k as u64);
        let mut s = State { cap: 0, holes: rng.below(g.holes.len()), hand: 0, full: rng.below(g.full.len()) };
        for t in 0..LOCKS + 100 {
            let i = index(g, &s);
            if t >= 100 {
                out[0] += f(i) as f64 / LOCKS as f64
            }
            let door = player[i];
            let at = (door & !(DUG | LOST)) as usize / g.post.len();
            s.hand = at % P;
            let at = at / P;
            if door & DUG != 0 {
                s.cap = at / g.tails.len();
                let h = &g.fill[at % g.tails.len()];
                s.holes = h[rng.below(h.len())] as usize
            } else {
                s.cap = at / g.holes.len()
            }
            let d = &g.draw[g.drop[s.full] as usize];
            s.full = d[rng.below(d.len())].1 as usize
        }
    });
    let m = parts.iter().sum::<f64>() / 16.;
    (m, (parts.iter().map(|x| (x - m).powi(2)).sum::<f64>() / 240.).sqrt())
}
fn main() {
    let a: Vec<String> = std::env::args().skip(1).collect();
    let n = |i: usize| a.get(i).map_or(2, |x| x.parse::<usize>().unwrap());
    let g = &Game::new(&a[0], n(1), n(2));
    let s = &solve(g, 1e-4);
    let mut truth = Value::new(g, vec![0.; g.caps.len() * unit(g)]);
    truth.kept = s.kept.clone();
    truth.dug = s.dug.clone();
    let best = truth.player(g);
    eprintln!("{} positions, best rate {:.5}", best.len(), s.rate);
    let seen = visits(g, s);
    let exact = Leaf::exact(g, s);
    println!("game,leaf,ahead,loss,slip_own_boards,se,gain_of_one_repair,slip_best_boards,se,loss_after_repair");
    for (name, level) in [("cells", 0), ("flux", 1), ("rich", 2)] {
        let leaf = Leaf::fit(g, &exact, &seen, level).0;
        let v = (0..best.len()).map(|i| { let s = state(g, i); leaf.at(s.cap, s.hand, [g.holes[s.holes][0] as usize, g.holes[s.holes][1] as usize]) }).collect();
        let mut v = Value::new(g, v);
        for ahead in 0..=3 {
            let player = v.player(g);
            let (rate, worth) = price(g, &player);
            let better = worth.player(g);
            let slip = |i: usize| worth.worth(better[i]) - worth.worth(player[i]);
            let (own, own_se) = walk(g, &player, slip);
            let (gain, _) = walk(g, &better, slip);
            let (top, top_se) = walk(g, &best, slip);
            let p = 100. / s.rate;
            println!("{},{name},{ahead},{:.3},{:.3},{:.3},{:.3},{:.3},{:.3},{:.3}", a[0], (s.rate - rate) * p, own * p, own_se * p, gain * p, top * p, top_se * p, (s.rate - rate - gain) * p);
            if ahead < 3 {
                v = v.deepen(g)
            }
        }
    }
}
