//! Single-game CPU benchmark. See research/full_cheese_9l for the experiment driver.
use block_stacker::{Config, Ruleset, Stacker};
use blockfish::{
    ai::{
        fast::{color_to_idx, idx_to_color, FastBoard, FastShapeTable},
        BeamConfig, FastAI, GameContext, Snapshot, SpatialValueModel,
    },
    Input, StackerExt as _,
};
use serde::Serialize;
use std::{fs, sync::Arc, time::Instant};

#[derive(Clone, Copy)]
struct Spec<'a> {
    task: &'a str,
    seed: u64,
    debt: i64,
    profile: &'a str,
    reveal: &'a str,
    variant: &'a str,
    gate: u16,
}

#[derive(Default)]
struct SeenBag {
    revealed: usize,
    mask: u8,
}

impl SeenBag {
    fn see(&mut self, snap: &Snapshot, draws: usize) {
        assert_eq!(snap.queue.len(), 6);
        if self.revealed == 0 {
            assert_eq!(draws, 6);
            self.mask = 0x7f;
        }
        for &piece in &snap.queue[6 - draws..] {
            let bit = 1 << color_to_idx(piece);
            assert_ne!(self.mask & bit, 0, "failed 7-bag observation audit");
            self.mask ^= bit;
            if self.mask == 0 {
                self.mask = 0x7f;
            }
            self.revealed += 1;
        }
    }
}

#[derive(Serialize)]
struct Observation {
    board_bottom_up: Vec<String>,
    deadline: String,
    current_and_next_five: String,
    hold: Option<char>,
    revealed: usize,
    bag_mask: u8,
    garbage: usize,
    spawned: usize,
}

fn observe(st: &Stacker, snap: &Snapshot, bag: &SeenBag) -> Observation {
    let mut board = [['.'; 10]; 20];
    let mut height = 0;
    for ((r, c), ch) in st.matrix() {
        board[r as usize][c as usize] = ch;
        height = height.max(r as usize + 1);
    }
    Observation {
        board_bottom_up: board[..height]
            .iter()
            .map(|row| row.iter().collect())
            .collect(),
        deadline: st.deadline().iter().collect(),
        current_and_next_five: snap.queue.iter().map(|c| c.as_char()).collect(),
        hold: snap.hold.map(|c| c.as_char()),
        revealed: bag.revealed,
        bag_mask: bag.mask,
        garbage: st.garbage_rows(),
        spawned: st.garbage_spawned(),
    }
}

#[derive(Serialize)]
struct Turn {
    before: Observation,
    after_empty_hold: Option<Observation>,
    inputs: Vec<String>,
    lines: usize,
    dug: usize,
    added: usize,
    nodes: usize,
    search_us: u128,
    ordinary_cells_after: usize,
}

#[derive(Serialize)]
struct Game<'a> {
    task: &'a str,
    seed: u64,
    debt: i64,
    profile: &'a str,
    reveal: &'a str,
    variant: &'a str,
    gate: u16,
    cap: usize,
    roll_in: Vec<Turn>,
    turns: Vec<Turn>,
    finish: &'static str,
    dug: usize,
    wall_us: u128,
    cpu_ticks: u64,
}

fn cpu_ticks() -> u64 {
    let stat = fs::read_to_string("/proc/self/stat").expect("Linux procfs");
    stat.rsplit_once(')')
        .unwrap()
        .1
        .split_whitespace()
        .skip(11)
        .take(2)
        .map(|value| value.parse::<u64>().unwrap())
        .sum()
}

fn search_config(model: Arc<SpatialValueModel>, profile: &str) -> BeamConfig {
    BeamConfig {
        spatial_model: Some(model),
        rollout_top_k: 0,
        beam_width: if profile == "roll-in" { 8 } else { 80 },
        max_per_root: if profile == "roll-in" { 4 } else { 16 },
        bag_det_extend: true,
        endgame_solver: profile == "formal",
        simulate_cheese_spawn: true,
        jstris_official_rules: true,
        root_pimc_roots: 32,
        root_pimc_fine_roots: 10,
        root_pimc_worlds: match profile {
            "roll-in" => 0,
            "screen" => 4,
            _ => 16,
        },
        root_pimc_horizon: if profile == "screen" { 8 } else { 10 },
        root_pimc_width: if profile == "screen" { 18 } else { 36 },
        root_pimc_margin: 500,
        root_pimc_cvar_pct: 25,
        exact_mlp_bound: true,
        no_hallucinated_goal: true,
        ..BeamConfig::default()
    }
}

