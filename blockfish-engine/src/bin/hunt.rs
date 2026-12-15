//! Frozen BC-4, one CPU-only independent attempt per process.
//! Usage: digkiwi-hunt SEED uniform|reject 161|full|audit|probe [off|on|verify] [root|world|margin|pair] [baseline|linear|check]
#[path = "../../examples/support/formal.rs"]
mod formal;
use block_stacker::{Config, Ruleset, Stacker};
use blockfish::{
    ai::{
        zero_profile as prof, BagTracker, BeamConfig, FastAI, GameContext, LandingCache,
        SpatialValueModel,
    },
    Input, StackerExt,
};
use serde_json::{json, Value};
use std::{
    env,
    io::{self, BufRead},
    sync::Arc,
};

// With B locks we can use at most B source pieces plus Hold, or B+1
// sources with empty Hold. Relax geometry and allow the best residual bag.
fn supply(b: usize, held: Option<char>, visible: &[char], mask: u8) -> usize {
    let n = b + usize::from(held.is_none());
    let known = visible.iter().take(n).filter(|&&c| c != 'O').count()
        + usize::from(matches!(held,Some(c) if c!='O'));
    let unknown = n.saturating_sub(visible.len());
    let rem = mask.count_ones() as usize;
    let later = unknown.saturating_sub(rem);
    b.min(
        known
            + unknown.min(rem - usize::from(mask & 2 != 0))
            + 6 * (later / 7)
            + (later % 7).min(6),
    )
}
fn game(seed: u64, reject: bool) -> Stacker {
    let mut cfg = Config::jstris_100l(Some(seed));
    cfg.jstris_first_bag = reject;
    Stacker::new(Ruleset::jstris_180().into(), cfg)
}
fn path(s: &str) -> Vec<Input> {
    s.trim_start_matches('[')
        .trim_end_matches(']')
        .split(", ")
        .filter(|p| !p.is_empty())
        .map(|p| match p {
            "Left" => Input::Left,
            "Right" => Input::Right,
            "CW" => Input::CW,
            "CCW" => Input::CCW,
            "Rot180" => Input::Rot180,
            "SD" => Input::SD,
            "Hold" => Input::Hold,
            _ => panic!("invalid input {}", p),
        })
        .collect()
}
fn main() {
    let start = prof::cpu_us();
    let args: Vec<_> = env::args().skip(1).collect();
    assert!(
        matches!(args.len(), 3..=6),
        "SEED uniform|reject 161|full|audit|probe [off|on|verify] [root|world|margin|pair] [baseline|linear|check]"
    );
    let seed = args[0].parse().unwrap();
    let reject = match args[1].as_str() {
        "uniform" => false,
        "reject" => true,
        _ => panic!("source"),
    };
    let mode = args.get(3).map(String::as_str).unwrap_or("off");
    let cache = match mode {
        "off" => LandingCache::Off,
        "on" => LandingCache::On,
        "verify" => LandingCache::Verify,
        _ => panic!("cache"),
    };
    let probe = args[2] == "probe";
    let audit = args[2] == "audit" || probe;
    let limit = match args[2].as_str() {
        "audit" | "full" | "probe" => None,
        n => Some(n.parse::<usize>().unwrap()),
    };
    if let Some(b) = limit {
        assert!((100..=260).contains(&b));
    }
    let mut reference = Vec::new();
    if audit {
        for line in io::stdin().lock().lines() {
            let v: Value = serde_json::from_str(&line.unwrap()).unwrap();
            if v.get("turn").is_some() {
                reference.push(v);
            }
        }
        assert!(!reference.is_empty());
    }
    let mut cfg = BeamConfig::default();
    formal::configure(&mut cfg);
    let file = "models/spatial_bc4.txt";
    assert!(
        std::fs::read(file).unwrap()
            == include_bytes!("../../../models/spatial_bc4.txt").as_slice()
    );
    let mut model = SpatialValueModel::load_from_file(file).unwrap();
    model.prepare_fast();
    if let Some(mode) = args.get(5) {
        #[cfg(not(feature = "ordered-bc4"))]
        panic!("{} needs ordered-bc4", mode);
        #[cfg(feature = "ordered-bc4")]
        {
            use blockfish::ai::spatial_val::LinearMode;
            model.linear_mode = match mode.as_str() {
                "baseline" => LinearMode::Off,
                "linear" => LinearMode::Ordered,
                "check" => LinearMode::Verify,
                _ => panic!("linear mode"),
            };
        }
    }
    cfg.spatial_model = Some(Arc::new(model));
    let mut ai = FastAI::new(cfg);
    ai.set_landing_cache(cache);
    use blockfish::ai::panel::Panel;
    let panel = args.get(4).map(|name| match name.as_str() {
        "root" => Panel::Root,
        "world" => Panel::World,
        "margin" => Panel::Margin,
        "pair" => Panel::Pair,
        _ => panic!("panel"),
    });
    ai.set_panel(panel);
    let mut st = game(seed, reject);
    let mut tracker = BagTracker::new();
    let (mut cleared, mut pieces, mut draws, mut reveal) = (0usize, 0usize, 0usize, 6usize);
    let mut prev = Vec::new();
    let mut first_tail = true;
    let mut header = json!({"seed":args[0],"source":args[1],"cache":mode,"limit":limit,"audit":audit,"policy":"bc4-h10-b36-v1"});
    if let Some(name) = args.get(4) {
        header["panel"] = json!(name);
        if name == "pair" {
            header["policy"] = json!("bc4-h10-b36-pair-v1");
        } else if name == "margin" {
            header["policy"] = json!("bc4-h10-b36-m-v1");
        }
    }
    if let Some(mode) = args.get(5) {
        header["linear"] = json!(mode);
    }
    println!("{}", header);
    if let Some(m) = panel {
        eprintln!("BC-4 panel {:?}", m);
    }
    let status = loop {
        if st.is_top_out() {
            break "topout";
        }
        if cleared == 100 {
            break "finish";
        }
        if pieces == 260 {
            break "censored";
        }
        let Some(snap) = st.snapshot() else {
            break "topout";
        };
        assert_eq!(snap.queue.len(), 6);
        if pieces > 0 {
            assert_eq!(prev[reveal..], snap.queue[..6 - reveal]);
        }
        let mask = tracker.observe(snap.hold, &snap.queue);
        draws += reveal;
        assert_eq!(mask.count_ones() as usize, 7 - draws % 7);
        let g = st.garbage_rows();
        let r = 100 - cleared;
        assert!((1..=9).contains(&g) && g <= r);
        let q: Vec<char> = snap.queue.iter().map(|c| c.as_char()).collect();
        let mut rows = [0u16; 20];
        for ((i, j), _) in st.matrix() {
            rows[i as usize] |= 1 << j;
        }
        let mut rec = json!({"turn":pieces,"remaining":r,"g":g,"rows":rows,"deadline":st.deadline(),
            "spawned":st.garbage_spawned(),"cur":st.current_piece_type(),"hold":st.held(),
            "q":st.next(),"mask":mask,"draws":draws});
        if let Some(cap) = limit {
            let left = cap - pieces;
            let upper = supply(left, st.held(), &q, mask);
            rec["non_o_upper"] = json!(upper);
            if upper < r {
                println!("{}", json!({"stop":rec}));
                break "excluded";
            }
        }
        if audit {
            for (k, v) in rec.as_object().unwrap() {
                assert_eq!(&reference[pieces][k], v);
            }
        }
        let sample = !audit
            || (probe && matches!(pieces, 30 | 90 | 150))
            || matches!(pieces, 0 | 60 | 120)
            || (first_tail && g == r);
        first_tail &= g != r;
        let inputs = if sample {
            prof::begin();
            let Some(mv) = ai.search_with_ctx(
                &snap,
                GameContext {
                    garbage_rows: Some(g as u16),
                    remaining_garbage: Some(r as u16),
                    next_bag_mask: Some(mask),
                },
            ) else {
                break "unknown";
            };
            rec["profile"] = json!(prof::finish(mv.nodes_evaluated));
            rec["nodes"] = json!(mv.nodes_evaluated);
            rec["top"] = json!(ai.last_top_candidates());
            if panel.is_some() {
                let fp = mv.best_place;
                rec["panel"] = json!(ai.last_panel());
                rec["selected"] = json!([
                    blockfish::ai::fast::idx_to_color(fp.color_idx as usize).as_char(),
                    fp.norm_i,
                    fp.norm_j,
                    fp.tf.2 as u8,
                    fp.did_hold,
                    mv.rating
                ]);
            }
            let mut keys = mv.inputs;
            assert_eq!(keys.pop(), Some(Input::HD));
            rec["path"] = json!(format!("{:?}", keys));
            if audit {
                assert_eq!(reference[pieces]["path"], rec["path"]);
            }
            println!("{}", rec);
            keys
        } else {
            path(reference[pieces]["path"].as_str().unwrap())
        };
        prev = snap.queue;
        reveal = 1 + usize::from(snap.hold.is_none() && inputs.first() == Some(&Input::Hold));
        st.run(inputs);
        let digs = st.hard_drop().1;
        assert!(digs <= 1);
        pieces += 1;
        cleared += digs;
    };
    println!(
        "{}",
        json!({"status":status,"pieces":pieces,"cleared":cleared,"cpu_us":prof::cpu_us()-start})
    );
}

