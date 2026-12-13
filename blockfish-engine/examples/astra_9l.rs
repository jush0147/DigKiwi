//! CPU paired trial. Run from the repository root. stdout is a JSONL replay.
#[path = "support/formal.rs"]
mod formal;
use block_stacker::{Config, Ruleset, Stacker};
use blockfish::{
    ai::{BagTracker, BeamConfig, CapGeometry, FastAI, GameContext, SpatialValueModel},
    Input, StackerExt,
};
use serde_json::json;
use std::{
    env,
    io::{self, BufRead},
    sync::Arc,
};

fn new_game(seed: u64, goal: usize) -> Stacker {
    let mut setup = Config::jstris_100l(Some(seed));
    setup.garbage.total_lines = Some(goal);
    Stacker::new(Ruleset::jstris_180().into(), setup)
}

// Fixed full 9L board. Only the simulator owns the conditional bag stream.
fn conditional_game(seed: u64, stream: &str) -> Stacker {
    let base = new_game(seed, 9);
    let q: Vec<_> = stream.chars().collect();
    assert_eq!(q.len(), 56); // 48 locks + empty Hold + preview, rounded to bags
    assert_eq!(base.current_piece_type(), Some(q[0]));
    assert_eq!(base.next(), &q[1..6]);
    for bag in q.chunks_exact(7) {
        let mut sorted = bag.to_vec();
        sorted.sort_unstable();
        assert_eq!(sorted, ['I', 'J', 'L', 'O', 'S', 'T', 'Z']);
    }
    let cells: Vec<_> = base.matrix().collect();
    Stacker::from_jstris_state(Ruleset::jstris_180().into(), &cells, &[], q[0], None, &q[1..])
}

fn board_rows(st: &Stacker) -> [u16; 20] {
    let mut rows = [0; 20];
    for ((r, c), _) in st.matrix() {
        rows[r as usize] |= 1 << c;
    }
    rows
}

fn parse_path(path: &str) -> Vec<Input> {
    let path = path.strip_prefix('[').unwrap().strip_suffix(']').unwrap();
    path.split(", ")
        .filter(|name| !name.is_empty())
        .map(|name| match name {
            "Left" => Input::Left,
            "Right" => Input::Right,
            "Hold" => Input::Hold,
            "CW" => Input::CW,
            "CCW" => Input::CCW,
            "Rot180" => Input::Rot180,
            "SD" => Input::SD,
            _ => panic!("unexpected replay action {}", name),
        })
        .collect()
}

