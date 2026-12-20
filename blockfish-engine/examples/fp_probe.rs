//! First-principles scaling & diagnostic probe on DEV seeds.
use block_stacker::{Config, Ruleset, Stacker};
use blockfish::{
    ai::{
        fast::color_to_idx,
        kite::fp::{FpConfig, FpPilot},
        BagTracker, BeamConfig, FastAI, GameContext, LandingCache, Snapshot,
    },
    Input, StackerExt,
};
use std::{
    convert::TryFrom,
    fs,
    rc::Rc,
    sync::{
        atomic::{AtomicUsize, Ordering},
        Arc, Mutex,
    },
    thread,
    time::Instant,
};

fn thread_cpu_us() -> u64 {
    let mut ts = libc::timespec {
        tv_sec: 0,
        tv_nsec: 0,
    };
    unsafe {
        libc::clock_gettime(libc::CLOCK_THREAD_CPUTIME_ID, &mut ts);
    }
    (ts.tv_sec as u64) * 1_000_000 + (ts.tv_nsec as u64) / 1_000
}

fn precompute_oracle_streams(seed: u64) -> (Vec<u8>, Vec<u64>) {
    let cfg = Config::jstris_100l(Some(seed));
    let rng = block_stacker::random::prng_from_seed(seed);
    let cheese_rng = block_stacker::random::prng_from_seed(seed ^ 0x9E3779B97F4A7C15);
    let bag: Vec<char> = "IOTSZJL".chars().collect();
    let mut pieces_gen = if cfg.jstris_first_bag {
        block_stacker::random::Pieces::with_jstris_first_bag(rng, bag)
    } else {
        block_stacker::random::Pieces::with_random_bag(rng, bag)
    };
    let mut holes_gen =
        block_stacker::random::CheeseCols::with_kernel(cheese_rng, 10, cfg.garbage.hole_kernel);
    let mut pieces = Vec::with_capacity(400);
    for _ in 0..400 {
        let c = blockfish::Color::try_from(pieces_gen.next()).unwrap();
        pieces.push(color_to_idx(c) as u8);
    }
    let mut holes = Vec::with_capacity(120);
    for _ in 0..120 {
        let col = holes_gen.next_col();
        holes.push(1u64 << col);
    }
    (pieces, holes)
}

#[derive(Clone, Debug)]
struct GameResult {
    seed: u64,
    pieces: u16,
    digs_159: u16,
    digs_161: u16,
    ckpts: [u16; 8], // digs at locks 18, 36, 54, 72, 90, 108, 126, 144
    cpu_ms: f64,
    fallbacks: usize,
    topout: bool,
}

fn run_game(
    seed: u64,
    cfg: FpConfig,
    oracle_mode: u8,
    rich_weights: Option<Arc<[i16; blockfish::ai::kite::rich::RICH_SIZE]>>,
    rules: &Rc<Ruleset>,
) -> GameResult {
    let mut st = Stacker::new(rules.clone(), Config::jstris_100l(Some(seed)));
    let mut ai = FastAI::new(BeamConfig {
        jstris_official_rules: true,
        ..Default::default()
    });
    ai.set_landing_cache(LandingCache::On);
    let mut pilot = FpPilot::with_rich(cfg, rich_weights);
    let mut bag = BagTracker::new();

    let (oracle_pieces, oracle_holes) = if oracle_mode > 0 {
        precompute_oracle_streams(seed)
    } else {
        (vec![], vec![])
    };

    let mut remaining: u16 = 100;
    let mut locked: u16 = 0;
    let mut digs_159: u16 = 0;
    let mut digs_161: u16 = 0;
    let mut ckpts = [0u16; 8];
    let mut topout = false;
    let cpu0 = thread_cpu_us();

    while remaining > 0 && locked < 400 {
        if locked > 0 && locked % 18 == 0 && (locked / 18) <= 8 {
            ckpts[(locked / 18 - 1) as usize] = 100 - remaining;
        }
        if locked == 159 {
            digs_159 = 100 - remaining;
        }
        if locked == 161 {
            digs_161 = 100 - remaining;
        }
        if st.is_top_out() {
            topout = true;
            break;
        }
        let s: Snapshot = st.snapshot().expect("snapshot");
        let g = st.garbage_rows() as u16;
        let ctx = GameContext {
            garbage_rows: Some(g),
            remaining_garbage: Some(remaining),
            next_bag_mask: Some(bag.observe(s.hold, &s.queue)),
        };
        let choice = if oracle_mode > 0 {
            let consumed = locked as usize + usize::from(s.hold.is_some()) + 6;
            let cleared = (100 - remaining) as usize;
            let visible_end = cleared + g as usize;
            let fut_p = if consumed < oracle_pieces.len() {
                &oracle_pieces[consumed..]
            } else {
                &[]
            };
            let fut_h = if visible_end < oracle_holes.len() {
                &oracle_holes[visible_end..]
            } else {
                &[]
            };
            pilot.decide_oracle(&mut ai, &s, ctx, fut_p, fut_h, oracle_mode)
        } else {
            pilot.decide(&mut ai, &s, ctx, locked as usize)
        };
        let Some((_, mut inputs, _, _)) = choice else {
            topout = true;
            break;
        };
        assert_eq!(inputs.pop(), Some(Input::HD));
        st.run(inputs);
        let dug = st.hard_drop().1 as u16;
        remaining -= dug;
        locked += 1;
    }
    for j in 0..8 {
        if locked <= (j as u16 + 1) * 18 && remaining == 0 {
            ckpts[j] = 100;
        }
    }
    if locked <= 159 && remaining == 0 {
        digs_159 = 100;
    }
    if locked <= 161 && remaining == 0 {
        digs_161 = 100;
    }
    let cpu_ms = (thread_cpu_us().saturating_sub(cpu0)) as f64 / 1000.0;
    GameResult {
        seed,
        pieces: if topout { 999 } else { locked },
        digs_159,
        digs_161,
        ckpts,
        cpu_ms,
        fallbacks: pilot.fallbacks,
        topout,
    }
}

