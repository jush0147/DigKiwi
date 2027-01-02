//! Unbiased Guided Sequential Monte Carlo (Importance Sampling) harness for rare 100L finishes (<=165 / <=156).
//! Ported from #285 (`tail.rs`) onto current `origin/main` (#430 all-in + #451 refitted Cheap Patient).
//!
//! All players observe ONLY the strict Next-5 public Observation (`Engine::decide(&o, None)`).
//! Guiding (`Guide::forecast` + `Fit`) shapes ONLY offline reveal proposals, with exact importance weights
//! canceling out every proposal factor so every group yields an exactly unbiased estimate of P(locks <= k).
//!
//! Usage:
//!   tail_cheap_luck --verify
//!   tail_cheap_luck FIT TARGET MANY:LINE:KEEP THREADS START ARM1[*M] ARM2[*M] ... < seeds
//!   e.g.:
//!   GUIDE_LITE=1 tail_cheap_luck -8.92,1.8660,1.363,0.7540,0.5299 165 32:177:32 4 allin allin cheap_luck usual_luck*1 < seeds
use block_stacker::{Config, PieceType, Ruleset, Stacker};
use blockfish::{
    decision::{Decision, Engine, Guide, Observation, SoftRule, SteadySpend, Strategy, COEF_135},
    Input, StackerExt,
};
use std::{
    convert::TryInto,
    io::BufRead,
    rc::Rc,
    sync::{
        atomic::{AtomicUsize, Ordering},
        Arc, Mutex,
    },
    time::{Duration, Instant},
};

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
        (self.next() >> 11) as f64 / (1u64 << 53) as f64
    }
    fn pick(&mut self, weights: &[f64]) -> usize {
        let mut u = self.unit() * weights.iter().sum::<f64>();
        for (i, &w) in weights.iter().enumerate() {
            u -= w;
            if u < 0. {
                return i;
            }
        }
        weights.iter().rposition(|&x| x > 0.).unwrap()
    }
}

/// The normal distribution function, accurate far into the lower tail (#285 tail.rs).
fn below(z: f64) -> f64 {
    if z > -5. {
        let t = 1. / (1. + 0.3275911 * z.abs() / std::f64::consts::SQRT_2);
        let e = t
            * (0.254829592
                + t * (-0.284496736 + t * (1.421413741 + t * (-1.453152027 + t * 1.061405429))))
            * (-z * z / 2.).exp();
        return if z < 0. { e / 2. } else { 1. - e / 2. };
    }
    (-z * z / 2.).exp() / (2. * std::f64::consts::PI).sqrt() / -z
        * (1. - 1. / (z * z) + 3. / z.powi(4))
}