// Independent execution of the recorded inputs, with no policy or search.
fn verify_replay(expect_cap: bool, export: bool, failed: bool) {
    let stdin = io::stdin();
    let mut lines = stdin
        .lock()
        .lines()
        .map(|line| serde_json::from_str::<serde_json::Value>(&line.unwrap()).unwrap());
    let header = lines.next().unwrap();
    let args = &header["args"];
    let seed = args[0].as_str().unwrap().parse().unwrap();
    let goal = args[1].as_str().unwrap().parse().unwrap();
    let prefix: usize = args[2].as_str().unwrap().parse().unwrap();
    let prefix = if args[5] == "fork9" { 0 } else { prefix };
    let conditional = header["stream"].as_str();
    assert_eq!(conditional.is_some(), args[6] == "conditional");
    let mut st = match conditional {
        Some(q) => conditional_game(seed, q),
        None => new_game(seed, goal),
    };
    let mut cleared = 0;
    let mut locks = 0;
    let mut ended = false;
    for t in lines {
        assert!(!ended);
        if t.get("status").is_some() {
            if failed {
                assert!(t["status"]=="topout" || t["status"]=="no_move");
                assert_eq!(t["status"]=="topout", st.is_top_out());
                assert_eq!(t["pieces"], locks-prefix);
                assert_eq!(t["cleared"], cleared);
                assert!(cleared < goal);
                ended = true;
                continue;
            }
            assert_eq!(t["status"], if expect_cap { "cap" } else { "finish" });
            assert_eq!(t["pieces"], json!(locks - prefix));
            assert_eq!(t["cleared"], json!(cleared));
            if expect_cap {
                assert_eq!(locks - prefix, 48);
                assert!(cleared < goal);
            } else {
                assert_eq!(cleared, goal);
            }
            assert!(!st.is_top_out());
            ended = true;
            continue;
        }
        if let Some(layer) = t.get("layer") {
            if layer["pick"].is_number() {
                println!("{}", json!({"lock":locks+1,"actual":landing_id(&st, t["path"].as_str().unwrap())}));
            }
        }
        assert_eq!(t["rows"], json!(board_rows(&st)));
        assert_eq!(t["deadline"], json!(st.deadline()));
        assert_eq!(t["cur"], json!(st.current_piece_type()));
        assert_eq!(t["hold"], json!(st.held()));
        assert_eq!(t["q"], json!(&st.next()[..5]));
        assert_eq!(t["spawned"], json!(if conditional.is_some() { 9 } else { st.garbage_spawned() }));
        assert_eq!(t["g"], json!(st.garbage_rows()));
        assert_eq!(t["remaining"], json!(goal - cleared));
        let path = parse_path(t["path"].as_str().unwrap());
        if export {
            let swap = path.first() == Some(&Input::Hold);
            assert!(!path.iter().skip(1).any(|&key| key == Input::Hold));
            if swap {
                assert!(st.hold());
            }
            if let Some(reveal) = t.get("after_hold") {
                assert!(swap && t["hold"].is_null());
                assert_eq!(reveal["cur"], json!(st.current_piece_type()));
                assert_eq!(reveal["q"], json!(st.next()));
            }
            st.run(path.into_iter().skip(usize::from(swap)));
            let (piece, _, x, rot, ghost) = st.current_piece().unwrap();
            let mut cells: Vec<_> = st.ruleset().coords(piece, rot)
                .map(|(dy, dx)| (ghost + dy as i16, x + dx as i16))
                .collect();
            cells.sort_unstable();
            let (lines, digs) = st.hard_drop();
            cleared += digs;
            println!("{}", json!({
                "piece":piece, "swap":swap, "cells":cells,
                "after_rows":board_rows(&st), "after_deadline":st.deadline(),
                "after_hold":st.held(), "after_g":st.garbage_rows(),
                "lines":lines, "digs":digs
            }));
        } else {
            st.run(path);
            cleared += st.hard_drop().1;
        }
        locks += 1;
    }
    assert!(ended);
}