#[cfg(test)]
mod tests {
    // Unit tests for the legal-source bound and first-bag switch.
    use super::*;
    #[test]
    fn source_kernel() {
        let mut bad = [0; 2];
        for seed in 0..2048 {
            let mut rows = Vec::new();
            for (j, reject) in [false, true].iter().enumerate() {
                let st = game(seed, *reject);
                let snap = st.snapshot().unwrap();
                let q: Vec<char> = snap.queue.iter().map(|c| c.as_char()).collect();
                assert_eq!(q.len(), 6);
                assert_eq!(q.iter().collect::<std::collections::HashSet<_>>().len(), 6);
                bad[j] += usize::from(matches!(&q[..2], ['S', 'Z'] | ['Z', 'S']));
                rows.push(st.matrix().collect::<Vec<_>>());
            }
            assert_eq!(rows[0], rows[1]);
        }
        println!("initial SZ/ZS across 2048 seeds {:?}", bad);
        assert!(bad[0] > 0 && bad[1] == 0);
    }
    #[test]
    fn residual_supply() {
        // Independent enumeration of each possible position for the O in the
        // residual bag, assuming every later bag places its O last.
        for mask in 1..128u8 {
            let count = mask.count_ones() as usize;
            for held in [None, Some('O'), Some('T')] {
                for b in 0..=161 {
                    let visible = ['I', 'O', 'S', 'T', 'Z', 'J'];
                    let best = (0..count)
                        .map(|pos| {
                            let mut seq = visible.to_vec();
                            for k in 0..count {
                                seq.push(if mask & 2 != 0 && k == pos { 'O' } else { 'T' });
                            }
                            let source = seq.into_iter().chain("IJLSTZO".chars().cycle());
                            held.into_iter()
                                .chain(source)
                                .take(b + 1)
                                .filter(|&c| c != 'O')
                                .count()
                                .min(b)
                        })
                        .max()
                        .unwrap();
                    assert_eq!(best, supply(b, held, &visible, mask));
                }
            }
        }
    }
}

