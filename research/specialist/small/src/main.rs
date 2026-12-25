//! specialist PIECES WINDOW HOLES THETA..: how much better than the best player on average can a player be that only wants extreme luck?
//!
//! Every row counts e^theta. theta -> 0 is the mean, a large theta only cares for the luckiest games.
//! All growth rates are exact up to TOL per lock. Only the means over boards use walks.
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
fn index(g: &Game, s: &State) -> usize {
    ((s.cap * g.holes.len() + s.holes) * P + s.hand) * g.full.len() + s.full
}
/// Calls `f` with every place a lock can lead to: an index into `dug` or `kept`.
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
/// Log of the luck-weighted worth of every position, before and after the reveal. With t = 0 the plain mean.
struct Value {
    t: f32,
    v: Vec<f32>,
    kept: Vec<f32>,
    dug: Vec<f32>,
}
impl Value {
    fn new(g: &Game, t: f32, v: Vec<f32>) -> Self {
        let mut x = Self { t, v, kept: vec![0.; g.caps.len() * g.holes.len() * P * g.post.len()], dug: vec![0.; g.caps.len() * g.tails.len() * P * g.post.len()] };
        x.close(g);
        x
    }
    fn close(&mut self, g: &Game) {
        let (nh, nt, nf, np, t) = (g.holes.len(), g.tails.len(), g.full.len(), g.post.len(), self.t);
        let v = &self.v;
        parallel(&mut self.kept, P * np, |i, out| {
            let mut e = vec![0f32; nf];
            for hand in 0..P {
                let row = &v[(i * P + hand) * nf..][..nf];
                let top = if t > 0. { row.iter().fold(f32::MIN, |a, b| a.max(*b)) } else { 0. };
                for (e, x) in e.iter_mut().zip(row) {
                    *e = if t > 0. { (x - top).exp() } else { *x }
                }
                for (p, x) in out[hand * np..][..np].iter_mut().enumerate() {
                    let d = &g.draw[p];
                    let m = d.iter().map(|d| e[d.1 as usize]).sum::<f32>() / d.len() as f32;
                    *x = if t > 0. { top + m.ln() } else { m }
                }
            }
        });
        let kept = &self.kept;
        parallel(&mut self.dug, P * np, |i, out| {
            let fill = &g.fill[i % nt];
            for (j, x) in out.iter_mut().enumerate() {
                let from = fill.iter().map(|&h| kept[((i / nt) * nh + h as usize) * P * np + j]);
                *x = if t > 0. {
                    let top = from.clone().fold(f32::MIN, f32::max);
                    top + (from.map(|x| (x - top).exp()).sum::<f32>() / fill.len() as f32).ln()
                } else {
                    from.sum::<f32>() / fill.len() as f32
                }
            }
        });
    }
    fn worth(&self, door: u32) -> f32 {
        let i = (door & !(DUG | LOST)) as usize;
        let row = if self.t > 0. { self.t } else { 1. };
        if door & DUG != 0 { row + self.dug[i] } else if door & LOST != 0 { self.kept[i] - RESET * row } else { self.kept[i] }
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
    /// Growth per lock of a fixed player, or of the best one, starting from the values at hand.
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
            if hi - lo < TOL * self.t.max(1.) || sweep > 2000 {
                eprintln!("  theta {} sweeps {sweep} growth in [{lo:.6}, {hi:.6}]", self.t);
                break;
            }
        }
        rate
    }
    /// The same values for another theta, as a start.
    fn retune(&self, g: &Game, t: f32) -> Self {
        let k = t / if self.t > 0. { self.t } else { 1. };
        Self::new(g, t, self.v.iter().map(|x| x * k).collect())
    }
}
/// Mean over the boards that `player` meets when luck is weighted by `luck`, with a standard error over 16 walks. Also its rows per lock there.
fn walk(g: &Game, player: &[u32], luck: &Value, f: impl Fn(usize) -> f32 + Sync) -> (f64, f64, f64) {
    const LOCKS: usize = 200_000;
    let mut parts = vec![(0f64, 0f64); 16];
    let (nh, nt, nf, np) = (g.holes.len(), g.tails.len(), g.full.len(), g.post.len());
    let pick = |rng: &mut Rng, w: &mut Vec<f32>| -> usize {
        let top = w.iter().fold(f32::MIN, |a, b| a.max(*b));
        w.iter_mut().for_each(|x| *x = if luck.t > 0. { (*x - top).exp() } else { 1. });
        let mut u = rng.below(1 << 24) as f32 / (1 << 24) as f32 * w.iter().sum::<f32>();
        for (i, x) in w.iter().enumerate() {
            u -= x;
            if u < 0. {
                return i;
            }
        }
        w.len() - 1
    };
    parallel(&mut parts, 1, |k, out| {
        let mut rng = Rng(77 + k as u64);
        let mut s = State { cap: 0, holes: rng.below(nh), hand: 0, full: rng.below(nf) };
        let mut w = vec![];
        for t in 0..LOCKS + 200 {
            let i = index(g, &s);
            let door = player[i];
            if t >= 200 {
                out[0].0 += f(i) as f64 / LOCKS as f64;
                out[0].1 += (door >> 31) as f64 / LOCKS as f64
            }
            let at = (door & !(DUG | LOST)) as usize;
            let (p, at) = (at % np, at / np);
            s.hand = at % P;
            let at = at / P;
            if door & DUG != 0 {
                s.cap = at / nt;
                let h = &g.fill[at % nt];
                w.clear();
                w.extend(h.iter().map(|&h| luck.kept[((s.cap * nh + h as usize) * P + s.hand) * np + p]));
                s.holes = h[pick(&mut rng, &mut w)] as usize
            } else {
                s.cap = at / nh;
                s.holes = at % nh
            }
            let d = &g.draw[p];
            w.clear();
            w.extend(d.iter().map(|d| luck.v[((s.cap * nh + s.holes) * P + s.hand) * nf + d.1 as usize]));
            s.full = d[pick(&mut rng, &mut w)].1 as usize
        }
    });
    let (m, r) = parts.iter().fold((0., 0.), |a, x| (a.0 + x.0 / 16., a.1 + x.1 / 16.));
    (m, (parts.iter().map(|x| (x.0 - m).powi(2)).sum::<f64>() / 240.).sqrt(), r)
}
fn main() {
    let a: Vec<String> = std::env::args().skip(1).collect();
    let g = &Game::new(&a[0], a[1].parse().unwrap(), a[2].parse().unwrap());
    let thetas: Vec<f32> = a[3..].iter().map(|x| x.parse().unwrap()).collect();
    let clock = std::time::Instant::now();
    let mut mean = Value::new(g, 0., vec![0.; g.caps.len() * unit(g)]);
    let rate = mean.settle(g, None);
    let on_average = mean.player(g);
    let s = &Solution { rate, kept: mean.kept.clone(), dug: mean.dug.clone() };
    eprintln!("{} positions, best rate {:.5}, {:?}", on_average.len(), s.rate, clock.elapsed());
    // A player that is off the best one by a coarse guess of the value, as real players are.
    let seen = visits(g, s);
    let leaf = Leaf::fit(g, &Leaf::exact(g, s), &seen, 2).0;
    let mut v = Value::new(g, 0., (0..on_average.len()).map(|i| { let s = state(g, i); leaf.at(s.cap, s.hand, [g.holes[s.holes][0] as usize, g.holes[s.holes][1.min(g.k - 1)] as usize]) }).collect());
    for _ in 0..2 {
        let mut w = vec![0f32; v.v.len()];
        parallel(&mut w, unit(g), |cap, out| for (i, x) in out.iter_mut().enumerate() { *x = v.best(g, cap * unit(g) + i).0 });
        v = Value::new(g, 0., w)
    }
    let rough = v.player(g);
    drop(v);
    println!("game,window,holes,theta,player,growth,mean_rate,lucky_rate,slip_own_lucky_boards,se,slip_best_lucky_boards,se");
    let mut top = mean.retune(g, thetas[0]);
    for &t in &thetas {
        if top.t != t {
            top = top.retune(g, t)
        }
        let best = top.settle(g, None);
        let specialist = top.player(g);
        let tilted = mean.retune(g, t).player(g);
        for (name, player) in [("specialist", &specialist), ("mean", &on_average), ("mean_value_lucky_choice", &tilted), ("rough", &rough)] {
            let mut own = top.retune(g, t);
            let growth = if name == "specialist" { best } else { own.settle(g, Some(player)) };
            let slip = |i: usize| own.best(g, i).0 - own.worth(player[i]);
            let (o, ose, lucky) = walk(g, player, &own, slip);
            let (b, bse, _) = walk(g, &specialist, &top, slip);
            let (_, _, plain) = walk(g, player, &mean, |_| 0.);
            println!("{},{},{},{t},{name},{growth:.6},{plain:.5},{lucky:.5},{o:.6},{ose:.6},{b:.6},{bse:.6}", a[0], a[1], a[2])
        }
        eprintln!("theta {t} done, {:?}", clock.elapsed());
    }
}
