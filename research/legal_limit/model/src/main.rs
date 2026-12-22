//! legal-limit PIECES TAPES LOCKS BEAM [widths]: is the penalized clairvoyant a good meter for the best
//! player who cannot see ahead? Checked where that best player is known exactly.
//! With `widths`, how fast narrow searches approach BEAM when the judge also ranks the boards.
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
use std::collections::HashMap;

/// A value for every public position, and its mean before the reveal.
struct Value {
    v: Vec<f32>,
    kept: Vec<f32>,
    dug: Vec<f32>,
}
fn at(g: &Game, cap: usize, holes: usize, hand: usize, full: usize) -> usize {
    ((cap * g.holes.len() + holes) * P + hand) * g.full.len() + full
}
impl Value {
    fn from(g: &Game, f: impl Fn(usize, usize, usize, usize) -> f32 + Sync) -> Self {
        let (nh, nf) = (g.holes.len(), g.full.len());
        let mut v = vec![0f32; g.caps.len() * nh * P * nf];
        parallel(&mut v, nh * P * nf, |cap, out| {
            for (i, x) in out.iter_mut().enumerate() {
                *x = f(cap, i / nf / P, i / nf % P, i % nf)
            }
        });
        Self::close(g, v)
    }
    fn close(g: &Game, v: Vec<f32>) -> Self {
        let (nh, nt, nf, np) = (g.holes.len(), g.tails.len(), g.full.len(), g.post.len());
        let (mut kept, mut dug) = (vec![0f32; g.caps.len() * nh * P * np], vec![0f32; g.caps.len() * nt * P * np]);
        parallel(&mut kept, P * np, |i, out| {
            for (j, x) in out.iter_mut().enumerate() {
                let row = &v[(i * P + j / np) * nf..][..nf];
                let d = &g.draw[j % np];
                *x = d.iter().map(|d| row[d.1 as usize]).sum::<f32>() / d.len() as f32
            }
        });
        parallel(&mut dug, P * np, |i, out| {
            for &h in &g.fill[i % nt] {
                let from = &kept[((i / nt) * nh + h as usize) * P * np..][..P * np];
                for (x, y) in out.iter_mut().zip(from) {
                    *x += y / (W - 1) as f32
                }
            }
        });
        Self { v, kept, dug }
    }
    /// One more lock of honest lookahead.
    fn deepen(&self, g: &Game) -> Self {
        Self::from(g, |cap, holes, hand, full| {
            let st = State { cap, holes, hand, full };
            let p = g.drop[full] as usize;
            let worth = |a: Act| {
                let (c, d, keep) = st.after(g, a);
                if d { 1. + self.dug[g.u1(c, g.tail[holes] as usize, keep, p)] } else { self.kept[g.u0(c, holes, keep, p)] }
            };
            st.acts(g).into_iter().map(worth).fold(f32::MIN, f32::max).max(-RESET + self.kept[g.u0(0, holes, hand, p)])
        })
    }
}
/// The reveals of one stretch: they do not depend on the player.
struct Tape {
    start: State,
    full: Vec<usize>,
    holes: Vec<usize>,
}
fn tape(g: &Game, s: &Solution, seed: u64, locks: usize) -> Tape {
    let mut last = State { cap: 0, holes: 0, hand: 0, full: 0 };
    play(g, s, seed, 1, |st, acts, _| {
        last = *st;
        best(g, s, st, acts)
    });
    let mut rng = Rng(!seed);
    let (mut full, mut holes) = (vec![last.full], vec![last.holes]);
    for _ in 0..locks {
        let d = &g.draw[g.drop[*full.last().unwrap()] as usize];
        full.push(d[rng.below(d.len())].1 as usize);
        let f = &g.fill[g.tail[*holes.last().unwrap()] as usize];
        holes.push(f[rng.below(f.len())] as usize);
    }
    Tape { start: last, full, holes }
}
fn best(g: &Game, s: &Solution, st: &State, acts: &[Act]) -> Act {
    *acts.iter().max_by(|x, y| st.worth(g, s, **x).total_cmp(&st.worth(g, s, **y))).unwrap()
}
/// Most rows a player who knows the tape can get after paying `fee` per row of luck,
/// counting the exact value of what is left. Any honest player averages no more.
fn clairvoyant(g: &Game, truth: &Value, judge: &Value, rank: &Value, fee: f32, t: &Tape, beam: usize) -> f32 {
    let owe = |by: &Value, x: (u32, u8, u16), i: usize| by.v[at(g, x.0 as usize, t.holes[x.2 as usize], x.1 as usize, t.full[i])];
    let first = (t.start.cap as u32, t.start.hand as u8, 0u16);
    let mut layer = vec![(first, 0f32)];
    for i in 0..t.full.len() - 1 {
        let p = g.drop[t.full[i]] as usize;
        let mut next: HashMap<(u32, u8, u16), f32> = HashMap::with_capacity(layer.len() * 8);
        for &(x, r) in &layer {
            let st = State { cap: x.0 as usize, holes: t.holes[x.2 as usize], hand: x.1 as usize, full: t.full[i] };
            let acts = st.acts(g);
            let kids: Vec<(usize, bool, usize, f32)> = if acts.is_empty() { vec![(0, false, st.hand, -RESET)] } else {
                acts.iter().map(|&a| { let (c, d, k) = st.after(g, a); (c, d, k, d as u8 as f32) }).collect()
            };
            for (c, d, keep, gain) in kids {
                let y = (c as u32, keep as u8, x.2 + d as u16);
                let mean = if d { judge.dug[g.u1(c, g.tail[st.holes] as usize, keep, p)] } else { judge.kept[g.u0(c, st.holes, keep, p)] };
                let luck = judge.v[at(g, c, t.holes[y.2 as usize], keep, t.full[i + 1])] - mean;
                let v = r + gain - fee * luck;
                let old = next.entry(y).or_insert(f32::MIN);
                *old = old.max(v)
            }
        }
        layer = next.into_iter().collect();
        if layer.len() > beam {
            layer.select_nth_unstable_by(beam, |a, b| (b.1 + owe(rank, b.0, i + 1)).total_cmp(&(a.1 + owe(rank, a.0, i + 1))).then(a.0.cmp(&b.0)));
            layer.truncate(beam)
        }
    }
    let end = t.full.len() - 1;
    layer.iter().map(|x| x.1 + owe(truth, x.0, end)).fold(f32::MIN, f32::max) - owe(truth, first, 0)
}
/// Share of the variance of an honest best player's luck that a judge leaves unexplained,
/// at the given fee. Successive surprises are uncorrelated, so single ones suffice.
fn blind(g: &Game, s: &Solution, truth: &Value, judge: &Value, fee: f32) -> f64 {
    let mut rng = Rng(4242);
    let mut st = State { cap: 0, holes: 0, hand: 0, full: 0 };
    let (mut left, mut all) = (0f64, 0f64);
    for _ in 0..400_000 {
        let acts = st.acts(g);
        let (c, d, k) = if acts.is_empty() { (0, false, st.hand) } else { st.after(g, best(g, s, &st, &acts)) };
        let p = g.drop[st.full] as usize;
        let before = st.holes;
        st = State { cap: c, holes: before, hand: k, full: { let x = &g.draw[p]; x[rng.below(x.len())].1 as usize } };
        if d {
            let f = &g.fill[g.tail[before] as usize];
            st.holes = f[rng.below(f.len())] as usize
        }
        let luck = |j: &Value| (j.v[at(g, c, st.holes, k, st.full)] - if d { j.dug[g.u1(c, g.tail[before] as usize, k, p)] } else { j.kept[g.u0(c, before, k, p)] }) as f64;
        let (x, y) = (luck(truth), luck(judge));
        left += (x - fee as f64 * y).powi(2);
        all += x * x
    }
    left / all
}
fn main() {
    let a: Vec<String> = std::env::args().skip(1).collect();
    let n = |i: usize| a[i].parse::<usize>().unwrap();
    let (tapes, locks, beam) = (n(1), n(2), n(3));
    let clock = std::time::Instant::now();
    let g = &Game::new(&a[0], 2, 2);
    let s = &solve(g, 1e-4);
    let mut truth = Value::from(g, |_, _, _, _| 0.);
    truth.kept = s.kept.clone();
    truth.dug = s.dug.clone();
    let truth = truth.deepen(g);
    println!("# {}: best honest rate {:.5} rows per lock, {:.0}s", a[0], s.rate, clock.elapsed().as_secs_f64());
    let seen = visits(g, s);
    let exact = Leaf::exact(g, s);
    let set: Vec<Tape> = (0..tapes as u64).map(|i| tape(g, s, 100 + i, locks)).collect();
    if a.get(4).map_or(false, |x| x == "widths") {
        return widths(g, s, &truth, &exact, &seen, &set, locks, beam);
    }
    println!("leaf,ahead,fee,unexplained,rate,se,above_percent");
    let report = |name: &str, ahead: usize, fee: f32, judge: &Value| {
        let mut got = vec![0f32; tapes];
        parallel(&mut got, 1, |i, x| x[0] = clairvoyant(g, &truth, judge, &truth, fee, &set[i], beam) / locks as f32);
        let m = got.iter().sum::<f32>() / tapes as f32;
        let se = (got.iter().map(|x| (x - m).powi(2)).sum::<f32>() / (tapes * (tapes - 1)) as f32).sqrt();
        println!("{name},{ahead},{fee},{:.4},{m:.5},{se:.5},{:.2}", blind(g, s, &truth, judge, fee), 100. * (m as f64 / s.rate - 1.));
    };
    report("none", 0, 0., &truth);
    report("exact", 0, 1., &truth);
    let fits: Vec<Leaf> = (0..3).map(|i| Leaf::fit(g, &exact, &seen, i).0).collect();
    for (name, leaf) in [("cells", &fits[0]), ("flux", &fits[1]), ("rich", &fits[2]), ("table", &exact)] {
        let mut v = Value::from(g, |cap, h, hand, _| leaf.at(cap, hand, [g.holes[h][0] as usize, g.holes[h][1] as usize]));
        for ahead in 1..=8 {
            v = v.deepen(g);
            if [2, 3, 5, 8].contains(&ahead) {
                for fee in [0.7, 1.] {
                    report(name, ahead, fee, &v)
                }
            }
        }
        eprintln!("{name} done at {:.0}s", clock.elapsed().as_secs_f64());
    }
}

