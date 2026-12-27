//! Paired Real-100L Endgame Benchmark (rem <= 12) for Graded GOAL & Funnel h=14.
//!
//! Plays rem > 12 ONCE per seed using stock `origin/main` `wide_v2_48_net`,
//! then forks the exact `(Stacker, BagTracker, rem, locks)` state into all
//! endgame variants so every variant faces 100% identical endgame entry states.

use block_stacker::{Config, Ruleset, Stacker};
use blockfish::{
    ai::{kite::Pilot, BagTracker, BeamConfig, FastAI, GameContext, Snapshot},
    BasicMatrix, Color, Input, StackerExt,
};
use std::{
    collections::hash_map::RandomState,
    convert::TryFrom,
    hash::{BuildHasher, Hasher},
    io::Write,
    rc::Rc,
    time::{Instant, SystemTime, UNIX_EPOCH},
};

#[derive(Clone, Copy)]
struct EgVariant {
    name: &'static str,
    graded_goal: bool,
    funnel: Option<(usize, usize)>,
    horizon: Option<usize>,
    worlds: Option<usize>,
    final_cut: Option<usize>,
}

const ALL_VARIANTS: [EgVariant; 4] = [
    EgVariant {
        name: "eg_base",
        graded_goal: false,
        funnel: None,
        horizon: None,
        worlds: None,
        final_cut: None,
    },
    EgVariant {
        name: "eg_graded",
        graded_goal: true,
        funnel: None,
        horizon: None,
        worlds: None,
        final_cut: None,
    },
    EgVariant {
        name: "eg_gr_h14",
        graded_goal: true,
        funnel: Some((192, 64)),
        horizon: Some(14),
        worlds: None,
        final_cut: Some(24),
    },
    EgVariant {
        name: "eg_gr_h14_w72",
        graded_goal: true,
        funnel: Some((192, 48)),
        horizon: Some(14),
        worlds: Some(72),
        final_cut: Some(24),
    },
];

impl EgVariant {
    fn build(&self) -> Pilot {
        let mut p = Pilot::new_wide_v2(4, 4);
        p.configure_endgame(
            self.graded_goal,
            self.funnel,
            self.horizon,
            self.worlds,
            self.final_cut,
        );
        p
    }
}

fn make_snapshot_ctx(st: &Stacker, rem: u16, bag: &mut BagTracker) -> (Snapshot, GameContext) {
    let mut matrix = BasicMatrix::with_cols(10);
    for ((y, x), _) in st.matrix() {
        matrix.set((y as u16, x as u16));
    }
    let hold = st.held().map(|c| Color::try_from(c).unwrap());
    let mut queue = Vec::with_capacity(6);
    queue.push(Color::try_from(st.current_piece_type().unwrap()).unwrap());
    for &c in &st.next()[..5] {
        queue.push(Color::try_from(c).unwrap());
    }
    let bag_mask = bag.observe(hold, &queue);
    let s = Snapshot {
        matrix,
        hold,
        queue,
    };
    let ctx = GameContext {
        garbage_rows: Some(st.garbage_rows() as u16),
        remaining_garbage: Some(rem),
        next_bag_mask: Some(bag_mask),
    };
    (s, ctx)
}

fn apply_keys(st: &mut Stacker, mut keys: Vec<Input>) -> u16 {
    assert_eq!(keys.pop(), Some(Input::HD));
    st.run(keys);
    st.hard_drop().1 as u16
}

struct EgStat {
    eg_pieces: usize,
    total_pieces: usize,
    topout: bool,
    ms_sum: f64,
    over_250: usize,
    max_ms: f64,
}

