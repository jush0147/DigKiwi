//! Full 100L, one single-threaded game per process. Optional matched-state
//! probes run on the trajectory of A; only the recorded A inputs advance it.
#[path = "support/formal.rs"]
mod formal;
#[path = "support/zero_audit.rs"]
mod zero_audit;
use block_stacker::{Config, Ruleset, Stacker};
use blockfish::{
    ai::{zero_profile as prof, BagTracker, BeamConfig, FastAI, GameContext, SpatialValueModel},
    Input, StackerExt,
};
use serde_json::{json, Value};
use std::{
    collections::HashSet,
    env,
    io::{self, BufRead},
    sync::Arc,
};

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
    let args: Vec<_> = env::args().skip(1).collect();
    if args == ["audit"] {
        zero_audit::run();
        return;
    }
    let seed: u64 = args[0].parse().unwrap();
    let arm = &args[1];
    assert!(matches!(arm.as_str(), "A" | "B" | "C" | "N" | "D" | "L4" | "L6" | "F" | "R" | "R6" | "W" | "S"));
    let probe = args.iter().skip(2).any(|s| s == "probe");
    #[cfg(feature = "numeric-probe")]
    let numeric = args.iter().find_map(|s| s.strip_prefix("numeric=").map(|v| v.parse::<u16>().unwrap()));
    #[cfg(feature = "numeric-probe")]
    if numeric.is_some() { assert!(probe && arm == "A"); }
    #[cfg(feature = "numeric-probe")]
    let batch = args.iter().find_map(|s| s.strip_prefix("batch=").map(|v| v.parse::<u64>().unwrap()));
    #[cfg(feature = "numeric-probe")]
    if batch.is_some() { assert!(probe && matches!(arm.as_str(), "R" | "R6" | "S") && numeric.is_none()); }
    #[cfg(feature = "numeric-probe")]
    let reuse = args.iter().find_map(|s| s.strip_prefix("reuse=").map(|v| v.parse::<u8>().unwrap()));
    #[cfg(feature = "numeric-probe")]
    let focus = args.iter().find_map(|s| s.strip_prefix("focus=").map(|v| v.parse::<usize>().unwrap()));
    #[cfg(feature = "numeric-probe")]
    if focus.is_some() {
        assert!(probe && reuse == Some(1) && batch == Some(0));
    }
    #[cfg(feature = "numeric-probe")]
    if let Some(m) = reuse {
        assert!(arm=="R6" && batch==Some(0) && matches!(m,1|2|3|5));
    }
    #[cfg(feature = "numeric-probe")]
    let contest = args.iter().any(|s| s=="contest");
    #[cfg(feature = "numeric-probe")]
    let mut hint = None;
    #[cfg(not(feature = "numeric-probe"))]
    assert!(!args.iter().any(|s| s=="contest"));
    let reactive = args.iter().skip(2).any(|s| s == "react");
    let mut reference = Vec::new();
    if probe {
        for line in io::stdin().lock().lines() {
            let row: Value = serde_json::from_str(&line.unwrap()).unwrap();
            if row.get("turn").is_some() {
                reference.push(row);
            }
        }
        assert!(!reference.is_empty());
    }
    let start = prof::cpu_us();
    let hunt = args.iter().any(|v| v == "hunt161");
    assert!(!hunt || !probe);
    let clock = args.iter().any(|v| v == "lock-clock");
    let mut cfg = BeamConfig::default();
    formal::configure(&mut cfg);
    if args.iter().any(|s| s == "skip-discarded") {
        assert_eq!(arm,"R6");
        cfg.ds_skip_discarded = true;
    }
    #[cfg(feature = "numeric-probe")]
    if args.iter().any(|s| s == "extra-setup") {
        assert!(arm=="R6" && batch.is_some());
        cfg.ds_extra_setup = true;
    }
    if matches!(arm.as_str(), "N" | "D" | "L4" | "L6" | "F" | "R" | "R6" | "W" | "S") {
        use blockfish::ai::nine::{Nine, SIZE};
        let mut net: Nine = serde_json::from_slice(
            &std::fs::read("research/nine/nine.json").unwrap()
        ).unwrap();
        assert_eq!(net.embeddings.len(), SIZE);
        net.extra_worlds = if matches!(arm.as_str(), "D" | "L4" | "L6" | "F" | "R" | "R6" | "W" | "S") { 2 } else { 0 };
        cfg.nine = Some(Arc::new(net));
    } else {
        let mut model = SpatialValueModel::load_from_file("models/spatial_bc4.txt").unwrap();
        model.prepare_fast();
        #[cfg(feature = "numeric-probe")]
        if numeric.is_some() {
            assert!(model.w_dense[0].iter().all(|&w| w == 0.0));
            assert!((model.fast_lin_dense[0] - 1.6797075).abs() < 1e-6);
        }
        cfg.spatial_model = Some(Arc::new(model));
    }
    let mut ai = FastAI::new(cfg);
    let mut tracker = BagTracker::new();
    let mut st = Stacker::new(
        Ruleset::jstris_180().into(),
        Config::jstris_100l(Some(seed)),
    );
    let mut cleared = 0usize;
    let mut pieces = 0usize;
    let mut draws = 0;
    let mut reveal = 6;
    let span = args.iter().find_map(|s| s.strip_prefix("span=").map(|v| v.parse::<usize>().unwrap()));
    if let Some(n) = span {
        assert!(cfg!(feature="route-probe") && matches!(n,2|3) && !probe && !reactive);
        assert!(arm=="R6" && args.iter().any(|s| s=="staged"));
    }
    #[cfg(feature = "route-probe")]
    let mut pending = std::collections::VecDeque::<u32>::new();
    let mut seen = HashSet::new();
    let mut prev = Vec::new();
    let mut status = "cap";
    println!(
        "{}",
        json!({"args":[seed.to_string(),"100","0","zero",arm.clone()],"probe":probe,"reactive":reactive})
    );
    for turn in 0..260 {
        let elapsed = if clock { prof::cpu_us() - start } else { 0 };
        let mut snap = match st.snapshot() {
            Some(s) => s,
            None => {
                status = "topout";
                break;
            }
        };
        assert_eq!(snap.queue.len(), 6);
        if turn > 0 {
            assert_eq!(prev[reveal..], snap.queue[..6 - reveal]);
        }
        let mask = tracker.observe(snap.hold, &snap.queue);
        draws += reveal;
        assert_eq!(mask.count_ones() as usize, 7 - draws % 7);
        let g = st.garbage_rows();
        let remaining = 100 - cleared;
        assert!(g <= 9 && g <= remaining && g > 0);
        let terminal = g == remaining;
        // Public switch only: once no unseen rows remain, F, R and W use Nine Deep.
        let continuing = matches!(arm.as_str(), "R" | "R6" | "W" | "S") && !terminal;
        #[cfg(feature = "numeric-probe")]
        if args.iter().any(|v| v == "staged") {
            assert!(arm == "R6" && !contest && ai.beam_config.ds_skip_discarded);
            ai.beam_config.staged = continuing;
            ai.beam_config.protect_first = continuing && args.iter().any(|v| v == "protect-first");
        }
        if arm == "R6" {
            ai.beam_config.root_pimc_ds_target = if continuing { 6 } else { 0 };
            assert_eq!(ai.beam_config.root_pimc_prescreen_worlds, 0);
        }
        if arm == "S" {
            ai.beam_config.root_pimc_worlds = if terminal { 16 } else { 64 };
        }
        if arm == "W" {
            // W differs from R only in beam capacity inside each midgame world.
            ai.beam_config.root_pimc_width = if terminal { 36 } else { 108 };
        }
        // Only the planner sees a shorter board. Preserve the topmost
        // garbage, all cells above it and the entire public piece state.
        let local = match arm.as_str() {
            "L4" => g.min(4),
            "L6" => g.min(6),
            _ => g,
        };
        let cut = g - local;
        if cut > 0 {
            assert!(!reactive && !probe);
            snap.matrix.remove_rows(0..cut as u16);
        }
        let plan = if arm == "A" { remaining } else if continuing {
            blockfish::ai::nine::SUPPLY as usize
        } else { local };
        ai.beam_config.simulate_cheese_spawn = arm == "A" || continuing;
        ai.beam_config.suppress_finite_shortcuts =
            matches!(arm.as_str(), "B" | "F" | "R" | "R6" | "W" | "S") && !terminal;
        let mut rows = [0u16; 20];
        for ((r, c), _) in st.matrix() {
            rows[r as usize] |= 1 << c;
        }
        let mut record = json!({"turn":turn,"remaining":remaining,"g":g,"plan":plan,"terminal":terminal,
            "rows":rows,"deadline":st.deadline(),"spawned":st.garbage_spawned(),"cur":st.current_piece_type(),
            "hold":st.held(),"q":st.next(),"mask":mask,"draws":draws});
        if arm == "R6" {
            record["target"] = json!(ai.beam_config.root_pimc_ds_target);
            assert_eq!(local, g);
        }
        record["world_count"] = json!(ai.beam_config.root_pimc_worlds);
        record["world_width"] = json!(ai.beam_config.root_pimc_width);
        if probe {
            for key in [
                "rows",
                "deadline",
                "remaining",
                "g",
                "spawned",
                "cur",
                "hold",
                "q",
                "mask",
                "draws",
            ] {
                assert_eq!(record[key], reference[turn][key]);
            }
        }
        let sampled = !probe || seen.insert((g, terminal));
        #[cfg(feature = "numeric-probe")]
        let sampled = if numeric.is_some() { [24, 60, 96].contains(&turn) } else { sampled };
        #[cfg(feature = "numeric-probe")]
        let sampled = if batch.is_some() { turn < 144 && turn % 12 == 0 } else { sampled };
        #[cfg(feature = "numeric-probe")]
        let sampled = if let Some(mode) = reuse {
            // Six blocks of three consecutive decisions. Reset between blocks.
            ai.beam_config.reuse = if matches!(mode,3|5) && turn%24==0 { mode-1 } else { mode };
            focus.map_or(turn<144 && turn%24<3, |n| turn as usize == n)
        } else { sampled };
        #[cfg(feature = "numeric-probe")]
        if contest {
            assert!(arm=="R6" && !probe && !reactive && ai.beam_config.ds_skip_discarded);
            ai.beam_config.reuse = if continuing { 1 } else { 0 };
            ai.beam_config.prior = if continuing { hint.take() } else { None };
            if continuing { blockfish::ai::numeric_probe::start_batch(0); }
        }
        let mut inputs = Vec::new();
        if sampled {
            let ctx = GameContext {
                garbage_rows: Some(local as u16),
                remaining_garbage: Some(plan as u16),
                next_bag_mask: Some(mask),
            };
            #[cfg(feature = "numeric-probe")]
            if let Some(anchor) = numeric {
                assert!(remaining > 20 && !terminal && snap.hold.is_some());
                blockfish::ai::numeric_probe::begin(remaining as u16, anchor);
            }
            #[cfg(feature = "numeric-probe")]
            if let Some(i) = batch {
                assert!(!terminal);
                blockfish::ai::numeric_probe::start_batch(i);
            }
            #[cfg(feature = "route-probe")]
            if span.is_some() {
                if !continuing { pending.clear(); }
                ai.beam_config.follow = pending.pop_front();
                ai.beam_config.reuse = u8::from(continuing);
                if continuing { blockfish::ai::numeric_probe::start_batch(0); }
            }
            prof::begin();
            let mv = match ai.search_with_ctx(&snap, ctx) {
                Some(m) => m,
                None => {
                    status = "no_move";
                    break;
                }
            };
            let profile = prof::finish(mv.nodes_evaluated);
            #[cfg(feature = "route-probe")]
            if let Some(n) = span.filter(|_| continuing) {
                let d = blockfish::ai::numeric_probe::end_batch();
                let prior = ai.beam_config.follow;
                let used = prior.is_some() && mv.nodes_evaluated == 0;
                let chosen = d["chosen"].as_u64();
                let votes: Vec<_> = d["prefix"].as_array().into_iter().flatten()
                    .filter(|v| chosen.is_some() && v[0].as_u64()==chosen)
                    .map(|v| (v[1].as_u64().unwrap(),v[2][0].as_u64().unwrap() as u32,
                              v[2][1].as_u64().unwrap() as u32)).collect();
                if !used {
                    pending.clear();
                    if votes.len()==16 && votes.iter().enumerate().all(|(i,v)| v.0==i as u64)
                        && votes.iter().all(|v| v.1==votes[0].1) {
                        pending.push_back(votes[0].1);
                        if n==3 && votes.iter().all(|v| v.2==votes[0].2) {
                            pending.push_back(votes[0].2);
                        }
                    }
                }
                record["route"] = json!({"span":n,"prior":prior,"used":used,"votes":votes,
                    "pending":pending,"chosen":chosen.map(|k| &d["roots"][k as usize])});
            }
            #[cfg(feature = "numeric-probe")]
            if numeric.is_some() {
                record["numeric"] = blockfish::ai::numeric_probe::finish();
                record["top"] = json!(ai.last_top_candidates());
            }
            #[cfg(feature = "numeric-probe")]
            if batch.is_some() {
                record["draw"] = blockfish::ai::numeric_probe::end_batch();
            }
            #[cfg(feature = "numeric-probe")]
            if contest && continuing {
                let d = blockfish::ai::numeric_probe::end_batch();
                let roots = d["roots"].as_array().unwrap();
                let chosen = d["chosen"].as_u64();
                let votes: Vec<_> = d["next"].as_array().into_iter().flatten()
                    .filter(|x| x[0].as_u64()==chosen)
                    .map(|x| x[2].as_u64().unwrap() as u32).collect();
                let scored: Vec<_> = d["scores"].as_array().unwrap().iter()
                    .map(|v| &roots[v[0].as_u64().unwrap() as usize]).collect();
                hint = if votes.len()==16 && votes.iter().all(|&a| a==votes[0]) {
                    Some(votes[0])
                } else { None };
                record["contest"] = json!({"prior":ai.beam_config.prior,"before":d["before"],"scored":scored,
                    "chosen":chosen.map(|k| &roots[k as usize]),"votes":votes});
            }
            inputs = mv.inputs;
            assert_eq!(inputs.pop(), Some(Input::HD));
            if reactive && snap.hold.is_none() && inputs.first() == Some(&Input::Hold) {
                // The Hold decision has been made from the original observation.
                let mut post = st.clone();
                assert!(post.hold());
                let obs = post.snapshot().unwrap();
                assert_eq!(&obs.queue[..5], &snap.queue[1..]);
                assert_eq!(obs.hold, Some(snap.queue[0]));
                let bit = 1u8 << blockfish::ai::fast::color_to_idx(obs.queue[5]);
                assert_ne!(mask & bit, 0);
                let rest = mask & !bit;
                let revealed_mask = if rest == 0 { 127 } else { rest };
                ai.beam_config.root_hold_used = true;
                prof::begin();
                let next = ai
                    .search_with_ctx(
                        &obs,
                        GameContext {
                            next_bag_mask: Some(revealed_mask),
                            ..ctx
                        },
                    )
                    .expect("a precommitted reachable placement exists");
                let post_profile = prof::finish(next.nodes_evaluated);
                ai.beam_config.root_hold_used = false;
                let mut next_path = next.inputs;
                assert_eq!(next_path.pop(), Some(Input::HD));
                assert!(!next_path.contains(&Input::Hold));
                record["after_hold"] = json!({"q":post.next(),"cur":post.current_piece_type(),"hold":post.held(),
                    "mask":revealed_mask,"prior_path":format!("{:?}",inputs),"nodes":next.nodes_evaluated,
                    "profile":post_profile});
                inputs.truncate(1);
                inputs.extend(next_path);
            }
            record["proposal"] = json!(format!("{:?}", inputs));
            record["nodes"] = json!(mv.nodes_evaluated);
            record["profile"] = json!(profile);
        }
        if arm == "L4" || arm == "L6" {
            // Check that the physical placement lands where the planner intended.
            let cells: Vec<_> = st.matrix()
                .filter(|&((r, _), _)| r >= cut as u16)
                .map(|((r, c), v)| ((r - cut as u16, c), v)).collect();
            let mut small = Stacker::from_jstris_state(Ruleset::jstris_180().into(),
                &cells, &[], st.current_piece_type().unwrap(), st.held(), st.next());
            assert_eq!(small.snapshot().as_ref(), Some(&snap));
            assert_eq!(small.garbage_rows(), local);
            small.run(inputs.clone());
            let mut real = st.clone();
            real.run(inputs.clone());
            let expected = small.current_piece_ghost().map(|(p,y,x,r)| (p,y+cut as i16,x,r));
            record["cut"] = json!(cut);
            record["landing_ok"] = json!(expected.is_some() && real.current_piece_ghost() == expected);
        }
        if probe {
            inputs = path(reference[turn]["path"].as_str().unwrap());
        }
        if clock { record["start_us"] = json!(elapsed); }
        record["path"] = json!(format!("{:?}", inputs));
        if sampled {
            println!("{}", record);
        }
        prev = snap.queue;
        reveal = 1 + usize::from(snap.hold.is_none() && inputs.first() == Some(&Input::Hold));
        st.run(inputs);
        let digs = st.hard_drop().1;
        assert!(digs <= 1);
        cleared += digs;
        pieces += 1;
        if st.is_top_out() {
            status = "topout";
            break;
        }
        if cleared == 100 {
            status = "finish";
            break;
        }
        // Distinct consecutive holes allow at most one dig per connected piece.
        // Even perfect digging cannot finish within 161 once this bound fails.
        if hunt && pieces + (100 - cleared) > 161 {
            status = "over161";
            break;
        }
    }
    let mut usage = std::mem::MaybeUninit::<libc::rusage>::uninit();
    assert_eq!(
        unsafe { libc::getrusage(libc::RUSAGE_SELF, usage.as_mut_ptr()) },
        0
    );
    // VmHWM measures the current Linux process image after exec.
    let status_text = std::fs::read_to_string("/proc/self/status").unwrap();
    let peak_image_kib: u64 = status_text
        .lines()
        .find_map(|line| line.strip_prefix("VmHWM:"))
        .and_then(|line| line.split_whitespace().next())
        .unwrap()
        .parse()
        .unwrap();
    println!(
        "{}",
        json!({"status":status,"pieces":pieces,"cleared":cleared,"cpu_us":prof::cpu_us()-start,
        "image_peak_kib":peak_image_kib,"peak_kib":unsafe{usage.assume_init()}.ru_maxrss})
    );
}
