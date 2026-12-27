//! Funnel Budget Reinvestment Benchmark for 4-PPS 100L Cheese Race.
//!
//! Tests whether re-investing #246 `funnel_192_48 + FINAL=24`'s -40.8% mid-game
//! speedup into deeper mid-game horizon (h=11, h=12), more worlds (w=72), or
//! wider shared prefix (s=1152) improves real 100L pieces while staying strictly
//! faster than origin/main (`wide_v2_48_net`, ~84 ms/lock) with near-zero >250ms spikes.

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
struct Variant {
    name: &'static str,
    shared: Option<usize>,
    funnel: Option<(usize, usize)>,
    horizon: Option<usize>,
    worlds: Option<usize>,
    final_cut: usize,
}

const ALL_VARIANTS: [Variant; 6] = [
    Variant {
        name: "base",
        shared: None,
        funnel: None,
        horizon: None,
        worlds: None,
        final_cut: 64,
    },
    Variant {
        name: "fun192_h10",
        shared: None,
        funnel: Some((192, 48)),
        horizon: None,
        worlds: None,
        final_cut: 24,
    },
    Variant {
        name: "fun192_h11",
        shared: None,
        funnel: Some((192, 48)),
        horizon: Some(11),
        worlds: None,
        final_cut: 24,
    },
    Variant {
        name: "fun192_h12",
        shared: None,
        funnel: Some((192, 36)),
        horizon: Some(12),
        worlds: None,
        final_cut: 24,
    },
    Variant {
        name: "fun192_w72",
        shared: None,
        funnel: Some((192, 48)),
        horizon: None,
        worlds: Some(72),
        final_cut: 24,
    },
    Variant {
        name: "s1152_f224",
        shared: Some(1152),
        funnel: Some((224, 48)),
        horizon: None,
        worlds: None,
        final_cut: 24,
    },
];

impl Variant {
    fn build(&self) -> Pilot {
        let mut p = Pilot::new_wide_v2(4, 4);
        p.configure_reinvest(
            self.shared,
            self.funnel,
            self.horizon,
            self.worlds,
            self.final_cut,
        );
        p
    }
}