#[derive(Clone, Copy)]
struct Fit([f64; 5]);
impl Fit {
    fn more(&self, rows: f64, cost: f64) -> f64 {
        self.0[0] + self.0[1] * rows + self.0[2] * cost
    }
    fn hope(&self, left: f64, rows: f64, cost: f64) -> f64 {
        below((left + 0.5 - self.more(rows, cost)) / (self.0[3].powi(2) + self.0[4].powi(2) * rows).sqrt())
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

const NAMES: &str = "IJLOSTZ";
fn residual(o: &Observation) -> Vec<PieceType> {
    let m = o.bag_mask().unwrap();
    NAMES
        .chars()
        .filter(|&c| m >> blockfish::ai::fast::color_to_idx(c.try_into().unwrap()) & 1 != 0)
        .collect()
}

#[derive(Clone)]
struct CopyState {
    st: Arc<Mutex<Held>>,
    dug: u16,
    n: u16,
    hope: f64,
    guess: f64,
    w: f64,
    root: usize,
}

/// Each `CopyState` owns an independent `Rc<Ruleset>` via `own_rules`, never shared across threads.
struct Held(Stacker);
unsafe impl Send for Held {}

struct Seat {
    engine: Engine,
    guide: Guide,
}

fn make_engine(spec: &str, target: u16, line: u16) -> Engine {
    let mut e = Engine::new(Strategy::WideV2).unwrap();
    e.sample(4, 1);
    e.learn();
    e.aim(target);
    match spec {
        "plain" => (),
        "allin" => {
            e.even();
            e.fill();
            e.steady(SteadySpend { ms: 0, threads: 1, ..SteadySpend::CHEAP });
        }
        "allin_36" => {
            e.even();
            e.fill();
            e.steady(SteadySpend { cap: 36, ms: 0, threads: 1, ..SteadySpend::CHEAP });
        }
        "cheap_luck" => {
            e.even();
            e.fill();
            e.patience_cheap_refit(line, target, 4, 80, 1, Duration::ZERO);
            e.steady(SteadySpend { ms: 0, threads: 1, ..SteadySpend::CHEAP });
        }
        "cheap_luck_36" => {
            e.even();
            e.fill();
            e.patience_cheap_refit(line, target, 4, 36, 1, Duration::ZERO);
            e.steady(SteadySpend { cap: 36, ms: 0, threads: 1, ..SteadySpend::CHEAP });
        }
        "cheap_luck_unrefit" => {
            e.even();
            e.fill();
            e.patience_cheap(line, target, 4, 80, 1, Duration::ZERO);
            e.steady(SteadySpend { ms: 0, threads: 1, ..SteadySpend::CHEAP });
        }
        "usual_luck" => {
            e.even();
            e.fill();
            e.patience(line, target, 1, Duration::ZERO);
            e.steady(SteadySpend { ms: 0, threads: 1, ..SteadySpend::CHEAP });
        }
        "usual_luck_plain" => {
            e.patience(line, target, 1, Duration::ZERO);
        }
        "soft_only_96" => {
            e.even();
            e.fill();
            e.steady(SteadySpend { ms: 0, threads: 1, ..SteadySpend::CHEAP });
            e.soft(SoftRule::soft_only_96(line));
        }
        "soft_spread_96" => {
            e.even();
            e.fill();
            e.steady(SteadySpend { ms: 0, threads: 1, ..SteadySpend::CHEAP });
            e.soft(SoftRule {
                scale: 0.5,
                pure_spread: true,
                coef: COEF_135,
                ..SoftRule::soft_steady_96(line)
            });
        }
        "soft_spread_96_c36" => {
            e.even();
            e.fill();
            e.steady(SteadySpend { cap: 36, ms: 0, threads: 1, ..SteadySpend::CHEAP });
            e.soft(SoftRule {
                scale: 0.5,
                pure_spread: true,
                coef: COEF_135,
                ..SoftRule::soft_steady_96(line)
            });
        }
        "soft_prior_96" => {
            e.even();
            e.fill();
            e.steady(SteadySpend { ms: 0, threads: 1, ..SteadySpend::CHEAP });
            e.soft(SoftRule {
                scale: 0.6,
                pure_spread: false,
                coef: COEF_135,
                ..SoftRule::soft_steady_96(line)
            });
        }
        other => panic!("unknown arm spec: {}", other),
    }
    e
}

fn start_stacker(seed: u64) -> Stacker {
    Stacker::new(Rc::new(Ruleset::jstris_180()), Config::jstris_100l(Some(seed)))
}

fn advance(
    x: &mut CopyState,
    seat: &mut Seat,
    fit: &Fit,
    target: u16,
    seed: u64,
    boxed: &AtomicUsize,
) -> Option<f64> {
    let mut rng = Rng(seed);
    let mut held = x.st.lock().unwrap();
    let o = observe(&held.0, x.dug, x.n);
    let Ok(Decision::Play { inputs: mut keys, .. }) = seat.engine.decide(&o, None) else {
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
    let mut tries = vec![];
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
                share = 0.5;
            }
        }
        tries.push((holes, seat.guide.forecast(&next), share));
    }
    if tries.iter().any(|t| t.1.is_none()) {
        assert!(tries.iter().all(|t| t.1.is_none()));
        let st = future(&held.0, rng.next(), rng.next()).0;
        held.0 = st;
        x.dug = dug;
        return None;
    }
    let all: Vec<(u64, char, f64, f64)> = tries
        .iter()
        .flat_map(|t| t.1.as_ref().unwrap().iter().map(move |y| (t.0, y.0, y.1, t.2)))
        .collect();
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
    x.dug = dug;
    held.0 = st;
    None
}