fn act(
    st: &mut Stacker,
    snap: Snapshot,
    bag: &mut SeenBag,
    ai: &mut FastAI,
    shapes: &FastShapeTable,
    remaining: u16,
    adaptive: bool,
) -> Option<Turn> {
    let before = observe(st, &snap, bag);
    let context = |mask| GameContext {
        garbage_rows: Some(before.garbage as u16),
        remaining_garbage: Some(remaining),
        next_bag_mask: Some(mask),
    };
    let start = Instant::now();
    let mut action = ai.search_with_ctx(&snap, context(bag.mask))?;
    let mut nodes = action.nodes_evaluated;
    let empty_hold = snap.hold.is_none() && action.best_place.did_hold;
    let mut after_empty_hold = None;
    let mut inputs = Vec::new();

    if empty_hold {
        assert_eq!(action.inputs.first(), Some(&Input::Hold));
        assert!(st.hold());
        let revealed = st.snapshot()?;
        assert_eq!(revealed.hold, Some(snap.queue[0]));
        assert_eq!(revealed.queue[..5], snap.queue[1..6]);
        bag.see(&revealed, 1);
        after_empty_hold = Some(observe(st, &revealed, bag));
        inputs.push(Input::Hold);
        if adaptive {
            if let Some(updated) = ai.search_after_hold(&revealed, context(bag.mask)) {
                assert!(!updated.best_place.did_hold);
                nodes += updated.nodes_evaluated;
                action = updated;
            } else {
                action.inputs.remove(0);
            }
        } else {
            action.inputs.remove(0);
        }
    }

    let search_us = start.elapsed().as_micros();
    assert_eq!(action.inputs.pop(), Some(Input::HD));
    assert!(!action.inputs.contains(&Input::HD));
    assert!(action
        .inputs
        .iter()
        .skip(1)
        .all(|input| *input != Input::Hold));
    let mut after = FastBoard::from_basic_matrix(&snap.matrix, before.garbage as u16);
    let fp = action.best_place;
    let orient = &shapes.shapes[fp.color_idx as usize].orients[fp.tf.2 as usize];
    let (fast_lines, fast_dug, _) = after.place_and_sift(orient, fp.norm_i, fp.norm_j);
    st.run(action.inputs.iter().copied());
    if st.is_top_out() {
        return None;
    }
    assert_eq!(
        st.current_piece_type(),
        Some(idx_to_color(fp.color_idx as usize).as_char())
    );
    let (lines, dug) = st.hard_drop();
    assert_eq!((lines, dug), (fast_lines as usize, fast_dug as usize));
    let added = st.garbage_spawned() - before.spawned;
    let g = before.garbage - dug;
    let refill = if lines == 0 {
        9 - g
    } else {
        usize::from(dug > 0 && g < 3)
    };
    assert_eq!(added, refill.min(remaining as usize - before.garbage));
    assert_eq!(st.garbage_rows(), g + added);
    if !st.is_top_out() && after.rows < 20 && before.deadline.trim().is_empty() {
        let actual = st.snapshot().unwrap();
        for r in 0..(20 - added) {
            let mask = (0..10).fold(0, |bits, c| {
                bits | (u16::from(actual.matrix.get(((r + added) as u16, c))) << c)
            });
            assert_eq!(
                mask,
                after.row(r) & 0x3ff,
                "lock geometry mismatch at row {}",
                r
            );
        }
    }
    inputs.extend(action.inputs);
    inputs.push(Input::HD);
    let normal = st.matrix().filter(|&(_, color)| color != 'G').count();
    Some(Turn {
        before,
        after_empty_hold,
        inputs: inputs.iter().map(|input| format!("{:?}", input)).collect(),
        lines,
        dug,
        added,
        nodes,
        search_us,
        ordinary_cells_after: normal,
    })
}

