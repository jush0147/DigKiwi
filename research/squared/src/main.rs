//! newton PIECES WINDOW HOLES: what is left of a player's loss after it has tried every first lock out by itself? Exact small games.
//! For players from nearly perfect to rough: the loss per lock against the best player, after exact tryouts once and twice, and
//! after tryouts that stop 1, 2, 4 or 8 locks later and read the player's own word there.
#[allow(dead_code)]
#[path = "../../optimality_gap/model/src/game.rs"]
mod game;
#[allow(dead_code)]
#[path = "../../optimality_gap/model/src/play.rs"]
mod play;
#[allow(dead_code)]
#[path = "../../optimality_gap/model/src/search.rs"]
mod search;
#[allow(dead_code)]
#[path = "../../optimality_gap/model/src/solve.rs"]
mod solve;
use game::*;
use play::*;
use search::*;
use solve::*;

const TOL: f32 = 3e-5;
const DUG: u32 = 1 << 31;
const LOST: u32 = 1 << 30;
fn unit(g: &Game) -> usize {
    g.holes.len() * P * g.full.len()
}
fn state(g: &Game, i: usize) -> State {
    let nf = g.full.len();
    State { cap: i / unit(g), holes: i % unit(g) / nf / P, hand: i / nf % P, full: i % nf }
}
fn doors(g: &Game, cap: usize, holes: usize, hand: usize, full: usize, mut f: impl FnMut(u32)) {
    let (p, cur) = (g.drop[full] as usize, g.full[full].line[0] as usize);
    let mut any = false;
    for (piece, keep) in [(cur, hand), (hand, cur)] {
        for &(c, d) in g.at(cap, g.holes[holes][0] as usize, piece) {
            any = true;
            f(if d { g.u1(c as usize, g.tail[holes] as usize, keep, p) as u32 | DUG } else { g.u0(c as usize, holes, keep, p) as u32 })
        }
        if cur == hand {
            break;
        }
    }
    if !any {
        f(g.u0(0, holes, hand, p) as u32 | LOST)
    }
}
/// The worth of every position in rows, up to a constant: before the lock, and after it with the reveal still to come.
struct Value {
    v: Vec<f32>,
    kept: Vec<f32>,
    dug: Vec<f32>,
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
        parallel(&mut self.kept, P * np, |i, out| for hand in 0..P {
            let row = &v[(i * P + hand) * nf..][..nf];
            for (p, x) in out[hand * np..][..np].iter_mut().enumerate() {
                let d = &g.draw[p];
                *x = d.iter().map(|d| row[d.1 as usize]).sum::<f32>() / d.len() as f32
            }
        });
        let kept = &self.kept;
        parallel(&mut self.dug, P * np, |i, out| {
            let fill = &g.fill[i % nt];
            for (j, x) in out.iter_mut().enumerate() {
                *x = fill.iter().map(|&h| kept[((i / nt) * nh + h as usize) * P * np + j]).sum::<f32>() / fill.len() as f32
            }
        });
    }
    fn worth(&self, door: u32) -> f32 {
        let i = (door & !(DUG | LOST)) as usize;
        if door & DUG != 0 { 1. + self.dug[i] } else if door & LOST != 0 { self.kept[i] - RESET } else { self.kept[i] }
    }
    fn best(&self, g: &Game, i: usize) -> (f32, u32) {
        let s = state(g, i);
        let mut top = (f32::MIN, 0);
        doors(g, s.cap, s.holes, s.hand, s.full, |d| {
            let w = self.worth(d);
            if w > top.0 {
                top = (w, d)
            }
        });
        top
    }
    fn player(&self, g: &Game) -> Vec<u32> {
        let mut out = vec![0u32; self.v.len()];
        parallel(&mut out, unit(g), |cap, out| for (i, x) in out.iter_mut().enumerate() {
            *x = self.best(g, cap * unit(g) + i).1
        });
        out
    }
    /// One more lock in front, by `player` or by the best choice.
    fn lock(&self, g: &Game, player: Option<&[u32]>) -> Self {
        let mut w = vec![0f32; self.v.len()];
        parallel(&mut w, unit(g), |cap, out| for (i, x) in out.iter_mut().enumerate() {
            let i = cap * unit(g) + i;
            *x = player.map_or_else(|| self.best(g, i).0, |p| self.worth(p[i]))
        });
        let m = w[0];
        w.iter_mut().for_each(|x| *x -= m);
        Self::new(g, w)
    }
    /// Rows per lock of a fixed player, or of the best one, with the values that go with it.
    fn settle(&mut self, g: &Game, player: Option<&[u32]>) -> f64 {
        let mut rate = 0f64;
        for sweep in 0.. {
            let range = std::sync::Mutex::new((f32::MAX, f32::MIN));
            let mut v = std::mem::take(&mut self.v);
            parallel(&mut v, unit(g), |cap, out| {
                let (mut lo, mut hi) = (f32::MAX, f32::MIN);
                for (i, y) in out.iter_mut().enumerate() {
                    let i = cap * unit(g) + i;
                    let d = player.map_or_else(|| self.best(g, i).0, |p| self.worth(p[i])) - *y;
                    lo = lo.min(d);
                    hi = hi.max(d);
                    *y += 0.7 * (d - rate as f32)
                }
                let mut r = range.lock().unwrap();
                *r = (r.0.min(lo), r.1.max(hi))
            });
            self.v = v;
            self.close(g);
            let (lo, hi) = range.into_inner().unwrap();
            rate = (lo as f64 + hi as f64) / 2.;
            if hi - lo < TOL || sweep > 2000 {
                break;
            }
        }
        rate
    }
}
/// Rows per lock that `player` gives up against the best one, on the boards it meets itself, with a standard error over 16 walks.
fn loss(g: &Game, player: &[u32], best: &Value) -> (f64, f64) {
    const LOCKS: usize = 200_000;
    let mut parts = vec![0f64; 16];
    let (nh, nt, nf, np) = (g.holes.len(), g.tails.len(), g.full.len(), g.post.len());
    parallel(&mut parts, 1, |k, out| {
        let mut rng = Rng(77 + k as u64);
        let mut s = State { cap: 0, holes: rng.below(nh), hand: 0, full: rng.below(nf) };
        for t in 0..LOCKS + 200 {
            let i = ((s.cap * nh + s.holes) * P + s.hand) * nf + s.full;
            let door = player[i];
            if t >= 200 {
                out[0] += (best.best(g, i).0 - best.worth(door)) as f64 / LOCKS as f64
            }
            let at = (door & !(DUG | LOST)) as usize;
            let (p, at) = (at % np, at / np);
            s.hand = at % P;
            let at = at / P;
            if door & DUG != 0 {
                s.cap = at / nt;
                let h = &g.fill[at % nt];
                s.holes = h[rng.below(h.len())] as usize
            } else {
                s.cap = at / nh;
                s.holes = at % nh
            }
            let d = &g.draw[p];
            s.full = d[rng.below(d.len())].1 as usize
        }
    });
    let m = parts.iter().sum::<f64>() / 16.;
    (m, (parts.iter().map(|x| (x - m).powi(2)).sum::<f64>() / 240.).sqrt())
}
fn main() {
    let a: Vec<String> = std::env::args().skip(1).collect();
    let g = &Game::new(&a[0], a[1].parse().unwrap(), a[2].parse().unwrap());
    let clock = std::time::Instant::now();
    let n = g.caps.len() * unit(g);
    let mut top = Value::new(g, vec![0.; n]);
    let rate = top.settle(g, None);
    let s = &Solution { rate, kept: top.kept.clone(), dug: top.dug.clone() };
    eprintln!("{n} positions, best rate {rate:.5}, {:?}", clock.elapsed());
    let leaf = Leaf::fit(g, &Leaf::exact(g, s), &visits(g, s), 2).0;
    let rough: Vec<f32> = (0..n).map(|i| { let s = state(g, i); leaf.at(s.cap, s.hand, [g.holes[s.holes][0] as usize, g.holes[s.holes][1.min(g.k - 1)] as usize]) }).collect();
    println!("game,family,size,tryout,loss,se,rate");
    let show = |family: &str, size: f32, what: &str, player: &[u32]| {
        let (m, e) = loss(g, player, &top);
        println!("{},{family},{size},{what},{m:.7},{e:.7},{rate:.5}", a[0]);
        m
    };
    let mut study = |family: &str, size: f32, word: Value| {
        let own = word.player(g);
        show(family, size, "none", &own);
        // Tryouts that stop early and read the word.
        let mut x = word.lock(g, Some(&own));
        for k in 1..=8 {
            if [1, 2, 4, 8].contains(&k) {
                show(family, size, &k.to_string(), &x.player(g));
            }
            x = x.lock(g, Some(&own))
        }
        // To the end, once and twice.
        x.settle(g, Some(&own));
        let once = x.player(g);
        show(family, size, "all", &once);
        x.settle(g, Some(&once));
        show(family, size, "twice", &x.player(g));
        eprintln!("{family} {size} {:?}", clock.elapsed())
    };
    for l in [0.1f32, 0.2, 0.35, 0.5, 0.75, 1.] {
        study("mix", l, Value::new(g, top.v.iter().zip(&rough).map(|(x, y)| (1. - l) * x + l * y).collect()))
    }
    for e in [0.05f32, 0.1, 0.2, 0.4, 0.8] {
        let mut rng = Rng(5);
        let mut normal = || (0..12).map(|_| rng.below(1 << 20) as f32 / (1 << 20) as f32).sum::<f32>() - 6.;
        // One error for each board, Hold and row of holes, whatever the pieces: an average over the reveal cannot take it off.
        let nf = g.full.len();
        let off: Vec<f32> = (0..n / nf).map(|_| normal()).collect();
        study("noise", e, Value::new(g, top.v.iter().enumerate().map(|(i, x)| x + e * off[i / nf]).collect()))
    }
    let mut deep = Value::new(g, rough.clone());
    for k in 1..=4 {
        deep = deep.lock(g, None);
        study("deep", k as f32, Value::new(g, deep.v.clone()))
    }
}