fn redraw(pop: &[CopyState], size: usize, rng: &mut Rng) -> Vec<CopyState> {
    let sum: f64 = pop.iter().map(|x| x.w).sum();
    let (mut u, mut next) = (rng.unit(), Vec::with_capacity(size));
    let fresh = |x: &CopyState| {
        let mut st = x.st.lock().unwrap().0.clone();
        st.own_rules(Ruleset::jstris_180());
        CopyState {
            w: 1.,
            st: Arc::new(Mutex::new(Held(st))),
            ..x.clone()
        }
    };
    for x in pop {
        u += x.w / sum * size as f64;
        while u >= 1. && next.len() < size {
            u -= 1.;
            next.push(fresh(x));
        }
    }
    while next.len() < size {
        next.push(fresh(pop.iter().rev().find(|x| x.w > 0.).unwrap()));
    }
    next
}

fn fnv1a(s: &str) -> u64 {
    let mut h = 0xcbf29ce484222325u64;
    for b in s.as_bytes() {
        h = (h ^ *b as u64).wrapping_mul(0x100000001b3);
    }
    h
}

fn run_group(
    seed: u64,
    fit: Fit,
    target: u16,
    many: usize,
    line: f64,
    keep: usize,
    threads: usize,
    start_arm: &str,
    arms: &[String],
    base_guide: &Guide,
    stream: bool,
) -> Vec<String> {
    let line_u16 = line.round() as u16;
    let mut rng = Rng(seed);
    let mut eye = base_guide.clone_seat();
    let first: Vec<CopyState> = (0..many)
        .map(|root| {
            let mut each: Vec<Stacker> = (0..32).map(|_| start_stacker(rng.next())).collect();
            let cost: Vec<Option<f64>> = each.iter().map(|st| eye.cost(&observe(st, 0, 0))).collect();
            let hope: Vec<f64> = cost
                .iter()
                .map(|c| c.map_or(0., |c| fit.hope(target as f64, 100., c)))
                .collect();
            let i = rng.pick(&hope);
            CopyState {
                st: Arc::new(Mutex::new(Held(each.swap_remove(i)))),
                dug: 0,
                n: 0,
                hope: hope[i],
                guess: fit.more(100., cost[i].unwrap()),
                w: hope.iter().sum::<f64>() / 32.,
                root,
            }
        })
        .collect();

    let play = |spec: &str, pop: &mut Vec<CopyState>, done: &dyn Fn(&CopyState) -> bool, salt: u64| {
        let clock = Instant::now();
        let mut seats: Vec<Seat> = (0..threads)
            .map(|_| Seat {
                engine: make_engine(spec, target, line_u16),
                guide: base_guide.clone_seat(),
            })
            .collect();
        let (mut rng, size, mut norm) = (Rng(seed ^ salt), pop.len(), 1.);
        let (mut mass, mut roots) = (vec![0.; target as usize + 1], vec![0.; many]);
        let (boxed, mut resampled, mut locks, mut noise) = (AtomicUsize::new(0), 0, 0, 0.);
        loop {
            let at: Vec<usize> = (0..size).filter(|&i| pop[i].w > 0. && !done(&pop[i])).collect();
            if at.is_empty() {
                break;
            }
            locks += at.len();
            let base = rng.next();
            let slots: Vec<Mutex<(CopyState, Option<f64>)>> =
                at.iter().map(|&i| Mutex::new((pop[i].clone(), None))).collect();
            let next = AtomicUsize::new(0);
            std::thread::scope(|s| {
                for seat in &mut seats {
                    let (slots, next, boxed, at) = (&slots, &next, &boxed, &at);
                    s.spawn(move || loop {
                        let j = next.fetch_add(1, Ordering::Relaxed);
                        let Some(slot) = slots.get(j) else { break };
                        let mut slot = slot.lock().unwrap();
                        let got = advance(
                            &mut slot.0,
                            seat,
                            &fit,
                            target,
                            base ^ (at[j] as u64).wrapping_mul(0xd1342543de82ef95),
                            boxed,
                        );
                        slot.1 = got;
                    });
                }
            });
            let before: f64 = pop.iter().map(|x| x.w).sum();
            let (mut mean, mut square) = (0., 0.);
            for (&i, slot) in at.iter().zip(slots) {
                let (x, got) = slot.into_inner().unwrap();
                let gain = (got.unwrap_or(0.) + x.w) / pop[i].w - 1.;
                mean += pop[i].w / before * gain;
                square += pop[i].w / before * gain * gain;
                if let Some(m) = got {
                    mass[x.n as usize] += norm * m / size as f64;
                    roots[x.root] += norm * m;
                }
                pop[i] = x;
            }
            noise += (square - mean * mean) / (1. + mean).powi(2).max(1e-9);
            let sum: f64 = pop.iter().map(|x| x.w).sum();
            if sum == 0. {
                break;
            }
            if sum * sum / pop.iter().map(|x| x.w * x.w).sum::<f64>() < size as f64 / 2. {
                resampled += 1;
                norm *= sum / size as f64;
                *pop = redraw(pop, size, &mut rng);
            }
        }
        let (mut calls, mut switches, mut plays) = (0u64, 0u64, 0u64);
        for s in &seats {
            let (pc, psw, ppl) = s.engine.patient_stats();
            let (sc, ssw) = s.engine.soft_stats();
            let (stc, stsw, stpl) = s.engine.steady_stats();
            if pc > 0 {
                calls += pc;
                switches += psw;
                plays += ppl;
            } else if sc > 0 {
                calls += sc;
                switches += ssw;
                plays += stpl;
            } else {
                calls += stc;
                switches += stsw;
                plays += stpl;
            }
        }
        (
            norm,
            mass,
            roots,
            [resampled, boxed.into_inner()],
            clock.elapsed().as_secs_f64(),
            [calls, switches, plays],
            locks,
            noise,
        )
    };

    let effective = |r: &[f64]| {
        let s: f64 = r.iter().sum();
        if s > 0. {
            s * s / r.iter().map(|x| x * x).sum::<f64>()
        } else {
            0.
        }
    };

    let mut out = vec![];
    let mut emit = |row: String| {
        if stream {
            println!("{row}");
            use std::io::Write;
            let _ = std::io::stdout().flush();
        }
        out.push(row);
    };
    let mut pop = first;
    let (norm, _, _, [resampled, boxed], time, _, locks, noise) =
        play(start_arm, &mut pop, &|x| x.guess <= line, 0x243f6a8885a308d3);
    let w = norm * pop.iter().map(|x| x.w).sum::<f64>() / many as f64;
    let mut r = vec![0.; many];
    pop.iter().for_each(|x| r[x.root] += x.w);
    let alive = pop.iter().filter(|x| x.w > 0.).count();
    let wsum: f64 = pop.iter().map(|x| x.w).sum();
    let avg_lock = if wsum > 0. { pop.iter().map(|x| x.w * x.n as f64).sum::<f64>() / wsum } else { 0. };
    let avg_dug = if wsum > 0. { pop.iter().map(|x| x.w * x.dug as f64).sum::<f64>() / wsum } else { 0. };
    emit(format!(
        "{seed},start,{alive},{:.1},{resampled},{boxed},{time:.1},{:.3},0,{locks},{noise:.2},{w:.4e},{avg_lock:.1},{avg_dug:.1}",
        effective(&r),
        time * threads as f64 / locks.max(1) as f64,
    ));
    if w == 0. {
        return out;
    }
    let from = rng.next();
    for raw_spec in arms {
        let (spec, mult): (&str, usize) = raw_spec
            .split_once('*')
            .map_or((raw_spec.as_str(), 1), |(s, m)| (s, m.parse().unwrap()));
        let mut sub = redraw(&pop, keep * mult, &mut Rng(from));
        let (_, mass, roots, [resampled, boxed], time, [calls, switches, plays], locks, noise) =
            play(spec, &mut sub, &|_| false, 0x13198a2e03707344 ^ fnv1a(spec));
        let mut sum = 0.;
        let tail: Vec<f64> = mass.iter().map(|x| { sum += w * x; sum }).collect();
        let lo = (target as usize).saturating_sub(12);
        let tail_str = tail[lo..].iter().map(|x| format!("{x:.4e}")).collect::<Vec<_>>().join(",");
        emit(format!(
            "{seed},{spec},{alive},{:.1},{resampled},{boxed},{time:.1},{:.3},{switches}/{calls}/{plays},{locks},{noise:.2},{tail_str}",
            effective(&roots),
            time * threads as f64 / locks.max(1) as f64,
        ));
    }
    out
}