fn main() {
    let args: Vec<String> = std::env::args().collect();
    let mut seeds_file = "research/first_principles/dev/dev_64.txt".to_string();
    let mut n_seeds: usize = 32;
    let mut threads: usize = 4;
    let mut oracle_mode: u8 = 0;
    let mut cfg = FpConfig::default();
    let mut label = "custom".to_string();
    let mut rich_path: Option<String> = None;
    let mut csv_path: Option<String> = None;

    let mut i = 1;
    while i < args.len() {
        match args[i].as_str() {
            "--seeds" => { i += 1; seeds_file = args[i].clone(); }
            "--n" => { i += 1; n_seeds = args[i].parse().unwrap(); }
            "--threads" => { i += 1; threads = args[i].parse().unwrap(); }
            "--label" => { i += 1; label = args[i].clone(); }
            "--rich-weights" => { i += 1; rich_path = Some(args[i].clone()); }
            "--csv" => { i += 1; csv_path = Some(args[i].clone()); }
            "--oracle" => { oracle_mode = 1; }
            "--oracle-mode" => { i += 1; oracle_mode = args[i].parse().unwrap(); }
            "--expectimax" => { i += 1; cfg.expectimax_k = args[i].parse().unwrap(); }
            "--w" => { i += 1; cfg.w = args[i].parse().unwrap(); }
            "--width" => { i += 1; cfg.width = args[i].parse().unwrap(); }
            "--worlds" => { i += 1; cfg.worlds = args[i].parse().unwrap(); }
            "--horizon" => { i += 1; cfg.horizon = args[i].parse().unwrap(); }
            "--margin" => { i += 1; cfg.margin = args[i].parse().unwrap(); }
            "--prior" => { i += 1; cfg.prior = args[i].parse().unwrap(); }
            "--strat-fix" => { cfg.stratified_fix = true; }
            "--agg" => { i += 1; cfg.agg_mode = args[i].parse().unwrap(); }
            "--temp" => { i += 1; cfg.world_temp = args[i].parse().unwrap(); }
            "--mid-factor" => { i += 1; cfg.mid_factor = args[i].parse().unwrap(); }
            "--eg-rem" => { i += 1; cfg.endgame_rem = args[i].parse().unwrap(); }
            "--eg-horizon" => { i += 1; cfg.endgame_horizon = args[i].parse().unwrap(); }
            "--eg-worlds" => { i += 1; cfg.endgame_worlds = args[i].parse().unwrap(); }
            "--eg-w" => { i += 1; cfg.endgame_w = args[i].parse().unwrap(); }
            "--eg-width" => { i += 1; cfg.endgame_width = args[i].parse().unwrap(); }
            "--blend" => { cfg.blend_eval = true; }
            "--pace-boost" => { cfg.pace_boost = true; }
            other => panic!("unknown arg: {}", other),
        }
        i += 1;
    }

    let rich_weights = rich_path.map(|p| {
        Arc::new(blockfish::ai::kite::rich::load_rich_weights(&p))
    });

    let seeds: Vec<u64> = fs::read_to_string(&seeds_file)
        .expect("read seeds")
        .lines()
        .filter(|l| !l.trim().is_empty())
        .take(n_seeds)
        .map(|l| l.trim().parse::<u64>().unwrap())
        .collect();

    let t0 = Instant::now();
    let idx = Arc::new(AtomicUsize::new(0));
    let out = Arc::new(Mutex::new(Vec::<(usize, GameResult)>::new()));
    let seeds = Arc::new(seeds);

    let mut handles = Vec::new();
    for _ in 0..threads {
        let idx = idx.clone();
        let out = out.clone();
        let seeds = seeds.clone();
        let rw = rich_weights.clone();
        handles.push(thread::spawn(move || {
            let rules = Rc::new(Ruleset::jstris_180());
            loop {
                let k = idx.fetch_add(1, Ordering::Relaxed);
                if k >= seeds.len() {
                    break;
                }
                let res = run_game(seeds[k], cfg, oracle_mode, rw.clone(), &rules);
                out.lock().unwrap().push((k, res));
            }
        }));
    }
    for h in handles {
        h.join().unwrap();
    }
    let mut results = Arc::try_unwrap(out).unwrap().into_inner().unwrap();
    results.sort_by_key(|(k, _)| *k);

    if let Some(ref path) = csv_path {
        let mut s = String::from(
            "idx,seed,pieces,digs_159,digs_161,d18,d36,d54,d72,d90,d108,d126,d144,cpu_ms,fallbacks,topout\n",
        );
        for (k, r) in &results {
            s.push_str(&format!(
                "{},{},{},{},{},{},{},{},{},{},{},{},{},{:.2},{},{}\n",
                k,
                r.seed,
                r.pieces,
                r.digs_159,
                r.digs_161,
                r.ckpts[0],
                r.ckpts[1],
                r.ckpts[2],
                r.ckpts[3],
                r.ckpts[4],
                r.ckpts[5],
                r.ckpts[6],
                r.ckpts[7],
                r.cpu_ms,
                r.fallbacks,
                r.topout as u8
            ));
        }
        fs::write(path, s).expect("write csv");
    }

    let n = results.len() as f64;
    let pieces: Vec<f64> = results.iter().map(|(_, r)| r.pieces as f64).collect();
    let mean = pieces.iter().sum::<f64>() / n;
    let sd = (pieces.iter().map(|x| (x - mean).powi(2)).sum::<f64>() / (n - 1.0).max(1.0)).sqrt();
    let mut sorted_p: Vec<u16> = results.iter().map(|(_, r)| r.pieces).collect();
    sorted_p.sort();
    let best = sorted_p[0];
    let med = sorted_p[sorted_p.len() / 2];
    let worst = *sorted_p.last().unwrap();
    let le175 = results.iter().filter(|(_, r)| r.pieces <= 175).count();
    let le170 = results.iter().filter(|(_, r)| r.pieces <= 170).count();
    let le165 = results.iter().filter(|(_, r)| r.pieces <= 165).count();
    let le159 = results.iter().filter(|(_, r)| r.pieces <= 159).count();
    let mean_d159 = results.iter().map(|(_, r)| r.digs_159 as f64).sum::<f64>() / n;
    let mean_cpu_s = results.iter().map(|(_, r)| r.cpu_ms).sum::<f64>() / (n * 1000.0);
    let total_fb: usize = results.iter().map(|(_, r)| r.fallbacks).sum();
    let topouts = results.iter().filter(|(_, r)| r.topout).count();

    println!(
        "{:<18} | n={:2} | mean={:6.2} ± {:4.2} | best={:3} med={:3} max={:3} | <=175:{:2} <=170:{:2} <=165:{:2} <=159:{:2} | d159={:5.2} | cpu={:5.2}s/g | fb={:3} to={} | wall={:.1}s",
        label, results.len(), mean, sd, best, med, worst, le175, le170, le165, le159, mean_d159, mean_cpu_s, total_fb, topouts, t0.elapsed().as_secs_f64()
    );
}