// Reapply recorded keys without invoking the AI. Uses the same physics engine.
#[cfg(test)]
#[test]
#[ignore = "requires J1_DIR and gzip"]
fn replay_joint() {
    let root = std::path::PathBuf::from(env::var_os("J1_DIR").unwrap());
    for i in 0..2 {
        for (mode, arm) in [("161", "u"), ("161", "j"), ("full", "j")] {
            let file = root.join(format!("{mode}-{i}-{arm}.gz"));
            let output = std::process::Command::new("gzip")
                .arg("-dc")
                .arg(&file)
                .output()
                .unwrap();
            assert!(output.status.success());
            let mut trace: Vec<Value> = output
                .stdout
                .lines()
                .map(|l| serde_json::from_str(&l.unwrap()).unwrap())
                .collect();
            let end = trace.pop().unwrap();
            let mut st = game(trace[0]["seed"].as_str().unwrap().parse().unwrap(), false);
            let (mut dug, mut locks) = (0, 0);
            let mut stopped = false;
            for rec in &trace[1..] {
                assert!(!stopped && !st.is_top_out() && dug < 100);
                let t = rec.get("stop").unwrap_or(rec);
                let mut rows = [0u16; 20];
                for ((i, j), _) in st.matrix() {
                    rows[i as usize] |= 1 << j;
                }
                assert_eq!(t["turn"], locks);
                assert_eq!(t["remaining"], 100 - dug);
                assert_eq!(t["rows"], json!(rows));
                assert_eq!(t["cur"], json!(st.current_piece_type()));
                assert_eq!(t["q"], json!(st.next()));
                assert_eq!(t["hold"], json!(st.held()));
                assert_eq!(t["deadline"], json!(st.deadline()));
                assert_eq!(t["spawned"], json!(st.garbage_spawned()));
                assert_eq!(t["g"], json!(st.garbage_rows()));
                if let Some(keys) = t["path"].as_str() {
                    st.run(path(keys));
                    dug += st.hard_drop().1;
                    locks += 1;
                } else {
                    stopped = true;
                }
            }
            assert_eq!(end["pieces"], locks);
            assert_eq!(end["cleared"], dug);
            assert_eq!(
                end["status"],
                if stopped {
                    "excluded"
                } else if st.is_top_out() {
                    "topout"
                } else {
                    assert_eq!(dug, 100);
                    "finish"
                }
            );
            println!("{file:?} {locks} locks {dug} dug");
        }
    }
}