fn verify_parity() {
    let mut e = Engine::new(Strategy::WideV2).unwrap();
    e.sample(4, 4);
    e.learn();
    let mut st = start_stacker(7846402816084111374);
    let (mut dug, mut locks) = (0u16, 0u16);
    while dug < 100 {
        let o = observe(&st, dug, locks);
        let Ok(Decision::Play { mut inputs, .. }) = e.decide(&o, None) else {
            panic!("no move");
        };
        assert_eq!(inputs.pop(), Some(Input::HD));
        st.run(inputs);
        dug += st.hard_drop().1 as u16;
        locks += 1;
    }
    println!("VERIFY #265 plain(7846402816084111374) = {locks} locks");
    assert_eq!(locks, 184);

    let guide = Guide::new(true, 16, 8);
    let fit = Fit([-8.92, 1.8660, 1.363, 0.7540, 0.5299]);
    let arms = vec!["soft_spread_96".to_string(), "soft_only_96".to_string()];
    let r1 = run_group(42, fit, 175, 2, 180.0, 2, 1, "allin", &arms, &guide, false);
    let r4 = run_group(42, fit, 175, 2, 180.0, 2, 4, "allin", &arms, &guide, false);
    for (a, b) in r1.iter().zip(&r4) {
        let fa: Vec<&str> = a.split(',').collect();
        let fb: Vec<&str> = b.split(',').collect();
        assert_eq!(fa[0..6], fb[0..6], "SMC determinism mismatch (prefix)");
        assert_eq!(fa[8..], fb[8..], "SMC determinism mismatch (tail)");
    }
    println!("VERIFY SMC 1t == 4t bit-exact determinism PASSED:");
    for line in &r4 {
        println!("  {line}");
    }
}

