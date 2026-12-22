//! A small Kite: expand every public piece, then sampled futures, and score
//! each first lock by the mean over worlds of the best line that starts with it.
use crate::{game::*, play::*, solve::*};

const NONE: usize = W;
/// Leaf value by cap, hand and the next two holes, each possibly unknown.
#[derive(Clone)]
pub struct Leaf(pub Vec<f32>);
#[inline(always)]
fn slot(cap: usize, hand: usize, h: [usize; 2]) -> usize {
    ((cap * P + hand) * (W + 1) + h[0]) * (W + 1) + h[1]
}
impl Leaf {
    pub fn at(&self, cap: usize, hand: usize, h: [usize; 2]) -> f32 {
        self.0[slot(cap, hand, h)]
    }
    /// Fill in unknown holes by averaging the known ones.
    fn close(mut v: Vec<f32>, g: &Game) -> Self {
        for cap in 0..g.caps.len() {
            for hand in 0..P {
                for a in 0..W {
                    let s: f32 = (0..W).filter(|&b| b != a).map(|b| v[slot(cap, hand, [a, b])]).sum();
                    v[slot(cap, hand, [a, NONE])] = s / (W - 1) as f32;
                }
                let s: f32 = (0..W).map(|a| v[slot(cap, hand, [a, NONE])]).sum();
                v[slot(cap, hand, [NONE, NONE])] = s / W as f32;
            }
        }
        Leaf(v)
    }
    /// The exact value averaged over everything a leaf cannot see.
    pub fn exact(g: &Game, s: &Solution) -> Self {
        let np = g.post.len();
        let mut v = vec![0f32; g.caps.len() * P * (W + 1) * (W + 1)];
        parallel(&mut v, P * (W + 1) * (W + 1), |cap, out| {
            for (i, h) in g.holes.iter().enumerate() {
                for hand in 0..P {
                    let r = &s.kept[g.u0(cap, i, hand, 0)..][..np];
                    let n = g.holes.len() / (W * (W - 1));
                    out[slot(0, hand, [h[0] as usize, h[1] as usize])] += r.iter().sum::<f32>() / (np * n) as f32
                }
            }
        });
        Self::close(v, g)
    }
    /// Least squares on hand-made features, weighted by visits.
    pub fn fit(g: &Game, exact: &Leaf, visits: &[f32], level: usize) -> (Self, f64) {
        let keys: Vec<usize> = (0..visits.len()).filter(|&i| visits[i] > 0.).collect();
        let split = |i: usize| (i / ((W + 1) * (W + 1) * P), i / ((W + 1) * (W + 1)) % P, [i / (W + 1) % (W + 1), i % (W + 1)]);
        let n = features(0, 0, [0, 1], level).0;
        let mut a = vec![vec![0f64; n + 1]; n];
        for &i in &keys {
            let (c, hand, h) = split(i);
            let f = features(g.caps[c], hand, h, level).1;
            for &(x, u) in &f {
                for &(y, w) in &f {
                    a[x][y] += visits[i] as f64 * u * w
                }
                a[x][n] += visits[i] as f64 * u * exact.0[i] as f64
            }
        }
        for i in 0..n {
            a[i][i] += 1e-3
        }
        for i in 0..n {
            let p = a[i][i];
            for j in i..=n {
                a[i][j] /= p
            }
            let row = a[i].clone();
            for k in 0..n {
                if k != i && a[k][i] != 0. {
                    let f = a[k][i];
                    for j in i..=n {
                        a[k][j] -= f * row[j]
                    }
                }
            }
        }
        let w: Vec<f64> = a.iter().map(|r| r[n]).collect();
        let mut v = vec![0f32; exact.0.len()];
        parallel(&mut v, P * (W + 1) * (W + 1), |cap, out| {
            for (i, x) in out.iter_mut().enumerate() {
                let (_, hand, h) = split(i);
                if h[0] < W && h[1] < W && h[0] != h[1] {
                    *x = features(g.caps[cap], hand, h, level).1.iter().map(|&(i, u)| w[i] * u).sum::<f64>() as f32
                }
            }
        });
        let leaf = Self::close(v, g);
        let (mut e, mut n) = (0., 0.);
        for &i in &keys {
            e += visits[i] as f64 * (leaf.0[i] - exact.0[i]).powi(2) as f64;
            n += visits[i] as f64
        }
        (leaf, (e / n).sqrt())
    }
    /// Fixed errors, one per table entry, as an imperfect model would have.
    pub fn noisy(&self, g: &Game, sd: f32, seed: u64) -> Self {
        let mut r = Rng(seed);
        let v = self.0.iter().map(|x| x + sd * ((0..12).map(|_| r.below(1 << 20) as f32 / (1 << 20) as f32).sum::<f32>() - 6.)).collect();
        Self::close(v, g)
    }
}
/// Level 0 counts cells. Level 1 adds what Flux reads: rows, gaps, edges, covered
/// holes and Hold. Level 2 adds full bottom row and local patterns by hole.
fn features(cap: u32, hand: usize, h: [usize; 2], level: usize) -> (usize, Vec<(usize, f64)>) {
    let row = |i: usize| (cap >> (W * i)) as usize & 31;
    let mut f = vec![(0, 1.), (1, cap.count_ones() as f64)];
    let mut n = 2;
    if level >= 1 {
        let any = |i: usize| (i..H).map(row).fold(0, |a, b| a | b);
        let gaps: u32 = (0..H).map(|i| (any(i) & !row(i)).count_ones()).sum();
        let edges: u32 = (0..H).map(|i| ((row(i) ^ row(i) >> 1) & 15).count_ones()).sum();
        f.extend([(2, gaps as f64), (3, edges as f64), (4, row(1).count_ones() as f64), (5, row(2).count_ones() as f64)]);
        f.extend([(6, (any(0) >> h[0] & 1) as f64), (7, (any(0) >> h[1] & 1) as f64), (8, (row(0) >> h[0] & 1) as f64), (9, (row(0) >> h[1] & 1) as f64)]);
        f.push((10 + hand, 1.));
        n = 10 + P;
    }
    if level >= 2 {
        let wide = |i: usize| row(i) << 1 | 65;
        let near = |c: usize| (wide(0) >> c & 7) | (wide(1) >> c & 7) << 3;
        f.push((n + row(0) * W + h[0], 1.));
        n += 32 * W;
        f.push((n + near(h[0]) * P + hand, 1.));
        n += 64 * P;
        f.push((n + near(h[1]), 1.));
        n += 64;
        f.push((n + (cap.count_ones() as usize).min(15), 1.));
        n += 16;
    }
    (n, f)
}

