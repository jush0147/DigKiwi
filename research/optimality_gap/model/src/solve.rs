//! Relative value iteration for the largest long-run rate of rows per lock.
use crate::game::*;

pub const THREADS: usize = 4;
/// Rows lost when no piece in hand can be placed below the ceiling.
pub const RESET: f32 = 4.;
const DAMP: f32 = 0.6;

pub struct Solution {
    pub rate: f64,
    /// Value after a lock and its refill, before the next piece is shown.
    /// Indexed by cap, holes, hand, post. The dug table drops the first hole.
    pub kept: Vec<f32>,
    pub dug: Vec<f32>,
}
impl Game {
    #[inline(always)]
    pub fn u0(&self, cap: usize, holes: usize, hand: usize, post: usize) -> usize {
        ((cap * self.holes.len() + holes) * P + hand) * self.post.len() + post
    }
    #[inline(always)]
    pub fn u1(&self, cap: usize, tail: usize, hand: usize, post: usize) -> usize {
        ((cap * self.tails.len() + tail) * P + hand) * self.post.len() + post
    }
}
pub fn parallel<T: Send>(out: &mut [T], unit: usize, f: impl Fn(usize, &mut [T]) + Sync) {
    let n = out.len() / unit;
    let step = n.div_ceil(THREADS * 8);
    let jobs = std::sync::Mutex::new(out.chunks_mut(step * unit).enumerate());
    std::thread::scope(|s| {
        for _ in 0..THREADS {
            s.spawn(|| loop {
                let Some((i, chunk)) = jobs.lock().unwrap().next() else { break };
                for (j, x) in chunk.chunks_mut(unit).enumerate() {
                    f(i * step + j, x)
                }
            });
        }
    });
}
pub fn solve(g: &Game, tolerance: f32) -> Solution {
    let (nc, nh, nt, nf, np) = (g.caps.len(), g.holes.len(), g.tails.len(), g.full.len(), g.post.len());
    let unit = nh * P * nf;
    let mut v = vec![0f32; nc * unit];
    let mut s = Solution { rate: 0., kept: vec![0.; nc * nh * P * np], dug: vec![0.; nc * nt * P * np] };
    // Windows that share a Current piece differ only in what follows.
    let by: Vec<Vec<(usize, usize)>> = (0..P).map(|c| (0..nf).filter(|&i| g.full[i].line[0] as usize == c).map(|i| (i, g.drop[i] as usize)).collect()).collect();
    for sweep in 0.. {
        let (kept, dug, rate) = (&s.kept, &s.dug, s.rate as f32);
        let range = std::sync::Mutex::new((f32::MAX, f32::MIN));
        parallel(&mut v, unit, |cap, v| {
            let (mut lo, mut hi) = (f32::MAX, f32::MIN);
            let mut best = vec![0f32; nf];
            for holes in 0..nh {
                let hole = g.holes[holes][0] as usize;
                let tail = g.tail[holes] as usize;
                for hand in 0..P {
                    best.fill(f32::MIN);
                    for cur in 0..P {
                        for (piece, keep) in [(cur, hand), (hand, cur)] {
                            for &(c, d) in g.at(cap, hole, piece) {
                                let (r, u) = if d {
                                    let i = g.u1(c as usize, tail, keep, 0);
                                    (1., &dug[i..i + np])
                                } else {
                                    let i = g.u0(c as usize, holes, keep, 0);
                                    (0., &kept[i..i + np])
                                };
                                for &(i, p) in &by[cur] {
                                    best[i] = best[i].max(r + u[p])
                                }
                            }
                            if cur == hand {
                                break;
                            }
                        }
                    }
                    let i = g.u0(0, holes, hand, 0);
                    let row = &mut v[(holes * P + hand) * nf..][..nf];
                    for (j, x) in row.iter_mut().enumerate() {
                        let b = if best[j] == f32::MIN { kept[i + g.drop[j] as usize] - RESET } else { best[j] };
                        let delta = b - *x;
                        lo = lo.min(delta);
                        hi = hi.max(delta);
                        *x += DAMP * (delta - rate);
                    }
                }
            }
            let mut r = range.lock().unwrap();
            *r = (r.0.min(lo), r.1.max(hi));
        });
        // Keep values near zero without a second pass.
        let (lo, hi) = range.into_inner().unwrap();
        s.rate = (lo as f64 + hi as f64) / 2.;
        let v = &v;
        parallel(&mut s.kept, P * np, |i, out| {
            for hand in 0..P {
                let row = &v[(i * P + hand) * nf..][..nf];
                for (p, x) in out[hand * np..][..np].iter_mut().enumerate() {
                    *x = g.draw[p].iter().map(|d| row[d.1 as usize]).sum::<f32>() / g.draw[p].len() as f32
                }
            }
        });
        let kept = &s.kept;
        parallel(&mut s.dug, P * np, |i, out| {
            let (cap, tail) = (i / nt, i % nt);
            out.fill(0.);
            for &h in &g.fill[tail] {
                let from = &kept[g.u0(cap, h as usize, 0, 0)..][..P * np];
                for (x, y) in out.iter_mut().zip(from) {
                    *x += y / (W - 1) as f32
                }
            }
        });
        if sweep % 20 == 0 || hi - lo < tolerance {
            eprintln!("sweep {sweep} rate in [{lo:.6}, {hi:.6}]")
        }
        if hi - lo < tolerance || sweep > 2000 {
            return s;
        }
    }
    unreachable!()
}
