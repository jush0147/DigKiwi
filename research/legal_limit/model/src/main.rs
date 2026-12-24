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
#[derive(Clone)]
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
/// The luck of a reveal and the mean before it. Outcomes stay within `cap` rows of their median.
#[inline]
fn price(g: &Game, judge: &Value, (c, d, keep): (usize, bool, usize), p: usize, before: usize, (hole, full): (usize, usize), cap: f32) -> (f32, f32) {
    if cap == 0. {
        let mean = if d { judge.dug[g.u1(c, g.tail[before] as usize, keep, p)] } else { judge.kept[g.u0(c, before, keep, p)] };
        return (judge.v[at(g, c, hole, keep, full)] - mean, mean);
    }
    let (mut x, mut n) = ([0f32; 64], 0);
    let mut put = |h: usize| for f in &g.draw[p] {
        x[n] = judge.v[at(g, c, h, keep, f.1 as usize)];
        n += 1
    };
    if d { g.fill[g.tail[before] as usize].iter().for_each(|&h| put(h as usize)) } else { put(before) }
    let mut y = x;
    y[..n].sort_unstable_by(f32::total_cmp);
    let mid = (y[(n - 1) / 2] + y[n / 2]) / 2.;
    let keep_in = |v: f32| v.max(mid - cap).min(mid + cap);
    let mean = x[..n].iter().map(|&v| keep_in(v)).sum::<f32>() / n as f32;
    (keep_in(judge.v[at(g, c, hole, keep, full)]) - mean, mean)
}
/// Most rows a player who knows the tape can get after paying `fee` per row of luck,
/// counting the exact value of what is left. Any honest player averages no more.
/// Also the luck on that path, which averages zero when the judge is exact and the fee is one.
fn clairvoyant(g: &Game, truth: &Value, judge: &Value, rank: &Value, fee: f32, cap: f32, t: &Tape, beam: usize) -> [f32; 2] {
    let owe = |by: &Value, x: (u32, u8, u16), i: usize| by.v[at(g, x.0 as usize, t.holes[x.2 as usize], x.1 as usize, t.full[i])];
    let first = (t.start.cap as u32, t.start.hand as u8, 0u16);
    let mut layer = vec![(first, 0f32, 0f32)];
    for i in 0..t.full.len() - 1 {
        let p = g.drop[t.full[i]] as usize;
        let mut next: HashMap<(u32, u8, u16), (f32, f32)> = HashMap::with_capacity(layer.len() * 8);
        for &(x, r, paid) in &layer {
            let st = State { cap: x.0 as usize, holes: t.holes[x.2 as usize], hand: x.1 as usize, full: t.full[i] };
            let acts = st.acts(g);
            let kids: Vec<(usize, bool, usize, f32)> = if acts.is_empty() { vec![(0, false, st.hand, -RESET)] } else {
                acts.iter().map(|&a| { let (c, d, k) = st.after(g, a); (c, d, k, d as u8 as f32) }).collect()
            };
            for (c, d, keep, gain) in kids {
                let y = (c as u32, keep as u8, x.2 + d as u16);
                let luck = price(g, judge, (c, d, keep), p, st.holes, (t.holes[y.2 as usize], t.full[i + 1]), cap).0;
                let v = r + gain - fee * luck;
                let old = next.entry(y).or_insert((f32::MIN, 0.));
                if v > old.0 {
                    *old = (v, paid + luck)
                }
            }
        }
        layer = next.into_iter().map(|(x, (v, l))| (x, v, l)).collect();
        if layer.len() > beam {
            layer.select_nth_unstable_by(beam, |a, b| (b.1 + owe(rank, b.0, i + 1)).total_cmp(&(a.1 + owe(rank, a.0, i + 1))).then(a.0.cmp(&b.0)));
            layer.truncate(beam)
        }
    }
    let end = t.full.len() - 1;
    let (v, luck) = layer.iter().map(|x| (x.1 + owe(truth, x.0, end), x.2)).fold((f32::MIN, 0.), |a, b| if b.0 > a.0 { b } else { a });
    [v - owe(truth, first, 0), luck]
}
/// Two measures of how blind a judge is, along the path of the best honest player. First the share of
/// the variance of the luck that it leaves unexplained. Then what `limit doubts` measures in the real
/// game: the long-run variance of its contradictions, against that plus the variance of its luck.
/// With `player` the path is that of a player who trusts this value instead. Last the rows per lock.
fn blind(g: &Game, s: &Solution, truth: &Value, judge: &Value, cap: f32, player: Option<&Value>) -> (f64, f64, f64, f64) {
    let mut rng = Rng(4242);
    let mut st = State { cap: 0, holes: 0, hand: 0, full: 0 };
    let (mut left, mut all, mut paid) = (0f64, 0f64, 0f64);
    let (mut odd, mut owed, mut rows) = (vec![], None, 0.);
    for _ in 0..400_000 {
        let acts = st.acts(g);
        let p = g.drop[st.full] as usize;
        let hopes = |v: &Value, a: Act| { let (c, d, k) = st.after(g, a); if d { 1. + v.dug[g.u1(c, g.tail[st.holes] as usize, k, p)] } else { v.kept[g.u0(c, st.holes, k, p)] } };
        let pick = || match player {
            Some(v) => *acts.iter().max_by(|x, y| hopes(v, **x).total_cmp(&hopes(v, **y))).unwrap(),
            None => best(g, s, &st, &acts),
        };
        let (c, d, k) = if acts.is_empty() { (0, false, st.hand) } else { st.after(g, pick()) };
        let before = st.holes;
        st = State { cap: c, holes: before, hand: k, full: { let x = &g.draw[p]; x[rng.below(x.len())].1 as usize } };
        if d {
            let f = &g.fill[g.tail[before] as usize];
            st.holes = f[rng.below(f.len())] as usize
        }
        let x = price(g, truth, (c, d, k), p, before, (st.holes, st.full), 0.).0 as f64;
        let (y, mean) = price(g, judge, (c, d, k), p, before, (st.holes, st.full), cap);
        let gain = if acts.is_empty() { -RESET } else { d as u8 as f32 } as f64;
        rows += gain;
        if let Some(o) = owed {
            odd.push(gain + mean as f64 - o)
        }
        owed = Some((mean + y) as f64);
        left += (x - y as f64).powi(2);
        all += x * x;
        paid += (y as f64).powi(2)
    }
    let n = odd.len() as f64;
    let m = odd.iter().sum::<f64>() / n;
    let d: f64 = (0..9).map(|k| odd.iter().zip(&odd[k..]).map(|(a, b)| (a - m) * (b - m)).sum::<f64>() / n * if k == 0 { 1. } else { 2. }).sum();
    let l = paid / (n + 1.);
    (left / all, d / (d + l), (all / (n + 1.)).sqrt(), rows / (n + 1.))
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
    println!("leaf,ahead,fee,cap,unexplained,doubt_share,rate,se,above_percent,luck,doubt_shares_by_player");
    // The real game caps at twice the usual size of a lock's luck.
    let two = 2. * blind(g, s, &truth, &truth, 0., None).2 as f32;
    let fits: Vec<Leaf> = (0..3).map(|i| Leaf::fit(g, &exact, &seen, i).0).collect();
    let mut players = vec![];
    for leaf in [&fits[0], &fits[1]] {
        let mut v = Value::from(g, |cap, h, hand, _| leaf.at(cap, hand, [g.holes[h][0] as usize, g.holes[h][1] as usize]));
        for ahead in 0..=4 {
            let rate = 100. * blind(g, s, &truth, &truth, 0., Some(&v)).3 / s.rate;
            eprintln!("player that looks {ahead} ahead makes {rate:.2}% of the best rate");
            players.push((rate, v.clone()));
            v = v.deepen(g)
        }
    }
    // One player for each loss that the real one might have.
    let some: Vec<(f64, Value)> = [98., 96., 94., 92., 90.].iter().map(|x: &f64| players.iter().min_by(|a, b| (a.0 - x).abs().total_cmp(&(b.0 - x).abs())).unwrap().clone()).collect();
    println!("# players make {:?}% of the best rate", some.iter().map(|x| (x.0 * 100.).round() / 100.).collect::<Vec<_>>());
    let report = |name: &str, ahead: usize, fee: f32, cap: f32, judge: &Value| {
        let mut both = vec![[0f32; 2]; tapes];
        parallel(&mut both, 1, |i, x| x[0] = clairvoyant(g, &truth, judge, &truth, fee, cap, &set[i], beam).map(|x| x / locks as f32));
        let got: Vec<f32> = both.iter().map(|x| x[0]).collect();
        let luck = both.iter().map(|x| x[1]).sum::<f32>() / tapes as f32;
        let m = got.iter().sum::<f32>() / tapes as f32;
        let se = (got.iter().map(|x| (x - m).powi(2)).sum::<f32>() / (tapes * (tapes - 1)) as f32).sqrt();
        let u = blind(g, s, &truth, judge, cap, None);
        let seen: Vec<String> = some.iter().map(|p| format!("{:.4}", blind(g, s, &truth, judge, cap, Some(&p.1)).1)).collect();
        println!("{name},{ahead},{fee},{cap:.3},{:.4},{:.4},{m:.5},{se:.5},{:.2},{luck:.5},{}", u.0, u.1, 100. * (m as f64 / s.rate - 1.), seen.join(","));
    };
    report("none", 0, 0., 0., &truth);
    report("exact", 0, 1., 0., &truth);
    report("exact", 0, 1., two, &truth);
    for (name, leaf) in [("cells", &fits[0]), ("flux", &fits[1]), ("rich", &fits[2]), ("table", &exact)] {
        let mut v = Value::from(g, |cap, h, hand, _| leaf.at(cap, hand, [g.holes[h][0] as usize, g.holes[h][1] as usize]));
        for ahead in 1..=8 {
            v = v.deepen(g);
            if ahead > 1 {
                for cap in [two] {
                    report(name, ahead, 1., cap, &v)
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
                parallel(&mut got, 1, |i, x| x[0] = clairvoyant(g, truth, &v, &v, 1., 0., &set[i], w)[0] / locks as f32);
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