#[derive(Clone, Copy)]
struct Node {
    cap: u32,
    hand: u8,
    digs: u8,
    roots: u64,
    value: f32,
}
pub struct Search<'a> {
    pub g: &'a Game,
    pub leaf: &'a Leaf,
    pub depth: usize,
    pub worlds: usize,
    pub beam: usize,
    /// Kite stops counting regret beyond this many rows.
    pub clip: f32,
    table: Vec<u32>,
    /// Score of every first lock in the last decision.
    pub total: Vec<f32>,
}
impl<'a> Search<'a> {
    pub fn new(g: &'a Game, leaf: &'a Leaf, depth: usize, worlds: usize) -> Self {
        Self { g, leaf, depth, worlds, beam: 256, clip: f32::MAX, table: vec![0; g.caps.len() * P * 16], total: vec![] }
    }
    fn value(&self, x: &Node, holes: &[u8]) -> f32 {
        let h = |i: usize| holes.get(x.digs as usize + i).map_or(NONE, |&h| h as usize);
        x.digs as f32 + self.leaf.0[slot(x.cap as usize, x.hand as usize, [h(0), h(1)])]
    }
    fn layer(&mut self, src: &[Node], piece: usize, holes: &[u8], first: bool, last: bool) -> Vec<Node> {
        let mut out: Vec<Node> = vec![];
        for x in src {
            let Some(&hole) = holes.get(x.digs as usize) else { continue };
            let hand = x.hand as usize;
            for (p, keep) in [(piece, hand), (hand, piece)] {
                for &(cap, d) in self.g.at(x.cap as usize, hole as usize, p) {
                    let digs = x.digs + d as u8;
                    // The first layer lists moves in the order of State::acts.
                    let roots = if first { 1 << out.len() } else { x.roots };
                    let i = ((cap as usize) * P + keep) * 16 + digs as usize;
                    if !first && self.table[i] != 0 {
                        out[self.table[i] as usize - 1].roots |= roots;
                        continue;
                    }
                    let mut y = Node { cap, hand: keep as u8, digs, roots, value: 0. };
                    y.value = self.value(&y, holes);
                    out.push(y);
                    if !first {
                        self.table[i] = out.len() as u32
                    }
                }
                if piece == hand {
                    break;
                }
            }
        }
        for x in &out {
            self.table[(x.cap as usize * P + x.hand as usize) * 16 + x.digs as usize] = 0
        }
        if !last && out.len() > self.beam {
            out.select_nth_unstable_by(self.beam, |a, b| b.value.total_cmp(&a.value));
            out.truncate(self.beam)
        }
        out
    }
    /// The value this leaf and the known pieces give a position.
    pub fn appraise(&mut self, st: &State, ahead: bool, known: &[u8]) -> f32 {
        let q = self.g.full[st.full];
        let mut layer = vec![Node { cap: st.cap as u32, hand: st.hand as u8, digs: 0, roots: 0, value: 0. }];
        for j in 0..self.g.m {
            layer = self.layer(&layer, q.line[j] as usize, known, j == 0, j + 1 == self.g.m && !ahead);
        }
        let top = |l: &[Node]| l.iter().map(|x| x.value).fold(-RESET, f32::max);
        if !ahead {
            return top(&layer);
        }
        let set: Vec<usize> = (0..P).filter(|p| q.bag >> p & 1 != 0).collect();
        // A line that has dug every known hole keeps its value instead of the next piece.
        let done: Vec<Node> = layer.iter().filter(|x| x.digs as usize == known.len()).copied().collect();
        set.iter().map(|&p| top(&self.layer(&layer, p, known, false, true)).max(top(&done))).sum::<f32>() / set.len() as f32
    }
    pub fn choose(&mut self, st: &State, acts: &[Act], rng: &mut Rng) -> Act {
        if acts.len() == 1 {
            self.total = vec![0.];
            return acts[0];
        }
        let g = self.g;
        let q = g.full[st.full];
        let known = &g.holes[st.holes];
        let mut layer = vec![Node { cap: st.cap as u32, hand: st.hand as u8, digs: 0, roots: 0, value: 0. }];
        let mut total = vec![0f32; acts.len()];
        let mut score = |layer: &[Node], clip: f32| {
            let mut best = vec![f32::MIN; acts.len()];
            for x in layer {
                let mut r = x.roots;
                while r != 0 {
                    let i = r.trailing_zeros() as usize;
                    r &= r - 1;
                    best[i] = best[i].max(x.value)
                }
            }
            let top = best.iter().copied().fold(f32::MIN, f32::max);
            if top > f32::MIN {
                for (t, b) in total.iter_mut().zip(&best) {
                    *t -= (top - b).min(clip).min(6.)
                }
            }
        };
        for j in 0..g.m {
            layer = self.layer(&layer, q.line[j] as usize, known, j == 0, j + 1 == g.m && self.depth == 0);
        }
        if self.depth == 0 {
            score(&layer, self.clip)
        } else {
            for world in 0..self.worlds {
                let mut holes = known.clone();
                while holes.len() < g.m + self.depth + 2 {
                    let h = rng.below(W) as u8;
                    if holes.last() != Some(&h) {
                        holes.push(h)
                    }
                }
                let mut bag = q.bag;
                let mut line = layer.clone();
                for d in 0..self.depth {
                    let mut set = bag;
                    // Each possible next piece gets the same number of worlds.
                    let n = if d == 0 { world % bag.count_ones() as usize } else { rng.below(bag.count_ones() as usize) };
                    for _ in 0..n {
                        set &= set - 1
                    }
                    let p = set.trailing_zeros() as usize;
                    bag ^= 1 << p;
                    if bag == 0 {
                        bag = (1 << P) - 1
                    }
                    line = self.layer(&line, p, &holes, false, d + 1 == self.depth);
                }
                score(&line, self.clip)
            }
        }
        let i = (0..acts.len()).max_by(|&a, &b| total[a].total_cmp(&total[b])).unwrap();
        self.total = total;
        acts[i]
    }
}
/// How often near-optimal play leaves each board a leaf can describe.
pub fn visits(g: &Game, s: &Solution) -> Vec<f32> {
    let mut v = vec![0f32; g.caps.len() * P * (W + 1) * (W + 1)];
    play(g, s, 77, 3_000_000, |st, acts, rng| {
        let a = if rng.below(10) == 0 { acts[rng.below(acts.len())] } else { *acts.iter().max_by(|x, y| st.worth(g, s, **x).total_cmp(&st.worth(g, s, **y))).unwrap() };
        let (cap, d, hand) = st.after(g, a);
        let h = &g.holes[st.holes][d as usize..];
        if h.len() > 1 {
            v[slot(cap, hand, [h[0] as usize, h[1] as usize])] += 1.
        }
        a
    });
    v
}