fn play_endgame(
    mut st: Stacker,
    mut bag: BagTracker,
    mut rem: u16,
    mut locks: usize,
    pilot: &mut Pilot,
    ai: &mut FastAI,
) -> EgStat {
    let start_locks = locks;
    let mut ms_sum = 0.0;
    let mut over_250 = 0usize;
    let mut max_ms = 0.0f64;

    while rem > 0 && !st.is_top_out() && locks < 400 {
        let (s, ctx) = make_snapshot_ctx(&st, rem, &mut bag);
        let t0 = Instant::now();
        let Some((_, keys, _, _)) = pilot.decide(ai, &s, ctx, locks) else {
            return EgStat {
                eg_pieces: locks - start_locks,
                total_pieces: locks,
                topout: true,
                ms_sum,
                over_250,
                max_ms,
            };
        };
        let dt = t0.elapsed().as_secs_f64() * 1000.0;
        ms_sum += dt;
        if dt > 250.0 {
            over_250 += 1;
        }
        if dt > max_ms {
            max_ms = dt;
        }
        let dug = apply_keys(&mut st, keys);
        rem = rem.saturating_sub(dug);
        locks += 1;
    }

    EgStat {
        eg_pieces: locks - start_locks,
        total_pieces: locks,
        topout: rem > 0,
        ms_sum,
        over_250,
        max_ms,
    }
}

fn os_random_seed(idx: usize) -> u64 {
    let rs = RandomState::new();
    let mut h = rs.build_hasher();
    let nanos = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .unwrap()
        .as_nanos();
    h.write_u128(nanos);
    h.write_usize(idx);
    h.finish()
}

fn splitmix64(state: &mut u64) -> u64 {
    *state = state.wrapping_add(0x9e3779b97f4a7c15);
    let mut z = *state;
    z = (z ^ (z >> 30)).wrapping_mul(0xbf58476d1ce4e5b9);
    z = (z ^ (z >> 27)).wrapping_mul(0x94d049bb133111eb);
    z ^ (z >> 31)
}

fn jstris_ai() -> FastAI {
    FastAI::new(BeamConfig {
        jstris_official_rules: true,
        bag_det_extend: true,
        simulate_cheese_spawn: true,
        ..BeamConfig::default()
    })
}

fn load_seeds_from_csv(path: &str) -> Vec<u64> {
    let text = std::fs::read_to_string(path).unwrap();
    let mut seeds = Vec::new();
    for line in text.lines() {
        if line.is_empty() || line.starts_with('#') || line.starts_with("game,") {
            continue;
        }
        if let Some(col) = line.split(',').nth(1) {
            if let Ok(s) = col.trim().parse::<u64>() {
                seeds.push(s);
            }
        }
    }
    seeds
}