// Enumerate all distinct first locks in the declared input graph. Hold is
// committed before the placement; the newly exposed preview is not required.
fn opening_locks() {
    use std::collections::{BTreeMap, HashSet, VecDeque};
    let r: serde_json::Value = serde_json::from_reader(io::stdin()).unwrap();
    let g = r["g"].as_u64().unwrap();
    let mut cells = vec![];
    for (y, row) in r["rows"].as_array().unwrap().iter().enumerate() {
        for x in 0..10 {
            if row.as_u64().unwrap() & (1 << x) != 0 {
                cells.push(((y as u16, x), if (y as u64) < g { 'G' } else { 'T' }));
            }
        }
    }
    assert!(r["deadline"].as_array().unwrap().iter().all(|c| c == " "));
    let color = |v: &serde_json::Value| v.as_str().unwrap().chars().next().unwrap();
    let q: Vec<_> = r["q"].as_array().unwrap().iter().map(color).collect();
    let st = Stacker::from_jstris_state(
        Ruleset::jstris_180().into(),
        &cells,
        &[],
        color(&r["cur"]),
        r["hold"].as_str().map(|_| color(&r["hold"])),
        &q,
    );
    let mut locks = BTreeMap::new();
    for swap in [false, true] {
        let mut root = st.clone();
        let mut path = vec![];
        if swap {
            root.hold();
            path.push(Input::Hold);
        }
        if root.is_top_out() {
            continue;
        }
        let mut queue = VecDeque::from([(root, path)]);
        let mut seen = HashSet::new();
        while let Some((s, path)) = queue.pop_front() {
            let (p, y, x, r, ghost) = s.current_piece().unwrap();
            if !seen.insert((y, x, r.rem_euclid(4))) {
                continue;
            }
            let mut footprint: Vec<_> = s
                .ruleset()
                .coords(p, r)
                .map(|(dy, dx)| (ghost + dy as i16, x + dx as i16))
                .collect();
            footprint.sort_unstable();
            locks
                .entry((swap, footprint))
                .or_insert_with(|| format!("{:?}", path));
            for input in [
                Input::Left,
                Input::Right,
                Input::CW,
                Input::CCW,
                Input::Rot180,
                Input::SD,
            ] {
                let mut next = s.clone();
                next.input(input);
                let (_, ny, nx, nr, _) = next.current_piece().unwrap();
                if !seen.contains(&(ny, nx, nr.rem_euclid(4))) {
                    let mut moves = path.clone();
                    moves.push(input);
                    queue.push_back((next, moves));
                }
            }
        }
    }
    println!(
        "{}",
        json!(locks
            .into_iter()
            .map(|((swap, cells), path)| {
                let mut entry = json!({"hold":swap,"cells":cells,"path":path});
                if r["ids"] == true {
                    entry["id"] = json!(landing_id(&st, &path));
                }
                entry
            })
            .collect::<Vec<_>>())
    );
}

// Map a physically replayed landing back to the original search's candidate index.
fn landing_id(st: &Stacker, path: &str) -> Option<usize> {
    use blockfish::ai::fast::{color_to_idx, FastBoard, FastPlaceGen, FastShapeTable};
    let snap = st.snapshot().unwrap();
    let board = FastBoard::from_basic_matrix(&snap.matrix, st.garbage_rows() as u16);
    let fst = FastShapeTable::jstris_180();
    let mut places = Vec::new();
    FastPlaceGen::new().generate_for_state(
        &fst, &board, Some(color_to_idx(snap.queue[0]) as u8),
        Some(color_to_idx(snap.hold.unwrap_or(snap.queue[1])) as u8), &mut places,
    );
    let mut replay = st.clone();
    let inputs = parse_path(path);
    let swap = inputs.first() == Some(&Input::Hold);
    replay.run(inputs);
    let (color, y, x, rot) = replay.current_piece_ghost().unwrap();
    let mut cells: Vec<_> = replay.ruleset().coords(color, rot)
        .map(|(dy,dx)| (y + dy as i16, x + dx as i16)).collect();
    cells.sort_unstable();
    places.iter().position(|fp| {
        let shape = &fst.shapes[fp.color_idx as usize];
        if fp.did_hold != swap || shape.color.as_char() != color { return false; }
        let o = &shape.orients[fp.tf.2 as usize];
        cells.iter().all(|&(i,j)| {
            let dy = (i-fp.norm_i) as usize;
            let dx = (j-fp.norm_j) as usize;
            dy < o.mat_rows as usize && dx < o.mat_cols as usize && o.row_masks[dy] & (1<<dx) != 0
        })
    })
}

