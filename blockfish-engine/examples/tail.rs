//! tail NET trace < seeds                               seed,pieces,lock,rows left,cost at every lock of real 100L games of V2 Wide 48 Net
//! tail NET FIT TARGET N:LINE:KEEP THREADS PLAYER.. < seeds
//! How likely are games within TARGET pieces, and how much likelier if another player takes over in the promising ones? The estimate is that of #95: every
//! reveal is drawn in favour of a fast finish as the judge sees it, and the weights undo the favour exactly, so a wrong judge costs precision and never
//! correctness. V2 Wide 48 Net plays N copies until the judge expects LINE pieces or fewer. KEEP of them, drawn by weight, are then played to the end by each
//! PLAYER in turn: `plain`, `slow` (the mean) or `price` (lucky games) with :MOST:STEP:CAP:LEAST:UNTIL, `price` also with a tilt; `soft:TILT:` with twelve weights and commas is
//! the search that also chooses by its own futures (`Knobs::soft`). The first part is shared, so the players are paired.
//! FIT is A,B,C,S0,S1: the judge expects A + B rows + C cost more locks, with a variance of S0^2 + S1^2 rows.
//! Offline only: it chooses the reveals, not the locks. Players see public information only.
//! `early:TILT:WEIGHTS:PIECES:LOCKS` is that search too, but only while the judge expects more than PIECES and in the first LOCKS locks. Otherwise it is V2 Wide 48 Net.
//! UNTIL=N stops every player after N locks. Instead of the finishes the line then ends with the mean chance of a finish within TARGET that the judge
//! still sees there. With a LINE no game is above, the players start from the opening.
//! FREE=K leaves the reveals as the game deals them. The weights then only follow the judge, every K locks and at the end, which needs more copies but
//! far less time a lock.
//! A player written PLAYER*M gets M times KEEP copies.
//! LEAVE=C0,C1,.. adds a line PLAYER+leave: the chance of the finishes that a rule would have played to the end, which leaves a game of N locks once the judge
//! expects more than CN pieces. The copies play on as before, so the other lines do not change.
//! seed,player,copies left at the line,effective first copies,resamplings,topped out,seconds,seconds a lock,other locks,locks,noise, then P(N <= t) for t = TARGET-12 ..= TARGET
//! The noise is the squared spread of the weights gained at a lock, summed over the locks: about the number of copies for which one estimate is off by its own size.
use block_stacker::{Config, Ruleset, Stacker};
use blockfish::{
    ai::{
        exit::{limit::{Slowly, Spend}, Judge, Net},
        kite, Quick,
    },
    decision::{Decision, Engine, Observation, Strategy},
    Input, StackerExt,
};
use std::{convert::TryInto, io::BufRead, rc::Rc, sync::atomic::{AtomicUsize, Ordering}, sync::{Arc, Mutex}, time::Instant};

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
    /// An index drawn in proportion to its weight.
    fn pick(&mut self, w: &[f64]) -> usize {
        let mut u = self.unit() * w.iter().sum::<f64>();
        for (i, x) in w.iter().enumerate() {
            u -= x;
            if u < 0. {
                return i;
            }
        }
        w.iter().rposition(|&x| x > 0.).unwrap()
    }
}
fn observe(st: &Stacker, dug: u16, locked: u16) -> Observation {
    let mut rows = [0u16; 20];
    for ((i, j), _) in st.matrix() {
        rows[i as usize] |= 1 << j;
    }
    Observation {
        current: st.current_piece_type().unwrap(),
        next: st.next().try_into().unwrap(),
        hold: st.held(),
        garbage_rows: st.garbage_rows() as u16,
        remaining: 100 - dug,
        locked,
        rows,
    }
}
/// The normal distribution function, accurate far into the lower tail.
fn below(z: f64) -> f64 {
    if z > -5. {
        let t = 1. / (1. + 0.3275911 * z.abs() / 2f64.sqrt());
        let e = t * (0.254829592 + t * (-0.284496736 + t * (1.421413741 + t * (-1.453152027 + t * 1.061405429)))) * (-z * z / 2.).exp();
        return if z < 0. { e / 2. } else { 1. - e / 2. };
    }
    (-z * z / 2.).exp() / (2. * std::f64::consts::PI).sqrt() / -z * (1. - 1. / (z * z) + 3. / z.powi(4))
}
#[derive(Clone, Copy)]
struct Fit([f64; 5]);
impl Fit {
    fn more(&self, rows: f64, cost: f64) -> f64 {
        self.0[0] + self.0[1] * rows + self.0[2] * cost
    }
    /// Chance to finish within `left` more locks with `rows` to dig and this cost on the board.
    fn hope(&self, left: f64, rows: f64, cost: f64) -> f64 {
        below((left + 0.5 - self.more(rows, cost)) / (self.0[3].powi(2) + self.0[4].powi(2) * rows).sqrt())
    }
}
const NAMES: &str = "IJLOSTZ";
fn residual(o: &Observation) -> Vec<char> {
    let m = o.bag_mask().unwrap();
    NAMES.chars().filter(|&c| m >> blockfish::ai::fast::color_to_idx(c.try_into().unwrap()) & 1 != 0).collect()
}
#[derive(Clone)]
struct Copy {
    st: Arc<Mutex<Held>>,
    dug: u16,
    n: u16,
    hope: f64,
    /// Pieces the judge expects in all.
    guess: f64,
    w: f64,
    root: usize,
    /// The rule of LEAVE would have given this game up.
    left: bool,
}
/// `Stacker` keeps its rules in an `Rc`. Every copy lives behind a lock and has rules of its own, so no count is ever shared by two threads.
struct Held(Stacker);
unsafe impl Send for Held {}
enum Who {
    Plain(Engine),
    Slow(Slowly),
    Early(Engine, (f64, [[f64; 4]; 3]), f64, u16),
}
struct Seat {
    who: Who,
    judge: Judge,
}
fn plain(net: &Arc<Net>, quick: &Quick) -> Engine {
    let mut e = Engine::new(Strategy::WideV2).unwrap();
    e.set_exit(net.clone(), None);
    e.set_knobs(kite::Knobs { worlds: 4, refine: 999, light: true, ..Default::default() });
    e.hurry(quick);
    e
}
fn seat(path: &str, net: &Arc<Net>, quick: &Quick, spec: &str) -> Seat {
    let v: Vec<&str> = spec.split(':').collect();
    let who = if v[0] == "plain" {
        Who::Plain(plain(net, quick))
    } else if v[0] == "soft" {
        let mut e = plain(net, quick);
        e.set_soft(kite::soft(v[1], v[2]));
        Who::Plain(e)
    } else if v[0] == "early" {
        Who::Early(plain(net, quick), kite::soft(v[1], v[2]), v[3].parse().unwrap(), v[4].parse().unwrap())
    } else {
        let x = Spend { most: v[1].parse().unwrap(), step: v[2].parse().unwrap(), cap: v[3].parse().unwrap(), least: v[4].parse().unwrap(), ms: 0, threads: 1, until: v[5].parse().unwrap() };
        Who::Slow(if v[0] == "price" { Slowly::lucky(net, quick, x, v.get(6).map_or(1.67, |t| t.parse().unwrap())) } else { Slowly::new(net, quick, x) })
    };
    Seat { who, judge: judge(path, quick) }
}
fn judge(path: &str, quick: &Quick) -> Judge {
    let j: Vec<usize> = std::env::var("JUDGE").unwrap_or("32:32".into()).split(':').map(|x| x.parse().unwrap()).collect();
    Judge::new(Net::open(path).hurry(quick), j[0], j[1], 1, 1)
}
fn start(seed: u64) -> Stacker {
    Stacker::new(Rc::new(Ruleset::jstris_180()), Config::jstris_100l(Some(seed)))
}
/// One more lock. The chance of a finish now, if there is one. `w` is zero when the copy is out.
fn advance(x: &mut Copy, seat: &mut Seat, net: &Net, fit: &Fit, target: u16, seed: u64, boxed: &AtomicUsize, leave: &(Vec<f64>, Option<Vec<f64>>), free: Option<(u16, u16)>) -> Option<f64> {
    let mut rng = Rng(seed);
    let mut held = x.st.lock().unwrap();
    let o = observe(&held.0, x.dug, x.n);
    let d = match &mut seat.who {
        Who::Plain(e) => e.decide(&o, None),
        Who::Slow(s) => s.decide(net, &o),
        Who::Early(e, rule, line, last) => {
            e.set_soft_or(if x.guess > *line && x.n < *last { Some(*rule) } else { None });
            e.decide(&o, None)
        }
    };
    let Ok(Decision::Play { inputs: mut keys, .. }) = d else {
        x.w = 0.;
        boxed.fetch_add(1, Ordering::Relaxed);
        return None;
    };
    assert_eq!(keys.pop(), Some(Input::HD));
    let rest = residual(&o);
    let future = |st: &Stacker, pieces: u64, holes: u64| {
        let mut st = st.clone();
        st.resample_unseen(pieces, holes, rest.clone());
        st.run(keys.clone());
        let dug = st.hard_drop().1 as u16;
        (st, dug)
    };
    let (first, got) = future(&held.0, rng.next(), rng.next());
    let dug = x.dug + got;
    x.n += 1;
    if dug == 100 {
        // Undo the favour: what is left is the honest chance of this path.
        let m = x.w / x.hope;
        x.w = 0.;
        return Some(m);
    }
    if first.is_top_out() || x.n >= target {
        boxed.fetch_add(first.is_top_out() as usize, Ordering::Relaxed);
        x.w = 0.;
        return None;
    }
    let new = first.garbage_rows() + got as usize - o.garbage_rows as usize;
    let (rows, left) = (100. - dug as f64, (target - x.n) as f64);
    if let Some((every, until)) = free {
        let st = future(&held.0, rng.next(), rng.next()).0;
        if let Some(cost) = seat.judge.now(&observe(&st, dug, x.n)) {
            x.guess = x.n as f64 + fit.more(rows, cost);
            if x.n % every == 0 || x.n == until {
                let hope = fit.hope(left, rows, cost);
                x.w *= hope / x.hope;
                x.hope = hope
            }
        }
        x.dug = dug;
        held.0 = st;
        return None;
    }
    let mut tries = vec![];
    // The hole of the first new row is one of nine columns, an outer one half as likely as an inner one: each of them once, what follows drawn.
    let mut met = 0u16;
    while tries.len() < if new > 0 { 9 } else { 1 } {
        let holes = rng.next();
        let next = observe(&future(&held.0, rng.next(), holes).0, dug, x.n);
        let mut share = 1.;
        if new > 0 {
            let hole = !next.rows[new - 1] & 1023;
            assert!(hole.count_ones() == 1);
            if met & hole != 0 {
                continue;
            }
            met |= hole;
            if hole & 0b1000000001 != 0 {
                share = 0.5
            }
        }
        tries.push((holes, seat.judge.forecast(&next), share))
    }
    // A board the judge cannot read never depends on what was revealed.
    if tries.iter().any(|t| t.1.is_none()) {
        assert!(tries.iter().all(|t| t.1.is_none()));
        let st = future(&held.0, rng.next(), rng.next()).0;
        held.0 = st;
        x.dug = dug;
        return None;
    }
    let all: Vec<(u64, char, f64, f64)> = tries.iter().flat_map(|t| t.1.as_ref().unwrap().iter().map(move |y| (t.0, y.0, y.1, t.2))).collect();
    let hope: Vec<f64> = all.iter().map(|y| fit.hope(left, rows, y.2)).collect();
    let part: Vec<f64> = all.iter().zip(&hope).map(|(y, h)| y.3 * h).collect();
    let mean = part.iter().sum::<f64>() / all.iter().map(|y| y.3).sum::<f64>();
    if mean == 0. {
        x.w = 0.;
        return None;
    }
    let i = rng.pick(&part);
    let st = loop {
        let st = future(&held.0, rng.next(), all[i].0).0;
        if st.next()[4] == all[i].1 {
            break st;
        }
    };
    x.w *= mean / x.hope;
    x.hope = hope[i];
    x.guess = x.n as f64 + fit.more(rows, all[i].2);
    let guess = leave.1.as_ref().map_or(x.guess, |f| x.n as f64 + f[0] + f[1] * rows as f64 + f[2] * all[i].2 as f64);
    x.left |= leave.0.get(x.n as usize).map_or(false, |&c| guess > c);
    x.dug = dug;
    held.0 = st;
    None
}
/// Copies drawn by weight, evenly spread. Each gets the same weight, one, and a board of its own.
fn redraw(pop: &[Copy], size: usize, rng: &mut Rng) -> Vec<Copy> {
    let sum: f64 = pop.iter().map(|x| x.w).sum();
    let (mut u, mut next) = (rng.unit(), Vec::with_capacity(size));
    let fresh = |x: &Copy| {
        let mut st = x.st.lock().unwrap().0.clone();
        st.own_rules(Ruleset::jstris_180());
        Copy { w: 1., st: Arc::new(Mutex::new(Held(st))), ..x.clone() }
    };
    for x in pop {
        u += x.w / sum * size as f64;
        while u >= 1. && next.len() < size {
            u -= 1.;
            next.push(fresh(x))
        }
    }
    // Rounding may lose the last one.
    while next.len() < size {
        next.push(fresh(pop.iter().rev().find(|x| x.w > 0.).unwrap()))
    }
    next
}
fn main() {
    let a: Vec<String> = std::env::args().skip(1).collect();
    let quick = Quick::new(&a[0]).expect("not the shipped networks");
    let net = Arc::new(Net::open(&a[0]).hurry(&quick));
    let list = |name: &str| std::env::var(name).ok().map(|x| x.split(',').map(|x| x.parse().unwrap()).collect::<Vec<f64>>());
    let leave = (list("LEAVE").unwrap_or_default(), list("LEAVE_FIT"));
    let until = list("UNTIL").map(|x| x[0] as u16);
    let free = list("FREE").map(|x| (x[0] as u16, until.expect("FREE needs UNTIL")));
    for line in std::io::stdin().lock().lines() {
        let seed: u64 = line.unwrap().trim().parse().unwrap();
        if a[1] == "trace" {
            let (mut e, mut judge) = (plain(&net, &quick), judge(&a[0], &quick));
            let (mut st, mut dug, mut n, mut rows) = (start(seed), 0u16, 0u16, vec![]);
            loop {
                let o = observe(&st, dug, n);
                let cost = judge.forecast(&o).map_or(f64::NAN, |v| v.iter().find(|x| x.0 == o.next[4]).unwrap().1);
                rows.push((n, 100 - dug, cost));
                let Decision::Play { mut inputs, .. } = e.decide(&o, None).unwrap() else { break };
                assert_eq!(inputs.pop(), Some(Input::HD));
                st.run(inputs);
                dug += st.hard_drop().1 as u16;
                n += 1;
                if dug == 100 || st.is_top_out() {
                    break;
                }
            }
            for (k, r, c) in rows {
                println!("{seed},{},{k},{r},{c:.3}", if dug == 100 { n } else { 999 })
            }
            continue;
        }
        let fit = Fit(a[1].split(',').map(|x| x.parse().unwrap()).collect::<Vec<f64>>().try_into().unwrap());
        let target: u16 = a[2].parse().unwrap();
        let v: Vec<f64> = a[3].split(':').map(|x| x.parse().unwrap()).collect();
        let (many, line, keep, threads) = (v[0] as usize, v[1], v[2] as usize, a[4].parse::<usize>().unwrap());
        let mut rng = Rng(seed);
        // Openings come in favour of a fast finish too, each one out of 32.
        let mut eye = judge(&a[0], &quick);
        let first: Vec<Copy> = (0..many).map(|root| {
            let mut each: Vec<Stacker> = (0..32).map(|_| start(rng.next())).collect();
            let cost: Vec<Option<f64>> = each.iter().map(|st| {
                let o = observe(st, 0, 0);
                eye.forecast(&o).map(|v| v.iter().find(|x| x.0 == o.next[4]).unwrap().1)
            }).collect();
            let hope: Vec<f64> = cost.iter().map(|c| c.map_or(0., |c| fit.hope(target as f64, 100., c))).collect();
            let i = rng.pick(&hope);
            Copy { st: Arc::new(Mutex::new(Held(each.swap_remove(i)))), dug: 0, n: 0, hope: hope[i], guess: fit.more(100., cost[i].unwrap()), w: hope.iter().sum::<f64>() / 32., root, left: false }
        }).collect();
        // Plays every copy on that is not `done`, a lock at a time, until none is left. The numbers do not depend on the number of threads.
        let play = |spec: &str, pop: &mut Vec<Copy>, done: &dyn Fn(&Copy) -> bool, salt: u64| {
            let clock = Instant::now();
            let mut seats: Vec<Seat> = (0..threads).map(|_| seat(&a[0], &net, &quick, spec)).collect();
            let (mut rng, size, mut norm) = (Rng(seed ^ salt), pop.len(), 1.);
            let (mut mass, mut stay, mut roots) = (vec![0.; target as usize + 1], vec![0.; target as usize + 1], vec![0.; many]);
            let (boxed, mut resampled, mut locks, mut noise) = (AtomicUsize::new(0), 0, 0, 0.);
            loop {
                let at: Vec<usize> = (0..size).filter(|&i| pop[i].w > 0. && !done(&pop[i])).collect();
                if at.is_empty() {
                    break;
                }
                locks += at.len();
                let base = rng.next();
                let slots: Vec<Mutex<(Copy, Option<f64>)>> = at.iter().map(|&i| Mutex::new((pop[i].clone(), None))).collect();
                let next = AtomicUsize::new(0);
                std::thread::scope(|s| {
                    for seat in &mut seats {
                        let (slots, next, net, boxed, at, leave) = (&slots, &next, &net, &boxed, &at, &leave);
                        s.spawn(move || loop {
                            let j = next.fetch_add(1, Ordering::Relaxed);
                            let Some(slot) = slots.get(j) else { break };
                            let mut slot = slot.lock().unwrap();
                            let got = advance(&mut slot.0, seat, net, &fit, target, base ^ (at[j] as u64).wrapping_mul(0xd1342543de82ef95), boxed, leave, free);
                            slot.1 = got
                        });
                    }
                });
                let before: f64 = pop.iter().map(|x| x.w).sum();
                let (mut mean, mut square) = (0., 0.);
                for (&i, slot) in at.iter().zip(slots) {
                    let (x, got) = slot.into_inner().unwrap();
                    // Spread of what this lock does to the weights, a finish among them.
                    let gain = (got.unwrap_or(0.) + x.w) / pop[i].w - 1.;
                    mean += pop[i].w / before * gain;
                    square += pop[i].w / before * gain * gain;
                    if let Some(m) = got {
                        mass[x.n as usize] += norm * m / size as f64;
                        if !x.left {
                            stay[x.n as usize] += norm * m / size as f64
                        }
                        roots[x.root] += norm * m
                    }
                    pop[i] = x
                }
                noise += (square - mean * mean) / (1. + mean).powi(2).max(1e-9);
                let sum: f64 = pop.iter().map(|x| x.w).sum();
                if sum == 0. {
                    break;
                }
                if sum * sum / pop.iter().map(|x| x.w * x.w).sum::<f64>() < size as f64 / 2. {
                    resampled += 1;
                    norm *= sum / size as f64;
                    *pop = redraw(pop, size, &mut rng)
                }
            }
            let changed: u64 = seats.iter().map(|s| if let Who::Slow(s) = &s.who { s.count[1] } else { 0 }).sum();
            (norm, [mass, stay], roots, [resampled, boxed.into_inner()], clock.elapsed().as_secs_f64(), changed, locks, noise)
        };
        let effective = |r: &[f64]| { let s: f64 = r.iter().sum(); if s > 0. { s * s / r.iter().map(|x| x * x).sum::<f64>() } else { 0. } };
        let mut pop = first;
        let (norm, _, _, [resampled, boxed], time, _, locks, noise) = play("plain", &mut pop, &|x| x.guess <= line, 0x243f6a8885a308d3);
        let w = norm * pop.iter().map(|x| x.w).sum::<f64>() / many as f64;
        let mut r = vec![0.; many];
        pop.iter().for_each(|x| r[x.root] += x.w);
        let alive = pop.iter().filter(|x| x.w > 0.).count();
        println!("{seed},start,{alive},{:.1},{resampled},{boxed},{time:.0},{:.2},0,{locks},{noise:.2},{w:.4e},{:.1},{:.1}", effective(&r), time * threads as f64 / locks as f64,
            pop.iter().map(|x| x.w * x.n as f64).sum::<f64>() / pop.iter().map(|x| x.w).sum::<f64>(), pop.iter().map(|x| x.w * x.dug as f64).sum::<f64>() / pop.iter().map(|x| x.w).sum::<f64>());
        if w == 0. {
            continue;
        }
        let from = rng.next();
        for (j, spec) in a[5..].iter().enumerate() {
            let (spec, times) = spec.split_once('*').map_or((&spec[..], 1), |x| (x.0, x.1.parse().unwrap()));
            let mut pop = redraw(&pop, keep * times, &mut Rng(from));
            let (norm, mass, roots, [resampled, boxed], time, changed, locks, noise) = play(spec, &mut pop, &|x| until.map_or(false, |n| x.n >= n), 0x13198a2e03707344 ^ (j as u64) << 40);
            if until.is_some() {
                let sum: f64 = pop.iter().map(|x| x.w).sum();
                let mean = |f: &dyn Fn(&Copy) -> f64| pop.iter().map(|x| x.w * f(x)).sum::<f64>() / sum;
                println!("{seed},{},{alive},{},{resampled},{boxed},{time:.0},{:.2},{changed},{locks},{noise:.3},{:.5e},{:.2},{:.2},{:.3}", spec.replace(',', " "), pop.len(), time * threads as f64 / locks as f64,
                    w * norm * sum / pop.len() as f64, mean(&|x| x.dug as f64), mean(&|x| x.guess), mean(&|x| (x.guess > line.min(177.)) as u8 as f64));
                continue;
            }
            for (mass, more) in mass.iter().zip(["", "+leave"]).take(if leave.0.is_empty() { 1 } else { 2 }) {
                let mut sum = 0.;
                let tail: Vec<f64> = mass.iter().map(|x| { sum += w * x; sum }).collect();
                println!("{seed},{}{more},{alive},{:.1},{resampled},{boxed},{time:.0},{:.2},{changed},{locks},{noise:.2},{}", spec.replace(',', " "), effective(&roots), time * threads as f64 / locks as f64, tail[target as usize - 12..].iter().map(|x| format!("{x:.4e}")).collect::<Vec<_>>().join(","))
            }
        }
    }
}