// Reconstruct one public state from a prefix, then resample PIMC only.
#[cfg(all(test, feature = "numeric-probe"))]
#[test]
#[ignore = "requires J2_PREFIX and J2_OUTPUT"]
fn rescore_joint() {
    use blockfish::ai::{numeric_probe, panel::Panel};
    use std::io::Write;
    let mut out = std::fs::File::create(env::var_os("J2_OUTPUT").unwrap()).unwrap();
    let prefix = std::fs::read_to_string(env::var_os("J2_PREFIX").unwrap()).unwrap();
    let ts: Vec<Value> = prefix
        .lines()
        .map(|s| serde_json::from_str(s).unwrap())
        .collect();
    assert_eq!(ts.len(), 73);
    assert_eq!(ts[0]["seed"], "2026160003");
    let mut st = game(2026160003, false);
    let mut tracker = BagTracker::new();
    let mut remaining = 100;
    for t in &ts[1..72] {
        let s = st.snapshot().unwrap();
        tracker.observe(s.hold, &s.queue);
        st.run(path(t["path"].as_str().unwrap()));
        remaining -= st.hard_drop().1;
    }
    let snap = st.snapshot().unwrap();
    let mask = tracker.observe(snap.hold, &snap.queue);
    let t = &ts[72];
    assert_eq!(t["remaining"], remaining);
    assert_eq!(t["mask"], mask);
    assert_eq!(t["g"], st.garbage_rows());
    assert_eq!(t["cur"], json!(st.current_piece_type()));
    assert_eq!(t["q"], json!(st.next()));
    assert_eq!(t["hold"], json!(st.held()));
    let mut rows = [0u16; 20];
    for ((i, j), _) in st.matrix() {
        rows[i as usize] |= 1 << j;
    }
    assert_eq!(t["rows"], json!(rows));
    let mut cfg = BeamConfig::default();
    formal::configure(&mut cfg);
    let mut model = SpatialValueModel::load_from_file(concat!(
        env!("CARGO_MANIFEST_DIR"),
        "/../models/spatial_bc4.txt"
    ))
    .unwrap();
    model.prepare_fast();
    cfg.spatial_model = Some(Arc::new(model));
    let mut ai = FastAI::new(cfg);
    ai.set_landing_cache(LandingCache::On);
    ai.set_panel(Some(Panel::Root));
    for i in 0..=32 {
        numeric_probe::start_batch(i);
        prof::begin();
        let mv = ai
            .search_with_ctx(
                &snap,
                GameContext {
                    garbage_rows: Some(st.garbage_rows() as u16),
                    remaining_garbage: Some(remaining as u16),
                    next_bag_mask: Some(mask),
                },
            )
            .unwrap();
        let trace = prof::finish(mv.nodes_evaluated);
        let panel = json!(ai.last_panel());
        if i == 0 {
            assert_eq!(panel, t["panel"]);
        }
        let batch = numeric_probe::end_batch();
        writeln!(out,"{}",json!({"batch":i,"worlds":batch,"panel":panel,"profile":trace,"keys":format!("{:?}",mv.inputs)})).unwrap();
    }
}