fn main() {
    let args: Vec<_> = env::args().skip(1).collect();
    if args == ["--opening-locks"] {
        opening_locks();
        return;
    }
    if args == ["--replay-failed"] || args == ["--replay"] || args == ["--replay-cap"] || args == ["--training-replay"] {
        verify_replay(args == ["--replay-cap"], args == ["--training-replay"], args == ["--replay-failed"]);
        return;
    }
    if args == ["--replay-finite-route"] {
        let route: serde_json::Value = serde_json::from_reader(io::stdin()).unwrap();
        let mut st = new_game(route["seed"].as_str().unwrap().parse().unwrap(), 9);
        let mut count = 0;
        for name in ["prefix", "suffix"].iter() {
            for keys in route[*name].as_array().unwrap() {
                assert!(st.garbage_rows() > 0);
                if route["ids"] == true {
                    println!("{}", json!(landing_id(&st, keys.as_str().unwrap())));
                }
                st.run(parse_path(keys.as_str().unwrap()));
                st.hard_drop();
                assert!(!st.is_top_out());
                count += 1;
                if name == &"suffix" && route["export"] == true {
                    println!("{}", json!({"rows":board_rows(&st),"g":st.garbage_rows()}));
                }
            }
        }
        assert_eq!(st.garbage_rows(), 0);
        assert_eq!(route["shorter"], json!(count));
        return;
    }
    let scratch = matches!(args.get(4).map(String::as_str), Some("nine" | "resample" | "double" | "deep"));
    let trained = scratch || args.get(4).map(String::as_str) == Some("trained");
    let natural = args.get(5).map(String::as_str) == Some("natural");
    let continuation = args.get(5).map(String::as_str) == Some("continuation");
    let fork = args.get(5).map(String::as_str) == Some("fork9");
    let scripted = natural || continuation || fork;
    let observed = scratch && args.get(6).map(String::as_str) == Some("observed");
    let conditional = scratch && args.get(6).map(String::as_str) == Some("conditional");
    assert_eq!(
        args.len(),
        5 + usize::from(scripted || trained) + usize::from(conditional || observed),
        "seed supply prefix_length search arm [natural|continuation]"
    );
    let seed: u64 = args[0].parse().unwrap();
    let goal: usize = args[1].parse().unwrap();
    let prefix: usize = args[2].parse().unwrap();
    let warmup: Vec<String> = if scripted {
        let paths: Vec<String> = serde_json::from_reader(io::stdin()).unwrap();
        assert_eq!(paths.len(), prefix);
        assert!((9..100).contains(&goal));
        if continuation || fork { assert_eq!(goal, 9); }
        paths
    } else {
        assert!(matches!(goal, 4..=9 | 100) && prefix <= 3);
        assert!(goal == 9 || prefix == 0);
        Vec::new()
    };
    // Diagnostic replay of a public prefix. Keep the original physical generators.
    let observed_paths: Vec<String> = if observed {
        assert!(goal == 9 && prefix == 0);
        serde_json::from_reader(io::stdin()).unwrap()
    } else {
        Vec::new()
    };
    let trial = if conditional {
        assert!(scratch && goal == 9 && prefix == 0);
        Some(serde_json::from_reader::<_, serde_json::Value>(io::stdin()).unwrap())
    } else {
        None
    };
    let mut st = match &trial {
        Some(r) => conditional_game(seed, r["stream"].as_str().unwrap()),
        None => new_game(seed, goal),
    };
    let mut cfg = BeamConfig::default();
    if scratch {
        assert!((4..=9).contains(&goal) && args[3]=="formal");
        #[cfg(feature="zero-profile")]
        {
            use blockfish::ai::nine::{Nine,SIZE};
            let mut net:Nine=serde_json::from_slice(&std::fs::read(&args[5]).unwrap()).unwrap();
            assert_eq!(net.embeddings.len(),SIZE);
            match args[4].as_str() {
                "resample" => net.salt = 0xd863_6923_4435_215a,
                "double" => net.extra_worlds = 1,
                "deep" => net.extra_worlds = 2,
                _ => (),
            }
            cfg.nine=Some(Arc::new(net));
        }
        #[cfg(not(feature="zero-profile"))]
        panic!("nine requires zero-profile");
    } else {
        let weights = if trained { &args[5] } else { "models/spatial_bc4.txt" };
        let mut model = SpatialValueModel::load_from_file(weights).unwrap();
        match args[4].as_str() {
            "cover" => {
                // Predicted pieces per additional block above holes 2, 3, 4.
                // Undo standardization to express the residual in physical units.
                for (feature, cost) in [(36, 0.55), (42, 0.35), (44, 0.2)].iter().copied() {
                    model.lin_dense[feature] += cost / model.dense_inv_std[feature];
                    model.lin_bias += cost * model.dense_mean[feature];
                }
            }
            "pace" => {
                // Charge one extra piece for each garbage row still present at a leaf.
                model.lin_dense[0] += 1.0 / model.dense_inv_std[0];
                model.lin_bias += model.dense_mean[0];
            }
            "base" | "debt" | "hand" | "safe" | "trained" => (),
            _ => panic!("unknown arm"),
        }
        model.prepare_fast();
        cfg.spatial_model = Some(Arc::new(model));
    }
    cfg.cap_geometry = match args[4].as_str() {
        "debt" => Some(CapGeometry::Vacancies),
        "safe" => Some(CapGeometry::SafeColumns),
        _ => None,
    };
    formal::configure(&mut cfg);
    let preview_only = matches!(args[3].as_str(), "preview512" | "preview2048");
    match args[3].as_str() {
        "preview512" | "preview2048" => {
            assert_eq!(goal, 9);
            cfg.beam_width = if args[3] == "preview512" { 512 } else { 2048 };
            cfg.max_per_root = cfg.beam_width / 4;
            cfg.endgame_solver = false;
            cfg.suppress_finite_shortcuts = true;
            cfg.simulate_cheese_spawn = false;
            cfg.root_pimc_worlds = 0;
            cfg.pimc_worlds = 0;
            cfg.rollout_top_k = 0;
            cfg.rerank_roots = 0;
        }
        "formal" => cfg.endgame_solver = true,
        "visible" | "quick" => {
            if args[3] == "quick" {
                cfg.beam_width = 12;
                cfg.max_per_root = 3;
            }
            if args[4] == "hand" {
                cfg.spend_known_hand = true;
                cfg.beam_width = 72;
                cfg.max_per_root = 14;
            }
            cfg.endgame_solver = false;
            cfg.root_pimc_worlds = 0;
            cfg.root_pimc_roots = 0;
        }
        _ => panic!("unknown search"),
    }
    #[cfg(feature = "zero-profile")]
    let direct = scratch && !conditional && env::var_os("NINE_DIRECT_TOP3").is_some();
    #[cfg(feature = "zero-profile")]
    let once = env::var_os("NINE_DIRECT_ONCE").is_some();
    #[cfg(feature = "zero-profile")]
    let mut changed = false;
    let mut ai = FastAI::new(cfg);
    let mut tracker = BagTracker::new();
    let mut cleared = 0;
    let mut pieces = 0;
    let mut draws = 0;
    let mut prev_queue = Vec::new();
    let mut reveal = 6;
    let mut header = json!({"args":args});
    if let Some(r) = &trial {
        header["stream"] = r["stream"].clone();
    }
    println!("{}", header);
    let mut status = "cap";
    for turn in 0..(if fork { 0 } else { prefix } + if goal <= 9 || natural { 48 } else { 260 }) {
        let mut snap = match st.snapshot() {
            Some(s) => s,
            None => {
                status = "topout";
                break;
            }
        };
        if trial.is_some() {
            // The policy and bag tracker only see Current + Next-5.
            snap.queue = snap.queue[..6].to_vec();
        }
        assert_eq!(snap.queue.len(), 6);
        if turn > 0 {
            assert_eq!(prev_queue[reveal..], snap.queue[..6 - reveal]);
        }
        draws += reveal;
        let mask = tracker.observe(snap.hold, &snap.queue);
        assert_eq!(mask.count_ones() as usize, 7 - draws % 7);
        let visible = st.garbage_rows();
        assert!(visible <= 9 && visible <= goal - cleared);
        if goal <= 9 {
            assert_eq!(visible, goal - cleared);
        }
        let rows = board_rows(&st);
        if natural && turn == prefix {
            assert_eq!((visible, goal - cleared), (9, 9));
        }
        let mut after_hold = None;
        let forced = trial.as_ref().and_then(|r| r["prefix"].get(turn));
        let (mut inputs, nodes) = if let Some(keys) = observed_paths.get(turn) {
            (parse_path(keys), 0)
        } else if let Some(keys) = forced {
            (parse_path(keys.as_str().unwrap()), 0)
        } else if scripted && turn < prefix {
            (parse_path(&warmup[turn]), 0)
        } else if turn < prefix {
            // Fixed legal stress openings. Place away from the surface hole.
            let hole = (!rows[8] & 1023).trailing_zeros();
            let side = if hole < 5 { Input::Right } else { Input::Left };
            let mut path = vec![];
            if turn == 0 {
                path.push(Input::Hold);
            }
            path.extend(std::iter::repeat(side).take(9));
            (path, 0)
        } else {
            let ctx = GameContext {
                garbage_rows: Some(visible as u16),
                remaining_garbage: Some((goal - cleared) as u16),
                next_bag_mask: Some(mask),
            };
            #[cfg(feature = "zero-profile")]
            {
                ai.beam_config.nine_direct_top3 = direct && turn < 4 && !(once && changed);
            }
            let mv = match ai.search_with_ctx(&snap, ctx) {
                Some(m) => m,
                None => {
                    status = "no_move";
                    break;
                }
            };
            #[cfg(feature = "zero-profile")]
            if ai.used_direct_override() {
                assert!(ai.beam_config.nine_direct_top3);
                changed = true;
                if env::var_os("NINE_LOG_TURNS").is_some() {
                    eprintln!("NINE_DIRECT_TURN {}", turn + 1);
                }
            }
            let mut path = mv.inputs;
            assert_eq!(path.pop(), Some(Input::HD));
            let mut work = mv.nodes_evaluated;
            if preview_only && snap.hold.is_none() && path.first() == Some(&Input::Hold) {
                let mut post = st.clone();
                assert!(post.hold());
                let obs = post.snapshot().unwrap();
                assert_eq!(obs.queue.len(), 6);
                assert_eq!(obs.queue[..5], snap.queue[1..]);
                let bit = 1u8 << blockfish::ai::fast::color_to_idx(obs.queue[5]);
                assert_ne!(mask & bit, 0);
                let next_mask = if mask == bit { 127 } else { mask & !bit };
                ai.beam_config.root_hold_used = true;
                let next = ai.search_with_ctx(&obs, GameContext {
                    next_bag_mask: Some(next_mask), ..ctx
                }).unwrap();
                ai.beam_config.root_hold_used = false;
                let mut placement = next.inputs;
                assert_eq!(placement.pop(), Some(Input::HD));
                assert!(!placement.contains(&Input::Hold));
                after_hold = Some(json!({"cur":post.current_piece_type(), "q":post.next(),
                                         "mask":next_mask, "prior":format!("{:?}",path)}));
                path.truncate(1);
                path.extend(placement);
                work += next.nodes_evaluated;
            }
            (path, work)
        };
        reveal = 1 + usize::from(snap.hold.is_none() && inputs.first() == Some(&Input::Hold));
        prev_queue = snap.queue.clone();
        let mut record = json!({"turn":turn,"rows":rows,"deadline":st.deadline(),"hold":st.held(),"q":&st.next()[..5],
            "cur":st.current_piece_type(),"mask":mask,"draws":draws,"spawned":if trial.is_some() { 9 } else { st.garbage_spawned() },
            "g":visible,"remaining":goal-cleared,"path":format!("{:?}",inputs),"nodes":nodes});
        if let Some(obs) = after_hold {
            record["after_hold"] = obs;
        }
        st.run(inputs.drain(..));
        let (_, ds) = st.hard_drop();
        if fork || turn >= prefix {
            pieces += 1;
        } else if !scripted {
            assert_eq!(ds, 0);
        }
        cleared += ds;
        println!("{}", record);
        if st.is_top_out() {
            status = "topout";
            break;
        }
        if cleared == goal {
            status = "finish";
            break;
        }
    }
    println!(
        "{}",
        json!({"status":status,"pieces":pieces,"cleared":cleared})
    );
}