fn find_variant(name: &str) -> Variant {
    ALL_VARIANTS
        .iter()
        .copied()
        .find(|v| v.name == name)
        .unwrap_or_else(|| panic!("unknown variant: {}", name))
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

struct RunStat {
    pieces: usize,
    topout: bool,
    mid_locks: usize,
    mid_ms_sum: f64,
    all_ms_sum: f64,
    over_250: usize,
    max_ms: f64,
}

fn play_100l(rules: &Rc<Ruleset>, seed: u64, pilot: &mut Pilot, ai: &mut FastAI) -> RunStat {
    let mut st = Stacker::new(rules.clone(), Config::jstris_100l(Some(seed)));
    let mut bag = BagTracker::new();
    let mut rem = 100u16;
    let mut locks = 0usize;
    let mut mid_locks = 0usize;
    let mut mid_ms_sum = 0.0;
    let mut all_ms_sum = 0.0;
    let mut over_250 = 0usize;
    let mut max_ms = 0.0f64;

    while rem > 0 && !st.is_top_out() && locks < 400 {
        let (s, ctx) = make_snapshot_ctx(&st, rem, &mut bag);
        let t0 = Instant::now();
        let Some((_, keys, _, _)) = pilot.decide(ai, &s, ctx, locks) else {
            return RunStat {
                pieces: locks,
                topout: true,
                mid_locks,
                mid_ms_sum,
                all_ms_sum,
                over_250,
                max_ms,
            };
        };
        let dt = t0.elapsed().as_secs_f64() * 1000.0;
        all_ms_sum += dt;
        if rem > 12 {
            mid_locks += 1;
            mid_ms_sum += dt;
        }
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
    RunStat {
        pieces: locks,
        topout: rem > 0,
        mid_locks,
        mid_ms_sum,
        all_ms_sum,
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

fn run_paired(variants: &[Variant], n_games: usize, deterministic: bool) {
    let rules = Rc::new(Ruleset::jstris_180());
    let mut pilots: Vec<Pilot> = variants.iter().map(|v| v.build()).collect();
    let mut ais: Vec<FastAI> = variants
        .iter()
        .map(|_| FastAI::new(BeamConfig::default()))
        .collect();

    print!("game,seed");
    for v in variants {
        print!(
            ",{0}_p,{0}_mid_ms,{0}_all_ms,{0}_o250,{0}_max_ms,{0}_top",
            v.name
        );
    }
    println!();
    let _ = std::io::stdout().flush();

    let mut det_state = 0xCAFE_BABE_1234_5678u64;
    let mut totals_p = vec![0usize; variants.len()];
    let mut totals_mid_ms = vec![0.0f64; variants.len()];
    let mut totals_mid_n = vec![0usize; variants.len()];
    let mut totals_all_ms = vec![0.0f64; variants.len()];
    let mut totals_all_n = vec![0usize; variants.len()];
    let mut totals_o250 = vec![0usize; variants.len()];
    let mut totals_top = vec![0usize; variants.len()];
    let mut diffs_vs0: Vec<Vec<f64>> = vec![Vec::with_capacity(n_games); variants.len()];

    for g in 0..n_games {
        let seed = if deterministic {
            splitmix64(&mut det_state)
        } else {
            os_random_seed(g)
        };
        print!("{},{}", g + 1, seed);
        let mut p0 = 0usize;
        for (vi, (pilot, ai)) in pilots.iter_mut().zip(ais.iter_mut()).enumerate() {
            let st = play_100l(&rules, seed, pilot, ai);
            if vi == 0 {
                p0 = st.pieces;
            }
            let mid_ms = st.mid_ms_sum / st.mid_locks.max(1) as f64;
            let all_ms = st.all_ms_sum / st.pieces.max(1) as f64;
            print!(
                ",{},{:.2},{:.2},{},{:.1},{}",
                st.pieces, mid_ms, all_ms, st.over_250, st.max_ms, st.topout as usize
            );
            totals_p[vi] += st.pieces;
            totals_mid_ms[vi] += st.mid_ms_sum;
            totals_mid_n[vi] += st.mid_locks;
            totals_all_ms[vi] += st.all_ms_sum;
            totals_all_n[vi] += st.pieces;
            totals_o250[vi] += st.over_250;
            totals_top[vi] += st.topout as usize;
            diffs_vs0[vi].push(st.pieces as f64 - p0 as f64);
        }
        println!();
        let _ = std::io::stdout().flush();
    }

    println!("# SUMMARY (N={})", n_games);
    for (vi, v) in variants.iter().enumerate() {
        let mean_p = totals_p[vi] as f64 / n_games as f64;
        let mid_ms = totals_mid_ms[vi] / totals_mid_n[vi].max(1) as f64;
        let all_ms = totals_all_ms[vi] / totals_all_n[vi].max(1) as f64;
        let d = &diffs_vs0[vi];
        let dm = d.iter().sum::<f64>() / n_games as f64;
        let dse = if n_games > 1 {
            (d.iter().map(|x| (x - dm).powi(2)).sum::<f64>() / (n_games - 1) as f64
                / n_games as f64)
                .sqrt()
        } else {
            0.0
        };
        let w = d.iter().filter(|&&x| x < 0.0).count();
        let t = d.iter().filter(|&&x| x == 0.0).count();
        let l = d.iter().filter(|&&x| x > 0.0).count();
        println!(
            "# {:12} | pieces={:.3} (diff={:+.3} +/- {:.3}, W/T/L={}/{}/{}) | mid={:.2}ms all={:.2}ms | >250ms={} | top={}",
            v.name, mean_p, dm, dse, w, t, l, mid_ms, all_ms, totals_o250[vi], totals_top[vi]
        );
    }
}

fn main() {
    let args: Vec<String> = std::env::args().collect();
    let mut mode = "screen".to_string();
    let mut n = 8usize;
    let mut vlist = "base,fun192_h10,fun192_h11,fun192_h12,fun192_w72,s1152_f224".to_string();

    let mut i = 1;
    while i < args.len() {
        match args[i].as_str() {
            "--mode" => {
                i += 1;
                mode = args[i].clone();
            }
            "--n" => {
                i += 1;
                n = args[i].parse().unwrap();
            }
            "--variants" => {
                i += 1;
                vlist = args[i].clone();
            }
            _ => {}
        }
        i += 1;
    }

    let variants: Vec<Variant> = vlist.split(',').map(find_variant).collect();
    match mode.as_str() {
        "screen" => run_paired(&variants, n, true),
        "blind" => run_paired(&variants, n, false),
        other => panic!("unknown mode: {}", other),
    }
}
