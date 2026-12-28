//! Non-Clairvoyant Next-5 Prefix + net.bin & PRIOR/MARGIN Benchmark on Shipped Engine.
//!
//! Uses ONLY `Engine::new(Strategy::WideV2)` + `sample(4, 4)` + `learn()` + `decide(&obs, None)`
//! with mandatory #265 parity assert (`shipped(7846402816084111374) == 184`).

use block_stacker::{Config, Ruleset, Stacker};
use blockfish::{
    decision::{Decision, Engine, Observation, Strategy},
    Input, StackerExt,
};
use std::{
    collections::hash_map::RandomState,
    convert::TryInto,
    hash::{BuildHasher, Hasher},
    io::Write,
    rc::Rc,
    time::{Instant, SystemTime, UNIX_EPOCH},
};

#[derive(Clone, Copy)]
struct Variant {
    name: &'static str,
    funnel: bool,
    margin: Option<i32>,
    prior: Option<i64>,
    prefix_net: bool,
}

const ALL_VARIANTS: [Variant; 7] = [
    Variant {
        name: "shipped",
        funnel: false,
        margin: None,
        prior: None,
        prefix_net: false,
    },
    Variant {
        name: "base",
        funnel: true,
        margin: None,
        prior: None,
        prefix_net: false,
    },
    Variant {
        name: "p0",
        funnel: true,
        margin: None,
        prior: Some(0),
        prefix_net: false,
    },
    Variant {
        name: "p15_net",
        funnel: true,
        margin: None,
        prior: Some(15),
        prefix_net: true,
    },
    Variant {
        name: "p40_net",
        funnel: true,
        margin: None,
        prior: Some(40),
        prefix_net: true,
    },
    Variant {
        name: "p80_net",
        funnel: true,
        margin: None,
        prior: Some(80),
        prefix_net: true,
    },
    Variant {
        name: "m2000_p0",
        funnel: true,
        margin: Some(2000),
        prior: Some(0),
        prefix_net: false,
    },
];

impl Variant {
    fn build(&self) -> Engine {
        let mut e = Engine::new(Strategy::WideV2).unwrap();
        e.sample(4, 4);
        e.learn();
        if self.funnel {
            e.set_funnel(192, 48, 24);
        }
        e.set_prefix_prior(self.margin, self.prior, self.prefix_net);
        e
    }
}

fn find_variant(name: &str) -> Variant {
    ALL_VARIANTS
        .iter()
        .copied()
        .find(|v| v.name == name)
        .unwrap_or_else(|| panic!("unknown variant: {}", name))
}

fn observe(st: &Stacker, locked: u16, remaining: u16) -> Observation {
    let mut rows = [0u16; 20];
    for ((y, x), _) in st.matrix() {
        rows[y as usize] |= 1 << x;
    }
    Observation {
        rows,
        locked,
        remaining,
        current: st.current_piece_type().unwrap(),
        hold: st.held(),
        next: st.next().try_into().unwrap(),
        garbage_rows: st.garbage_rows() as u16,
    }
}

fn apply_keys(st: &mut Stacker, mut keys: Vec<Input>) -> u16 {
    assert_eq!(keys.pop(), Some(Input::HD));
    st.run(keys);
    st.hard_drop().1 as u16
}

struct Stat {
    pieces: usize,
    topout: bool,
    avg_ms: f64,
    over_250: usize,
}

fn play_100l(rules: &Rc<Ruleset>, seed: u64, engine: &mut Engine) -> Stat {
    let mut st = Stacker::new(rules.clone(), Config::jstris_100l(Some(seed)));
    let mut rem = 100u16;
    let mut locks = 0u16;
    let mut ms_sum = 0.0;
    let mut over_250 = 0usize;

    while rem > 0 && !st.is_top_out() && locks < 400 {
        let obs = observe(&st, locks, rem);
        let t0 = Instant::now();
        let dec = engine.decide(&obs, None).unwrap();
        let dt = t0.elapsed().as_secs_f64() * 1000.0;
        ms_sum += dt;
        if dt > 250.0 {
            over_250 += 1;
        }
        match dec {
            Decision::Play { inputs, .. } => {
                let dug = apply_keys(&mut st, inputs);
                rem = rem.saturating_sub(dug);
                locks += 1;
            }
            _ => {
                return Stat {
                    pieces: locks as usize,
                    topout: true,
                    avg_ms: ms_sum / (locks.max(1) as f64),
                    over_250,
                };
            }
        }
    }
    Stat {
        pieces: locks as usize,
        topout: rem > 0,
        avg_ms: ms_sum / (locks.max(1) as f64),
        over_250,
    }
}