fn play(spec: Spec<'_>, model: Arc<SpatialValueModel>) -> Game<'_> {
    let start = Instant::now();
    let cpu_start = cpu_ticks();
    let total = if spec.task == "fresh9" { 9 } else { 100 };
    let mut cfg = Config::jstris_100l(Some(spec.seed));
    cfg.garbage.total_lines = Some(total);
    let rules = Ruleset::jstris_180();
    assert_eq!(rules.previews, 5);
    let mut st = Stacker::new(rules.into(), cfg);
    let shapes = FastShapeTable::jstris_180();
    let mut engine = FastAI::new(search_config(model.clone(), spec.profile));
    let mut bag = SeenBag::default();
    let mut draws = 6;
    let mut dug = 0;
    let mut roll_in = Vec::new();

    if spec.task == "cap9" {
        let mut roll_policy = FastAI::new(search_config(model, "roll-in"));
        let min_locks = 3 + spec.seed as usize % 10;
        while roll_in.len() < 40 {
            if roll_in.len() >= min_locks
                && st.garbage_rows() == 9
                && !st.is_matrix_colorless()
                && st.deadline().iter().all(|&c| c == ' ')
                && st.current_piece_type().is_some()
            {
                break;
            }
            let snap = st.snapshot().expect("cap roll-in topped out");
            bag.see(&snap, draws);
            let turn = act(
                &mut st,
                snap,
                &mut bag,
                &mut roll_policy,
                &shapes,
                (100 - dug) as u16,
                false,
            )
            .expect("cap roll-in has no action");
            draws = 1;
            dug += turn.dug;
            roll_in.push(turn);
        }
        assert!(
            roll_in.len() < 40,
            "cap roll-in did not reach a full 9-row position"
        );
        st.stop_garbage_refill();
        dug = 0;
    }

    let target = if spec.task == "100" { 100 } else { 9 };
    let cap = if target == 100 { 240 } else { 45 };
    let mut turns = Vec::new();
    let finish = loop {
        if st.is_top_out() {
            break "top_out";
        }
        if dug == target {
            break "finished";
        }
        if turns.len() == cap {
            break "piece_cap";
        }
        let snap = st.snapshot().expect("live game without an active piece");
        bag.see(&snap, draws);
        let rem = (target - dug) as u16;
        let active = rem >= spec.gate;
        engine.beam_config.deep_hole_debt = if active { spec.debt } else { 0 };
        engine.beam_config.nds_pen = if active && spec.variant == "skim40" {
            40
        } else {
            0
        };
        engine.beam_config.root_pimc_weight_pct = if active && spec.variant == "blend55" {
            55
        } else {
            100
        };
        engine.beam_config.root_pimc_finish_cost = active && spec.variant == "piece_cost";
        engine.beam_config.root_pimc_retry_finite = active && spec.variant == "late12";
        if active && matches!(spec.variant, "long12" | "late12") {
            engine.beam_config.root_pimc_horizon = 12;
            engine.beam_config.root_pimc_width = if spec.variant == "long12" { 12 } else { 6 };
        } else if spec.profile == "screen" {
            engine.beam_config.root_pimc_horizon = 8;
            engine.beam_config.root_pimc_width = 18;
        }

        let Some(turn) = act(
            &mut st,
            snap,
            &mut bag,
            &mut engine,
            &shapes,
            rem,
            spec.reveal == "adaptive",
        ) else {
            break if st.is_top_out() {
                "top_out"
            } else {
                "no_action"
            };
        };
        draws = 1;
        dug += turn.dug;
        turns.push(turn);
    };
    Game {
        task: spec.task,
        seed: spec.seed,
        debt: spec.debt,
        profile: spec.profile,
        reveal: spec.reveal,
        variant: spec.variant,
        gate: spec.gate,
        cap,
        roll_in,
        turns,
        finish,
        dug,
        wall_us: start.elapsed().as_micros(),
        cpu_ticks: cpu_ticks() - cpu_start,
    }
}

fn main() {
    let args: Vec<_> = std::env::args().skip(1).collect();
    assert!(matches!(args.len(), 6 | 7), "full_cheese <fresh9|cap9|100> <seed> <debt-cp> <formal|shared|screen> <atomic|adaptive> <gate> [base|skim40|blend55|piece_cost|long12|late12]");
    assert!(matches!(args[0].as_str(), "fresh9" | "cap9" | "100"));
    assert!(matches!(args[3].as_str(), "formal" | "shared" | "screen"));
    assert!(matches!(args[4].as_str(), "atomic" | "adaptive"));
    let variant = args.get(6).map_or("base", String::as_str);
    assert!(matches!(
        variant,
        "base" | "skim40" | "blend55" | "piece_cost" | "long12" | "late12"
    ));
    assert!(
        args[3] == "screen" || !matches!(variant, "long12" | "late12"),
        "PIMC budget reallocation was defined against the screen profile"
    );
    let spec = Spec {
        task: &args[0],
        seed: args[1].parse().unwrap(),
        debt: args[2].parse().unwrap(),
        profile: &args[3],
        reveal: &args[4],
        variant,
        gate: args[5].parse().unwrap(),
    };
    let mut model = SpatialValueModel::load_from_file("models/spatial_bc4.txt").expect("load BC-4");
    model.prepare_fast();
    let game = play(spec, Arc::new(model));
    println!("{}", serde_json::to_string(&game).unwrap());
}