/// The rate each width finds, and how far it is below the widest on the same tapes.
fn widths(g: &Game, s: &Solution, truth: &Value, exact: &Leaf, seen: &[f32], set: &[Tape], locks: usize, beam: usize) {
    println!("leaf,ahead,width,rate,percent_of_best,short_percent,short_se");
    let fits: Vec<Leaf> = (1..3).map(|i| Leaf::fit(g, exact, seen, i).0).collect();
    for (name, leaf) in [("flux", &fits[0]), ("rich", &fits[1])] {
        let mut v = Value::from(g, |cap, h, hand, _| leaf.at(cap, hand, [g.holes[h][0] as usize, g.holes[h][1] as usize]));
        for ahead in 1..=5 {
            v = v.deepen(g);
            if ahead < 3 {
                continue;
            }
            let run = |w: usize| {
                let mut got = vec![0f32; set.len()];
                parallel(&mut got, 1, |i, x| x[0] = clairvoyant(g, truth, &v, &v, 1., &set[i], w) / locks as f32);
                got
            };
            let full = run(beam);
            let n = set.len() as f64;
            let mut w = 1;
            while w <= beam {
                let got = if w == beam { full.clone() } else { run(w) };
                let gaps: Vec<f64> = got.iter().zip(&full).map(|(x, y)| 100. * (y - x) as f64 / s.rate).collect();
                let (m, short) = (got.iter().map(|&x| x as f64).sum::<f64>() / n, gaps.iter().sum::<f64>() / n);
                let se = (gaps.iter().map(|x| (x - short).powi(2)).sum::<f64>() / n / (n - 1.)).sqrt();
                println!("{name},{ahead},{w},{m:.5},{:.2},{short:.3},{se:.3}", 100. * m / s.rate);
                w *= 2
            }
        }
    }
}
