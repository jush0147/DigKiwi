//! CPU paired trial. Run from the repository root. stdout is a JSONL replay.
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
fn verify_replay() {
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
    let mut st = new_game(seed, goal);
    let mut cleared = 0;
    let mut locks = 0;
    let mut ended = false;
    for t in lines {
        assert!(!ended);
        if t.get("status").is_some() {
            assert_eq!(t["status"], "finish");
            assert_eq!(t["pieces"], json!(locks - prefix));
            assert_eq!(t["cleared"], json!(cleared));
            assert_eq!(cleared, goal);
            assert!(!st.is_top_out());
            ended = true;
            continue;
        }
        assert_eq!(t["rows"], json!(board_rows(&st)));
        assert_eq!(t["deadline"], json!(st.deadline()));
        assert_eq!(t["cur"], json!(st.current_piece_type()));
        assert_eq!(t["hold"], json!(st.held()));
        assert_eq!(t["q"], json!(st.next()));
        assert_eq!(t["spawned"], json!(st.garbage_spawned()));
        assert_eq!(t["g"], json!(st.garbage_rows()));
        assert_eq!(t["remaining"], json!(goal - cleared));
        st.run(parse_path(t["path"].as_str().unwrap()));
        cleared += st.hard_drop().1;
        locks += 1;
    }
    assert!(ended);
}

fn main() {
    let args: Vec<_> = env::args().skip(1).collect();
    if args == ["--replay"] {
        verify_replay();
        return;
    }
    let natural = args.get(5).map(String::as_str) == Some("natural");
    assert_eq!(
        args.len(),
        5 + usize::from(natural),
        "seed supply prefix_length search arm [natural]"
    );
    let seed: u64 = args[0].parse().unwrap();
    let goal: usize = args[1].parse().unwrap();
    let prefix: usize = args[2].parse().unwrap();
    let warmup: Vec<String> = if natural {
        let paths: Vec<String> = serde_json::from_reader(io::stdin()).unwrap();
        assert_eq!(paths.len(), prefix);
        assert!((9..100).contains(&goal));
        paths
    } else {
        assert!(matches!(goal, 9 | 100) && prefix <= 3);
        assert!(goal == 9 || prefix == 0);
        Vec::new()
    };
    let mut st = new_game(seed, goal);
    let mut model = SpatialValueModel::load_from_file("models/spatial_bc4.txt").unwrap();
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
        "base" | "debt" | "hand" | "safe" => (),
        _ => panic!("unknown arm"),
    }
    model.prepare_fast();
    let mut cfg = BeamConfig::default();
    cfg.spatial_model = Some(Arc::new(model));
    cfg.cap_geometry = match args[4].as_str() {
        "debt" => Some(CapGeometry::Vacancies),
        "safe" => Some(CapGeometry::SafeColumns),
        _ => None,
    };
    cfg.rollout_top_k = 0;
    cfg.beam_width = 80;
    cfg.max_per_root = 16;
    cfg.bag_det_extend = true;
    cfg.simulate_cheese_spawn = true;
    cfg.jstris_official_rules = true;
    cfg.root_pimc_prescreen_worlds = 0;
    cfg.root_pimc_roots = 32;
    cfg.root_pimc_fine_roots = 10;
    cfg.root_pimc_worlds = 16;
    cfg.root_pimc_horizon = 10;
    cfg.root_pimc_width = 36;
    cfg.root_pimc_margin = 500;
    cfg.root_pimc_weight_pct = 100;
    cfg.root_pimc_cvar_pct = 25;
    cfg.exact_mlp_bound = true;
    cfg.no_hallucinated_goal = true;
    match args[3].as_str() {
        "formal" => cfg.endgame_solver = true,
        "visible" => {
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
    let mut ai = FastAI::new(cfg);
    let mut tracker = BagTracker::new();
    let mut cleared = 0;
    let mut pieces = 0;
    let mut draws = 0;
    let mut prev_queue = Vec::new();
    let mut reveal = 6;
    println!("{}", json!({"args":args}));
    let mut status = "cap";
    for turn in 0..(prefix + if goal == 9 || natural { 48 } else { 260 }) {
        let snap = match st.snapshot() {
            Some(s) => s,
            None => {
                status = "topout";
                break;
            }
        };
        assert_eq!(snap.queue.len(), 6);
        if turn > 0 {
            assert_eq!(prev_queue[reveal..], snap.queue[..6 - reveal]);
        }
        draws += reveal;
        let mask = tracker.observe(snap.hold, &snap.queue);
        assert_eq!(mask.count_ones() as usize, 7 - draws % 7);
        let visible = st.garbage_rows();
        assert!(visible <= 9 && visible <= goal - cleared);
        if goal == 9 {
            assert_eq!(visible, goal - cleared);
        }
        let rows = board_rows(&st);
        if natural && turn == prefix {
            assert_eq!((visible, goal - cleared), (9, 9));
        }
        let (mut inputs, nodes) = if natural && turn < prefix {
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
            let mv = match ai.search_with_ctx(&snap, ctx) {
                Some(m) => m,
                None => {
                    status = "no_move";
                    break;
                }
            };
            let mut path = mv.inputs;
            assert_eq!(path.pop(), Some(Input::HD));
            (path, mv.nodes_evaluated)
        };
        reveal = 1 + usize::from(snap.hold.is_none() && inputs.first() == Some(&Input::Hold));
        prev_queue = snap.queue.clone();
        let record = json!({"turn":turn,"rows":rows,"deadline":st.deadline(),"hold":st.held(),"q":st.next(),
            "cur":st.current_piece_type(),"mask":mask,"draws":draws,"spawned":st.garbage_spawned(),
            "g":visible,"remaining":goal-cleared,"path":format!("{:?}",inputs),"nodes":nodes});
        // Commit the pre-hold placement, then observe both newly revealed pieces at next lock.
        st.run(inputs.drain(..));
        let (_, ds) = st.hard_drop();
        if turn >= prefix {
            pieces += 1;
        } else if !natural {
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