fn splitmix64(state: &mut u64) -> u64 {
    *state = state.wrapping_add(0x9e3779b97f4a7c15);
    let mut z = *state;
    z = (z ^ (z >> 30)).wrapping_mul(0xbf58476d1ce4e5b9);
    z = (z ^ (z >> 27)).wrapping_mul(0x94d049bb133111eb);
    z ^ (z >> 31)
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

fn main() {
    let args: Vec<String> = std::env::args().collect();
    let mut mode = "screen".to_string();
    let mut n_games = 10usize;
    let mut vlist = "base,p0,p15_net,p40_net,p80_net,m2000_p0".to_string();
    let mut verify = false;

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
            "--variants" => {
                i += 1;
                vlist = args[i].clone();
            }
            "--verify" => {
                verify = true;
            }
            _ => {}
        }
        i += 1;
    }

    let rules = Rc::new(Ruleset::jstris_180());
    if verify {
        let mut shipped = find_variant("shipped").build();
        let s = play_100l(&rules, 7846402816084111374, &mut shipped);
        assert!(
            !s.topout && s.pieces == 184,
            "Shipped Engine parity FAILED: got {} (top={})",
            s.pieces,
            s.topout
        );
        eprintln!("PARITY OK: shipped(7846402816084111374)={} (expected 184)", s.pieces);
    }

    let variants: Vec<Variant> = vlist.split(',').map(find_variant).collect();
    let mut engines: Vec<Engine> = variants.iter().map(|v| v.build()).collect();

    print!("game,seed");
    for v in &variants {
        print!(",{0}_p,{0}_ms,{0}_o250,{0}_top", v.name);
    }
    println!();
    let _ = std::io::stdout().flush();

    let deterministic = mode == "screen";
    let mut det_state = 0x9E37_79B9_7F4A_7C15u64;
    let mut ps: Vec<Vec<f64>> = vec![Vec::with_capacity(n_games); variants.len()];
    let mut ms_sums = vec![0.0f64; variants.len()];
    let mut o250s = vec![0usize; variants.len()];
    let mut tops = vec![0usize; variants.len()];

    for g in 0..n_games {
        let seed = if deterministic {
            splitmix64(&mut det_state)
        } else {
            os_random_seed(g)
        };
        print!("{},{}", g + 1, seed);
        for (vi, eng) in engines.iter_mut().enumerate() {
            let st = play_100l(&rules, seed, eng);
            print!(
                ",{},{:.2},{},{}",
                st.pieces, st.avg_ms, st.over_250, st.topout as usize
            );
            ps[vi].push(st.pieces as f64);
            ms_sums[vi] += st.avg_ms;
            o250s[vi] += st.over_250;
            tops[vi] += st.topout as usize;
        }
        println!();
        let _ = std::io::stdout().flush();
    }

    println!("# SUMMARY (N={})", n_games);
    for (vi, v) in variants.iter().enumerate() {
        let n = n_games as f64;
        let mean = ps[vi].iter().sum::<f64>() / n;
        let diffs: Vec<f64> = ps[vi].iter().zip(&ps[0]).map(|(a, b)| a - b).collect();
        let dm = diffs.iter().sum::<f64>() / n;
        let dse = (diffs.iter().map(|x| (x - dm).powi(2)).sum::<f64>() / (n - 1.0).max(1.0) / n).sqrt();
        let w = diffs.iter().filter(|&&d| d < 0.0).count();
        let t = diffs.iter().filter(|&&d| d == 0.0).count();
        let l = diffs.iter().filter(|&&d| d > 0.0).count();
        println!(
            "# {:10} | mean={:.3} (diff={:+.3} +/- {:.3}, W/T/L={}/{}/{}) | ms={:.1} >250={} top={}",
            v.name, mean, dm, dse, w, t, l, ms_sums[vi] / n, o250s[vi], tops[vi]
        );
    }
}
