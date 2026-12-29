//! Direct rare-tail validation of #322 frozen Soft-Bound (Optimal Stopping DP):
//!   Mode 1 (--mode smc): Unbiased Feynman-Kac SMC multilevel splitting using
//!     exact shipped Engine::new(Strategy::WideV2) + sample(4, 1) + learn()
//!     and block-stacker's audited resample_unseen(). Tracks passive violation
//!     bitmasks for all frozen #322 rules (T in {165,161,156} x c0 in {4,8,12,16,20}).
//!   Mode 2 (--mode stopped): Native high-N stopped-run benchmark for exact E[tau]
//!     of DP-Cost(dig) and DP-Cost(lock) on fresh OS-random seeds.

use block_stacker::{Config, Ruleset, Stacker};
use blockfish::{
    ai::{fast::idx_to_color, BagTracker},
    decision::{Decision, Engine, Observation, Strategy},
    Input, StackerExt,
};
use serde_json::Value;
use std::{
    convert::TryInto,
    env,
    fs::{self, File},
    io::{BufRead, BufReader, BufWriter, Write},
    rc::Rc,
    sync::{
        atomic::{AtomicUsize, Ordering},
        Arc, Mutex,
    },
    thread,
    time::Instant,
};

const SMC_TARGETS: [u16; 3] = [165, 161, 156];
const SMC_C0S: [u16; 5] = [4, 8, 12, 16, 20];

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
        (self.next() >> 11) as f64 / 9007199254740992.0
    }
}

#[derive(Clone)]
struct FrozenModel {
    beta_pace: [f64; 2],
    beta_cost: [f64; 3],
    beta_eg: [f64; 2],
    // indexed by [t_idx 0..3][c_idx 0..5][d 0..100]
    th_cost: [[[f64; 100]; 5]; 3],
    th_pace: [[[f64; 100]; 5]; 3],
}

impl FrozenModel {
    fn load(path: &str) -> Self {
        let txt = fs::read_to_string(path).expect("read frozen_dp json");
        let v: Value = serde_json::from_str(&txt).expect("parse json");
        let cal = &v["calibration"];
        let arr2 = |k: &str| -> [f64; 2] {
            let a = cal[k].as_array().unwrap();
            [a[0].as_f64().unwrap(), a[1].as_f64().unwrap()]
        };
        let arr3 = |k: &str| -> [f64; 3] {
            let a = cal[k].as_array().unwrap();
            [
                a[0].as_f64().unwrap(),
                a[1].as_f64().unwrap(),
                a[2].as_f64().unwrap(),
            ]
        };
        let mut th_cost = [[[0.0f64; 100]; 5]; 3];
        let mut th_pace = [[[0.0f64; 100]; 5]; 3];
        for (ti, &t) in SMC_TARGETS.iter().enumerate() {
            for (ci, &c0) in SMC_C0S.iter().enumerate() {
                let entry = &v["dp"][t.to_string()][c0.to_string()];
                let tc = entry["cost"]["thresholds"].as_array().unwrap();
                let tp = entry["pace"]["thresholds"].as_array().unwrap();
                for d in 0..100 {
                    th_cost[ti][ci][d] = tc[d].as_f64().unwrap();
                    th_pace[ti][ci][d] = tp[d].as_f64().unwrap();
                }
            }
        }
        Self {
            beta_pace: arr2("beta_pace"),
            beta_cost: arr3("beta_cost"),
            beta_eg: arr2("beta_eg"),
            th_cost,
            th_pace,
        }
    }

    fn pred_pace(&self, d: usize) -> f64 {
        let rem = (100 - d) as f64;
        if d <= 85 {
            self.beta_pace[0] + self.beta_pace[1] * rem
        } else {
            self.beta_eg[0] + self.beta_eg[1] * rem
        }
    }