fn main() {
    let args: Vec<String> = std::env::args().collect();
    let mut mode = "screen".to_string();
    let mut n_games = 8usize;
    let mut seeds_file: Option<String> = None;
    let mut start_idx = 0usize;
    let mut i = 1;
    while i < args.len() {
        match args[i].as_str() {
            "--mode" => {
                i += 1;
                mode = args[i].clone();
            }
            "--n" => {
                i += 1;
                n_games = args[i].parse().unwrap();
            }
            "--seeds-file" => {
                i += 1;
                seeds_file = Some(args[i].clone());
            }
            "--start" => {
                i += 1;
                start_idx = args[i].parse().unwrap();
            }
            _ => {}
        }
        i += 1;
    }
    let deterministic = mode == "screen";
    let fixed_seeds: Option<Vec<u64>> = seeds_file.as_deref().map(load_seeds_from_csv);

    let rules = Rc::new(Ruleset::jstris_180());
    // Stock origin/main wide_v2_48_net with official Jstris 180 rules for mid-game (rem > 12)
    let mut mid_pilot = Pilot::new_wide_v2(4, 4);
    let mut mid_ai = jstris_ai();

    let mut pilots: Vec<Pilot> = ALL_VARIANTS.iter().map(|v| v.build()).collect();
    let mut ais: Vec<FastAI> = ALL_VARIANTS.iter().map(|_| jstris_ai()).collect();

    print!("game,seed,entry_rem,entry_locks");
    for v in &ALL_VARIANTS {
        print!(",{0}_eg,{0}_tot,{0}_ms,{0}_o250,{0}_max,{0}_top", v.name);
    }
    println!();
    let _ = std::io::stdout().flush();

    let mut det_state = 0xDEAD_BEEF_CAFE_0001u64;
    let mut completed = 0usize;
    let mut attempt = 0usize;
    let mut totals_eg = vec![0usize; ALL_VARIANTS.len()];
    let mut totals_ms = vec![0.0f64; ALL_VARIANTS.len()];
    let mut totals_o250 = vec![0usize; ALL_VARIANTS.len()];
    let mut totals_top = vec![0usize; ALL_VARIANTS.len()];
    let mut diffs_vs0: Vec<Vec<f64>> = vec![Vec::with_capacity(n_games); ALL_VARIANTS.len()];

    while completed < n_games {
        let seed = if let Some(ref fs) = fixed_seeds {
            match fs.get(start_idx + attempt) {
                Some(&s) => s,
                None => break,
            }
        } else if deterministic {
            splitmix64(&mut det_state)
        } else {
            os_random_seed(attempt)
        };
        attempt += 1;

        let mut st = Stacker::new(rules.clone(), Config::jstris_100l(Some(seed)));
        let mut bag = BagTracker::new();
        let mut rem = 100u16;
        let mut locks = 0usize;
        while rem > 12 && !st.is_top_out() && locks < 350 {
            let (s, ctx) = make_snapshot_ctx(&st, rem, &mut bag);
            let Some((_, keys, _, _)) = mid_pilot.decide(&mut mid_ai, &s, ctx, locks) else {
                break;
            };
            let dug = apply_keys(&mut st, keys);
            rem = rem.saturating_sub(dug);
            locks += 1;
        }
        if rem == 0 || rem > 12 || st.is_top_out() {
            continue;
        }
        completed += 1;
        print!("{},{},{},{}", completed, seed, rem, locks);
        let mut eg0 = 0usize;
        for (vi, (pilot, ai)) in pilots.iter_mut().zip(ais.iter_mut()).enumerate() {
            let res = play_endgame(st.clone(), bag.clone(), rem, locks, pilot, ai);
            if vi == 0 {
                eg0 = res.eg_pieces;
            }
            let avg_ms = res.ms_sum / res.eg_pieces.max(1) as f64;
            print!(
                ",{},{},{:.2},{},{:.1},{}",
                res.eg_pieces, res.total_pieces, avg_ms, res.over_250, res.max_ms, res.topout as usize
            );
            totals_eg[vi] += res.eg_pieces;
            totals_ms[vi] += res.ms_sum;
            totals_o250[vi] += res.over_250;
            totals_top[vi] += res.topout as usize;
            diffs_vs0[vi].push(res.eg_pieces as f64 - eg0 as f64);
        }
        println!();
        let _ = std::io::stdout().flush();
    }

    println!("# SUMMARY (N={})", completed);
    for (vi, v) in ALL_VARIANTS.iter().enumerate() {
        let mean_eg = totals_eg[vi] as f64 / completed as f64;
        let avg_ms = totals_ms[vi] / totals_eg[vi].max(1) as f64;
        let d = &diffs_vs0[vi];
        let dm = d.iter().sum::<f64>() / completed as f64;
        let dse = if completed > 1 {
            (d.iter().map(|x| (x - dm).powi(2)).sum::<f64>() / (completed - 1) as f64
                / completed as f64)
                .sqrt()
        } else {
            0.0
        };
        let w = d.iter().filter(|&&x| x < 0.0).count();
        let t = d.iter().filter(|&&x| x == 0.0).count();
        let l = d.iter().filter(|&&x| x > 0.0).count();
        println!(
            "# {:14} | eg={:.3} (diff={:+.3} +/- {:.3}, W/T/L={}/{}/{}) | eg_ms={:.2}ms | >250ms={} | top={}",
            v.name, mean_eg, dm, dse, w, t, l, avg_ms, totals_o250[vi], totals_top[vi]
        );
    }
}