fn main() {
    let a: Vec<String> = std::env::args().skip(1).collect();
    if a.first().map(|s| s.as_str()) == Some("--verify") {
        verify_parity();
        return;
    }
    let use_lite = std::env::var("GUIDE_LITE").map_or(true, |v| v != "0");
    let gspec: Vec<usize> = std::env::var("GUIDE_W")
        .unwrap_or_else(|_| "16:8".into())
        .split(':')
        .map(|x| x.parse().unwrap())
        .collect();
    let base_guide = Guide::new(use_lite, gspec[0], gspec[1]);
    let fit = Fit(
        a[0].split(',')
            .map(|x| x.parse().unwrap())
            .collect::<Vec<f64>>()
            .try_into()
            .unwrap(),
    );
    let target: u16 = a[1].parse().unwrap();
    let v: Vec<f64> = a[2].split(':').map(|x| x.parse().unwrap()).collect();
    let (many, line, keep) = (v[0] as usize, v[1], v[2] as usize);
    let threads: usize = a[3].parse().unwrap();
    let start_arm = &a[4];
    let arms = &a[5..];

    for line_in in std::io::stdin().lock().lines() {
        let s = line_in.unwrap();
        let s = s.trim();
        if s.is_empty() {
            continue;
        }
        let seed: u64 = s.parse().unwrap();
        let _ = run_group(seed, fit, target, many, line, keep, threads, start_arm, arms, &base_guide, true);
    }
}