    fn pred_cost(&self, d: usize, wcost_rows: Option<f64>) -> f64 {
        if d <= 85 {
            if let Some(w) = wcost_rows {
                let rem = (100 - d) as f64;
                return self.beta_cost[0] + self.beta_cost[1] * rem + self.beta_cost[2] * w;
            }
        }
        self.pred_pace(d)
    }

    /// Update 45-bit passive violation mask:
    ///   bits  0..15: DP-Cost(dig)
    ///   bits 15..30: DP-Cost(lock)
    ///   bits 30..45: DP-Pace(d>=1)
    fn update_violations(
        &self,
        mask: &mut u64,
        lock: u16,
        d: usize,
        is_new_d: bool,
        wcost_rows: Option<f64>,
    ) {
        if d >= 100 {
            return;
        }
        let xp = lock as f64 + self.pred_pace(d);
        let xc = lock as f64 + self.pred_cost(d, wcost_rows);
        for ti in 0..3 {
            for ci in 0..5 {
                let idx = ti * 5 + ci;
                if xc > self.th_cost[ti][ci][d] {
                    *mask |= 1u64 << (15 + idx); // DP-Cost(lock)
                    if is_new_d {
                        *mask |= 1u64 << idx; // DP-Cost(dig)
                    }
                }
                if is_new_d && d >= 1 && xp > self.th_pace[ti][ci][d] {
                    *mask |= 1u64 << (30 + idx); // DP-Pace(d>=1)
                }
            }
        }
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

fn verify_shipped_parity() {
    let t0 = Instant::now();
    let rules = Rc::new(Ruleset::jstris_180());
    let mut engine = Engine::new(Strategy::WideV2).expect("WideV2");
    engine.sample(4, 1);
    engine.learn();
    let mut st = Stacker::new(rules, Config::jstris_100l(Some(7846402816084111374)));
    let (mut dug, mut locks) = (0u16, 0u16);
    while dug < 100 {
        let obs = observe(&st, dug, locks);
        let Ok(Decision::Play { mut inputs, .. }) = engine.decide(&obs, None) else {
            panic!("verify failed at lock {}", locks);
        };
        assert_eq!(inputs.pop(), Some(Input::HD));
        st.run(inputs);
        dug += st.hard_drop().1 as u16;
        locks += 1;
        if dug >= 100 {
            break;
        }
        assert!(!st.is_top_out());
    }
    assert_eq!(locks, 184, "expected 184, got {}", locks);
    eprintln!(
        "[VERIFY OK] shipped(7846402816084111374) == 184 (0 topouts, {:.2}s)",
        t0.elapsed().as_secs_f64()
    );
}

#[derive(Clone)]
struct Particle {
    st: Stacker,
    bag: BagTracker,
    d: u16,
    last_d_checked: i32,
    finish_lock: u16,
    last_wcost: Option<f64>,
    h: f64,
    root: usize,
    mask: u8,
    dead: bool,
    violated: u64,
}

impl Particle {
    fn observe_bag(&mut self) {
        let s = self.st.snapshot().unwrap();
        self.mask = self.bag.observe(s.hold, &s.queue);
    }
    fn branch(&mut self, rng: &mut Rng) {
        if self.dead || self.d >= 100 {
            return;
        }
        let residual = (0..7)
            .filter(|&i| self.mask & (1 << i) != 0)
            .map(|i| idx_to_color(i).as_char())
            .collect();
        self.st.resample_unseen(rng.next(), rng.next(), residual);
    }
}

struct SmcWinner {
    group_id: usize,
    group_seed: u64,
    root: usize,
    finish_lock: u16,
    mass: f64,
    violated: u64,
}

struct SmcGroupSummary {
    group_id: usize,
    group_seed: u64,
    final_norm: f64,
    min_ess: f64,
    final_families: usize,
    hits_165: usize,
    hits_161: usize,
    hits_156: usize,
    p_165: f64,
    p_161: f64,
    p_156: f64,
}

fn run_smc_group(
    engine: &mut Engine,
    model: &FrozenModel,
    group_id: usize,
    group_seed: u64,
    n_particles: usize,
    tilt: f64,
) -> (SmcGroupSummary, Vec<SmcWinner>) {
    let rules = Rc::new(Ruleset::jstris_180());
    let mut rng = Rng(group_seed);
    let mut pop: Vec<Particle> = (0..n_particles)
        .map(|root| {
            let mut p = Particle {
                st: Stacker::new(rules.clone(), Config::jstris_100l(Some(rng.next()))),
                bag: BagTracker::new(),
                d: 0,
                last_d_checked: -1,
                finish_lock: 0,
                last_wcost: None,
                h: 0.0,
                root,
                mask: 127,
                dead: false,
                violated: 0,
            };
            p.observe_bag();
            p
        })
        .collect();

    let mut norm = 1.0f64;
    let mut from = 0u16;
    let mut min_ess = n_particles as f64;
    let checkpoints: Vec<u16> = (7..=147).step_by(7).chain([165]).collect();
    let mut winners = Vec::new();
    let mut hits = [0usize; 3];
    let mut phat = [0.0f64; 3];
    let mut final_families = 0usize;
    let mut log_w = vec![0.0f64; n_particles];

    for &to in &checkpoints {
        let mut fam_counts = vec![0usize; n_particles];
        for (idx_p, x) in pop.iter_mut().enumerate() {
            for lock in from..to {
                if x.dead || x.d >= 100 {
                    break;
                }
                let obs = observe(&x.st, x.d, lock);
                let Ok(Decision::Play { mut inputs, .. }) = engine.decide(&obs, None) else {
                    x.dead = true;
                    break;
                };
                let wcost = engine.last_world_cost_milli().map(|v| v / 1000.0);
                x.last_wcost = wcost;
                let is_new_d = (x.d as i32) != x.last_d_checked;
                if is_new_d {
                    x.last_d_checked = x.d as i32;
                }
                model.update_violations(&mut x.violated, lock, x.d as usize, is_new_d, wcost);

                if inputs.pop() != Some(Input::HD) {
                    x.dead = true;
                    break;
                }
                x.st.run(inputs);
                let dug = x.st.hard_drop().1 as u16;
                assert!(dug <= 1);
                x.d += dug;
                if x.d >= 100 {
                    x.finish_lock = lock + 1;
                    break;
                }
                if x.st.is_top_out() {
                    x.dead = true;
                    break;
                }
                x.observe_bag();
            }

            let h = if to == 165 || x.dead {
                0.0
            } else if x.d >= 100 {
                -tilt * (x.finish_lock as f64 - 183.0)
            } else {
                let wc_clamped = x.last_wcost.map(|w| w.clamp(-2.5, 2.5));
                let exp_total = to as f64 + model.pred_cost(x.d as usize, wc_clamped);
                -tilt * (exp_total - 183.0)
            };
            if x.dead {
                log_w[idx_p] = f64::NEG_INFINITY;
            } else {
                log_w[idx_p] += h - x.h;
                fam_counts[x.root] += 1;
            }
            x.h = h;
        }

        let max_lw = log_w.iter().cloned().fold(f64::NEG_INFINITY, f64::max);
        if !max_lw.is_finite() {
            norm = 0.0;
            break;
        }
        let rel_w: Vec<f64> = log_w
            .iter()
            .map(|&lw| if lw.is_finite() { (lw - max_lw).exp() } else { 0.0 })
            .collect();
        let sum_rel: f64 = rel_w.iter().sum();
        let ess = if sum_rel > 0.0 {
            sum_rel * sum_rel / rel_w.iter().map(|a| a * a).sum::<f64>()
        } else {
            0.0
        };
        if to < 165 && ess < min_ess {
            min_ess = ess;
        }

        if to == 165 {
            final_families = fam_counts.iter().filter(|&&c| c > 0).count();
            for (idx_p, x) in pop.iter().enumerate() {
                if !x.dead && x.d >= 100 && log_w[idx_p].is_finite() {
                    let mass = norm * log_w[idx_p].exp() / n_particles as f64;
                    winners.push(SmcWinner {
                        group_id,
                        group_seed,
                        root: x.root,
                        finish_lock: x.finish_lock,
                        mass,
                        violated: x.violated,
                    });
                    for (ti, &t) in SMC_TARGETS.iter().enumerate() {
                        if x.finish_lock <= t {
                            hits[ti] += 1;
                            phat[ti] += mass;
                        }
                    }
                }
            }
            norm *= (sum_rel / n_particles as f64) * max_lw.exp();
            break;
        }

        // Adaptive systematic resampling only when ESS < 0.65 * N
        if ess < 0.65 * n_particles as f64 {
            norm *= (sum_rel / n_particles as f64) * max_lw.exp();
            let mut next = Vec::with_capacity(n_particles);
            let mut i = 0usize;
            let mut end = rel_w[0];
            let offset = rng.unit();
            for k in 0..n_particles {
                let at = (k as f64 + offset) * sum_rel / n_particles as f64;
                while i + 1 < n_particles && at >= end {
                    i += 1;
                    end += rel_w[i];
                }
                let mut child = pop[i].clone();
                child.branch(&mut rng);
                next.push(child);
            }
            pop = next;
            for lw in &mut log_w {
                *lw = 0.0;
            }
        }
        from = to;
    }

    (
        SmcGroupSummary {
            group_id,
            group_seed,
            final_norm: norm,
            min_ess,
            final_families,
            hits_165: hits[0],
            hits_161: hits[1],
            hits_156: hits[2],
            p_165: phat[0],
            p_161: phat[1],
            p_156: phat[2],
        },
        winners,
    )
}

fn run_stopped_game(
    engine: &mut Engine,
    model: &FrozenModel,
    seed: u64,
    ti: usize,
    ci: usize,
) -> (u16, u16, u16, bool, bool) {
    let rules = Rc::new(Ruleset::jstris_180());
    let mut st = Stacker::new(rules, Config::jstris_100l(Some(seed)));
    let (mut dug, mut locks) = (0u16, 0u16);
    let mut last_d: i32 = -1;
    let mut tau_lock: Option<u16> = None;
    let mut tau_pace: Option<u16> = None;
    let mut topout = false;
    let mut stopped_dig = false;

    while dug < 100 {
        if locks >= 600 {
            topout = true;
            break;
        }
        let obs = observe(&st, dug, locks);
        let Ok(Decision::Play { mut inputs, .. }) = engine.decide(&obs, None) else {
            topout = true;
            break;
        };
        let wcost = engine.last_world_cost_milli().map(|v| v / 1000.0);
        let d = dug as usize;
        let is_new_d = (d as i32) != last_d;
        if is_new_d {
            last_d = d as i32;
        }
        let xc = locks as f64 + model.pred_cost(d, wcost);
        let xp = locks as f64 + model.pred_pace(d);
        if tau_lock.is_none() && xc > model.th_cost[ti][ci][d] {
            tau_lock = Some(locks);
        }
        if tau_pace.is_none() && is_new_d && d >= 1 && xp > model.th_pace[ti][ci][d] {
            tau_pace = Some(locks);
        }
        if is_new_d && xc > model.th_cost[ti][ci][d] {
            stopped_dig = true;
            break;
        }

        if inputs.pop() != Some(Input::HD) {
            topout = true;
            break;
        }
        st.run(inputs);
        dug += st.hard_drop().1 as u16;
        locks += 1;
        if dug >= 100 {
            break;
        }
        if st.is_top_out() {
            topout = true;
            break;
        }
    }
    let t_dig = locks;
    let t_lck = tau_lock.unwrap_or(locks);
    let t_pac = tau_pace.unwrap_or(locks);
    (t_dig, t_lck, t_pac, !stopped_dig && !topout && dug >= 100, topout)
}

fn load_u64s(path: &str) -> Vec<u64> {
    let f = File::open(path).expect("open seeds");
    BufReader::new(f)
        .lines()
        .map(|l| l.unwrap().trim().to_string())
        .filter(|s| !s.is_empty() && !s.starts_with('#') && !s.starts_with("seed"))
        .map(|s| s.split(',').next().unwrap().parse::<u64>().unwrap())
        .collect()
}

fn main() {
    let args: Vec<String> = env::args().collect();
    let mut verify = false;
    let mut mode = String::new();
    let mut model_path = "research/optimal_stopping/frozen_dp_64.json".to_string();
    let mut seeds_path = String::new();
    let mut out_path = String::new();
    let mut out_winners = String::new();
    let mut workers = 4usize;
    let mut engine_threads = 1usize;
    let mut n_particles = 12usize;
    let mut tilt = 0.85f64;
    let mut target = 165u16;
    let mut c0 = 8u16;

    let mut i = 1;
    while i < args.len() {
        match args[i].as_str() {
            "--verify" => verify = true,
            "--mode" => { i += 1; mode = args[i].clone(); }
            "--model" => { i += 1; model_path = args[i].clone(); }
            "--seeds" => { i += 1; seeds_path = args[i].clone(); }
            "--out" => { i += 1; out_path = args[i].clone(); }
            "--winners" => { i += 1; out_winners = args[i].clone(); }
            "--workers" => { i += 1; workers = args[i].parse().unwrap(); }
            "--engine-threads" => { i += 1; engine_threads = args[i].parse().unwrap(); }
            "--particles" => { i += 1; n_particles = args[i].parse().unwrap(); }
            "--tilt" => { i += 1; tilt = args[i].parse().unwrap(); }
            "--target" => { i += 1; target = args[i].parse().unwrap(); }
            "--c0" => { i += 1; c0 = args[i].parse().unwrap(); }
            other => panic!("unknown arg: {}", other),
        }
        i += 1;
    }

    if verify {
        verify_shipped_parity();
    }
    if mode.is_empty() {
        return;
    }

    let model = Arc::new(FrozenModel::load(&model_path));
    let seeds = Arc::new(load_u64s(&seeds_path));
    let total = seeds.len();
    let next_idx = Arc::new(AtomicUsize::new(0));
    let done = Arc::new(AtomicUsize::new(0));
    let t0 = Instant::now();

    if mode == "stopped" {
        let ti = SMC_TARGETS.iter().position(|&t| t == target).expect("target in 165,161,156");
        let ci = SMC_C0S.iter().position(|&c| c == c0).expect("c0 in 4,8,12,16,20");
        if let Some(p) = std::path::Path::new(&out_path).parent() {
            let _ = fs::create_dir_all(p);
        }
        let mut w = BufWriter::new(File::create(&out_path).unwrap());
        writeln!(w, "seed,tau_dig,tau_lock,tau_pace_capped,finished,topout").unwrap();
        let writer = Arc::new(Mutex::new(w));

        let mut handles = Vec::new();
        for _ in 0..workers {
            let model = Arc::clone(&model);
            let seeds = Arc::clone(&seeds);
            let next_idx = Arc::clone(&next_idx);
            let done = Arc::clone(&done);
            let writer = Arc::clone(&writer);
            handles.push(thread::spawn(move || {
                let mut engine = Engine::new(Strategy::WideV2).expect("WideV2");
                engine.sample(4, 1);
                engine.learn();
                loop {
                    let idx = next_idx.fetch_add(1, Ordering::Relaxed);
                    if idx >= seeds.len() {
                        break;
                    }
                    let seed = seeds[idx];
                    let (td, tl, tp, fin, top) = run_stopped_game(&mut engine, &model, seed, ti, ci);
                    {
                        let mut wr = writer.lock().unwrap();
                        writeln!(wr, "{},{},{},{},{},{}", seed, td, tl, tp, fin as u8, top as u8).unwrap();
                    }
                    let d = done.fetch_add(1, Ordering::Relaxed) + 1;
                    if d % 64 == 0 || d == seeds.len() {
                        eprintln!(
                            "[stopped T={} c0={}] {}/{} ({:.1}s)",
                            target, c0, d, seeds.len(), t0.elapsed().as_secs_f64()
                        );
                    }
                }
            }));
        }
        for h in handles { h.join().unwrap(); }
        writer.lock().unwrap().flush().unwrap();
        eprintln!("Done {} stopped games in {:.2}s", total, t0.elapsed().as_secs_f64());
    } else if mode == "smc" {
        if let Some(p) = std::path::Path::new(&out_path).parent() {
            let _ = fs::create_dir_all(p);
        }
        let mut sw = BufWriter::new(File::create(&out_path).unwrap());
        writeln!(sw, "group_id,group_seed,final_norm,min_ess,final_families,hits_165,hits_161,hits_156,p_165,p_161,p_156").unwrap();
        let sw = Arc::new(Mutex::new(sw));

        let mut ww = BufWriter::new(File::create(&out_winners).unwrap());
        writeln!(ww, "group_id,group_seed,root,finish_lock,mass,violated_mask").unwrap();
        let ww = Arc::new(Mutex::new(ww));

        let mut handles = Vec::new();
        for _ in 0..workers {
            let model = Arc::clone(&model);
            let seeds = Arc::clone(&seeds);
            let next_idx = Arc::clone(&next_idx);
            let done = Arc::clone(&done);
            let sw = Arc::clone(&sw);
            let ww = Arc::clone(&ww);
            handles.push(thread::spawn(move || {
                let mut engine = Engine::new(Strategy::WideV2).expect("WideV2");
                engine.sample(4, engine_threads);
                engine.learn();
                loop {
                    let idx = next_idx.fetch_add(1, Ordering::Relaxed);
                    if idx >= seeds.len() {
                        break;
                    }
                    let gseed = seeds[idx];
                    let (sum, wins) = run_smc_group(&mut engine, &model, idx, gseed, n_particles, tilt);
                    {
                        let mut w = sw.lock().unwrap();
                        writeln!(
                            w,
                            "{},{},{:.6e},{:.2},{},{},{},{},{:.6e},{:.6e},{:.6e}",
                            sum.group_id, sum.group_seed, sum.final_norm, sum.min_ess, sum.final_families,
                            sum.hits_165, sum.hits_161, sum.hits_156, sum.p_165, sum.p_161, sum.p_156
                        ).unwrap();
                        w.flush().unwrap();
                    }
                    {
                        let mut w = ww.lock().unwrap();
                        for wi in &wins {
                            writeln!(
                                w,
                                "{},{},{},{},{:.6e},{}",
                                wi.group_id, wi.group_seed, wi.root, wi.finish_lock, wi.mass, wi.violated
                            ).unwrap();
                        }
                        w.flush().unwrap();
                    }
                    let d = done.fetch_add(1, Ordering::Relaxed) + 1;
                    eprintln!(
                        "[SMC N={} tilt={:.2}] group {}/{} done (hits 165/161/156 = {}/{}/{}, min_ess={:.1}, {:.1}s)",
                        n_particles, tilt, d, seeds.len(), sum.hits_165, sum.hits_161, sum.hits_156, sum.min_ess, t0.elapsed().as_secs_f64()
                    );
                }
            }));
        }
        for h in handles { h.join().unwrap(); }
        eprintln!("Done {} SMC groups in {:.2}s", total, t0.elapsed().as_secs_f64());
    } else {
        panic!("unknown mode: {}", mode);
    }
}
