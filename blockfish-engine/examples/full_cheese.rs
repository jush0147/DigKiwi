//! Single-game CPU benchmark. See research/full_cheese_9l for the experiment driver.
use block_stacker::{Config, Ruleset, Stacker};
use blockfish::{
    ai::{
        fast::{color_to_idx, idx_to_color, FastBoard, FastShapeTable},
        BeamConfig, BeamResult, FastAI, GameContext, GarbagePlanning, HoldReserve, Snapshot,
        SpatialValueModel,
    },
    Input, StackerExt as _,
};
use serde::{Deserialize, Serialize};

#[cfg(feature = "research-profile")]
use blockfish::ai::search_profile::{self, SearchProfile};
use std::{fs, sync::Arc, time::Instant};

#[path = "support/finite9_rank.rs"]
mod finite9_rank;
#[path = "support/finite9_proposals.rs"]
mod finite9_proposals;
#[cfg(feature = "research-profile")]
#[path = "support/finite9_teacher.rs"]
mod finite9_teacher;

#[derive(Clone, Copy)]
struct Spec<'a> {
    task: &'a str,
    seed: u64,
    debt: i64,
    profile: &'a str,
    reveal: &'a str,
    variant: &'a str,
    gate: u16,
    scope: Option<&'a str>,
    cap_override: Option<usize>,
}

#[derive(Clone, Default)]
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

#[derive(Deserialize, PartialEq, Eq, Hash, Serialize)]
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
    #[serde(skip_serializing_if = "Option::is_none")]
    rerank: Option<finite9_rank::DecisionLog>,
    #[serde(skip_serializing_if = "Option::is_none")]
    placement: Option<finite9_rank::Placement>,
    #[cfg(feature = "research-profile")]
    performance: TurnPerformance,
}

#[cfg(feature = "research-profile")]
#[derive(Serialize)]
struct TurnPerformance {
    cpu_ns: u64,
    peak_rss_kib: u64,
    searches: Vec<SearchProfile>,
}

#[cfg(feature = "research-profile")]
fn peak_rss_kib() -> u64 {
    fs::read_to_string("/proc/self/status")
        .expect("Linux procfs")
        .lines()
        .find_map(|line| line.strip_prefix("VmHWM:"))
        .and_then(|value| value.split_whitespace().next())
        .expect("VmHWM field")
        .parse()
        .unwrap()
}

fn garbage_planning(scope: Option<&str>) -> GarbagePlanning {
    match scope {
        Some("B") => GarbagePlanning::Visible,
        Some("C") => GarbagePlanning::VisibleWithSolver,
        Some("A") | None => GarbagePlanning::FullRace,
        Some(_) => panic!("unknown planning scope"),
    }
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
    #[serde(skip_serializing_if = "Option::is_none")]
    scope: Option<&'a str>,
    #[serde(skip_serializing_if = "Option::is_none")]
    finite9_head: Option<&'a str>,
    #[cfg(feature = "research-profile")]
    peak_rss_kib: u64,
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
    act_with(
        st,
        snap,
        bag,
        ai,
        shapes,
        remaining,
        adaptive,
        |ai, snap, ctx| (ai.search_with_ctx(snap, ctx), None),
    )
}

fn act_with(
    st: &mut Stacker,
    snap: Snapshot,
    bag: &mut SeenBag,
    ai: &mut FastAI,
    shapes: &FastShapeTable,
    remaining: u16,
    adaptive: bool,
    choose: impl FnOnce(
        &mut FastAI,
        &Snapshot,
        GameContext,
    ) -> (Option<BeamResult>, Option<finite9_rank::DecisionLog>),
) -> Option<Turn> {
    #[cfg(feature = "research-profile")]
    let turn_cpu_start = search_profile::cpu_ns();
    let before = observe(st, &snap, bag);
    let context = |mask| GameContext {
        garbage_rows: Some(before.garbage as u16),
        remaining_garbage: Some(remaining),
        next_bag_mask: Some(mask),
    };
    let start = Instant::now();
    #[cfg(feature = "research-profile")]
    let ((action, rerank), profile) =
        search_profile::measure(|| choose(ai, &snap, context(bag.mask)));
    #[cfg(not(feature = "research-profile"))]
    let (action, rerank) = choose(ai, &snap, context(bag.mask));
    let mut action = action?;
    #[cfg(feature = "research-profile")]
    let mut profiles = vec![profile];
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
            #[cfg(feature = "research-profile")]
            let (updated, profile) =
                search_profile::measure(|| ai.search_after_hold(&revealed, context(bag.mask)));
            #[cfg(not(feature = "research-profile"))]
            let updated = ai.search_after_hold(&revealed, context(bag.mask));
            #[cfg(feature = "research-profile")]
            profiles.push(profile);
            if let Some(updated) = updated {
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
    // Finesse starts above the stack, whereas the simulator has a fixed
    // ceiling. Reject a mismatched landing before locking it. Symmetric
    // rotations with the same normalized cells are equivalent.
    let (_, row, col, rot) = st.current_piece_ghost()?;
    let actual = &shapes.shapes[fp.color_idx as usize].orients[rot.rem_euclid(4) as usize];
    if (row + actual.offset.0, col + actual.offset.1, actual.local_mat_idx)
        != (fp.norm_i, fp.norm_j, orient.local_mat_idx)
    {
        eprintln!(
            "unmatched landing: ghost={:?} planned={:?} inputs={:?} observation={}",
            st.current_piece_ghost(), fp.tf, action.inputs, serde_json::to_string(&before).unwrap()
        );
        return None;
    }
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
        rerank,
        placement: None,
        #[cfg(feature = "research-profile")]
        performance: TurnPerformance {
            cpu_ns: search_profile::cpu_ns() - turn_cpu_start,
            peak_rss_kib: peak_rss_kib(),
            searches: profiles,
        },
    })
}

struct Entry {
    st: Stacker,
    shapes: FastShapeTable,
    bag: SeenBag,
    draws: usize,
    roll_in: Vec<Turn>,
}

fn entry(spec: Spec<'_>, model: Arc<SpatialValueModel>) -> Entry {
    let total = if spec.task == "fresh9" { 9 } else { 100 };
    let mut cfg = Config::jstris_100l(Some(spec.seed));
    cfg.garbage.total_lines = Some(total);
    let rules = Ruleset::jstris_180();
    assert_eq!(rules.previews, 5);
    let mut st = Stacker::new(rules.into(), cfg);
    let shapes = FastShapeTable::jstris_180();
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
    }
    Entry {
        st,
        shapes,
        bag,
        draws,
        roll_in,
    }
}

fn play<'a>(
    spec: Spec<'a>,
    model: Arc<SpatialValueModel>,
    head: Option<(&'a str, &finite9_rank::Head)>,
) -> Game<'a> {
    play_with_value(spec, model.clone(), model, head)
}

fn play_with_value<'a>(
    spec: Spec<'a>,
    roll_in_model: Arc<SpatialValueModel>,
    model: Arc<SpatialValueModel>,
    head: Option<(&'a str, &finite9_rank::Head)>,
) -> Game<'a> {
    play_deal(spec, roll_in_model, model, head, None, None)
}

fn play_deal<'a>(
    spec: Spec<'a>,
    roll_in_model: Arc<SpatialValueModel>,
    model: Arc<SpatialValueModel>,
    head: Option<(&'a str, &finite9_rank::Head)>,
    suffix: Option<(usize, u64)>,
    weights: Option<&[f64; 28]>,
) -> Game<'a> {
    let start = Instant::now();
    let cpu_start = cpu_ticks();
    let source = entry(spec, roll_in_model);
    let Entry {
        mut st,
        shapes,
        mut bag,
        mut draws,
        roll_in,
    } = source;
    let mut config = search_config(model, spec.profile);
    config.garbage_planning = garbage_planning(spec.scope);
    match spec.variant {
        "progress" | "reserve" | "combined" => {
            config.stratify_rem_g = true;
            config.stratify_reserve = spec.variant != "progress";
            config.world_reserve = spec.variant == "combined";
        }
        "world_reserve" => config.world_reserve = true,
        "known80" => config.root_pimc_worlds = 0,
        "plain160" | "strata160" => {
            config.root_pimc_worlds = 0;
            config.beam_width = 160;
            config.max_per_root = 32;
            config.stratify_rem_g = spec.variant == "strata160";
        }
        "two" => config.root_pimc_worlds = 2,
        // Frozen once at the nine-line entrance, using the observable stack.
        "entrance" => {
            config.root_pimc_worlds = if st.matrix().any(|(_, color)| color != 'G') {
                2
            } else {
                0
            };
        }
        _ => {}
    }
    let placement_mode = spec.variant == "placement";
    let mut challenger = (placement_mode || spec.variant == "first_placement").then(|| {
        let mut other = config.clone();
        other.beam_width = 160;
        other.max_per_root = 32;
        other.root_pimc_worlds = 0;
        FastAI::new(other)
    });
    let baseline = (
        config.beam_width,
        config.max_per_root,
        config.root_pimc_worlds,
    );
    let mut engine = FastAI::new(config);
    let mut switches = 0;
    let mut dug = 0;
    let target = if spec.task == "100" { 100 } else { 9 };
    let cap = spec
        .cap_override
        .unwrap_or(if target == 100 { 240 } else { 45 });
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
        #[cfg(feature = "research-profile")]
        {
            engine.beam_config.root_hold_filter = match (turns.len(), spec.variant) {
                (0, "only_current") => Some(false),
                (0, "only_hold") => Some(true),
                _ => None,
            };
        }
        let fork = suffix.filter(|(lock, _)| *lock == turns.len() + 1);
        if spec.variant == "once_plain160" {
            let cfg = &mut engine.beam_config;
            (cfg.beam_width, cfg.max_per_root, cfg.root_pimc_worlds) =
                if fork.is_some() { (160, 32, 0) } else { baseline };
        }
        if matches!(spec.variant, "once_main" | "once_world") {
            // Isolate the intervention: both continuations use baseline search.
            let main = fork.is_some() && spec.variant == "once_main";
            engine.beam_config.stratify_rem_g = main;
            engine.beam_config.stratify_reserve = main;
            engine.beam_config.world_reserve = fork.is_some() && spec.variant == "once_world";
        }
        if let Some((_, seed)) = fork {
            // Offline paired diagnostics only. Keep everything already seen,
            // including all five previews, and only change the hidden bag.
            let remainder: Vec<char> = (0..7)
                .filter(|i| bag.mask & (1 << i) != 0)
                .map(|i| idx_to_color(i).as_char())
                .collect();
            st.resample_unseen_piece_bag(&remainder, seed);
            let after = st.snapshot().unwrap();
            assert_eq!(after.queue, snap.queue);
            assert_eq!(after.hold, snap.hold);
        }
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
        engine.beam_config.root_pimc_hold_reserve = match (active, spec.variant) {
            (true, "hold_reserve") => HoldReserve::Missing,
            (true, "hold_challenger") => HoldReserve::Shallow,
            _ => HoldReserve::Off,
        };
        if active && matches!(spec.variant, "long12" | "late12") {
            engine.beam_config.root_pimc_horizon = 12;
            engine.beam_config.root_pimc_width = if spec.variant == "long12" { 12 } else { 6 };
        } else if spec.profile == "screen" {
            engine.beam_config.root_pimc_horizon = 8;
            engine.beam_config.root_pimc_width = 18;
        }

        let mut decision = None;
        let Some(mut turn) = act_with(
            &mut st,
            snap,
            &mut bag,
            &mut engine,
            &shapes,
            rem,
            spec.reveal == "adaptive",
            |ai, snap, ctx| match head {
                _ if challenger.is_some() => {
                    let mut base = ai.search_with_ctx(snap, ctx).expect("base move");
                    let mut alt = challenger.as_mut().unwrap().search_with_ctx(snap, ctx)
                        .expect("challenger move");
                    let nodes = base.nodes_evaluated + alt.nodes_evaluated;
                    if base.inputs != alt.inputs {
                        let same = base.best_place.did_hold == alt.best_place.did_hold;
                        if same || !placement_mode {
                            challenger = None;
                        }
                        if same {
                            if placement_mode {
                                decision = Some(finite9_rank::placement(
                                    snap, rem, &shapes, base.best_place, alt.best_place, weights,
                                ));
                            }
                            if decision.as_ref().is_none_or(|d| d.take) {
                                std::mem::swap(&mut base, &mut alt);
                            }
                        }
                    }
                    base.nodes_evaluated = nodes;
                    (Some(base), None)
                }
                Some((_, head))
                    if head.applies_at(turns.len() + 1)
                        && head.max_switches.is_none_or(|n| switches < n) =>
                {
                    head.choose(ai, snap, ctx, &shapes)
                }
                _ => (ai.search_with_ctx(snap, ctx), None),
            },
        ) else {
            break if st.is_top_out() {
                "top_out"
            } else {
                "no_action"
            };
        };
        turn.placement = decision;
        draws = 1;
        dug += turn.dug;
        switches += usize::from(turn.rerank.as_ref().is_some_and(|d| d.chosen_rank > 0));
        turns.push(turn);
        if let Some(scope) = spec.scope {
            if turns.len() % 25 == 0 {
                eprintln!(
                    "{} seed={} locks={} dug={} cpu_ticks={}",
                    scope,
                    spec.seed,
                    turns.len(),
                    dug,
                    cpu_ticks() - cpu_start
                );
            }
        }
    };
    Game {
        task: spec.task,
        seed: spec.seed,
        debt: spec.debt,
        profile: spec.profile,
        reveal: spec.reveal,
        variant: spec.variant,
        gate: spec.gate,
        scope: spec.scope,
        finite9_head: head.map(|(name, _)| name),
        #[cfg(feature = "research-profile")]
        peak_rss_kib: peak_rss_kib(),
        cap,
        roll_in,
        turns,
        finish,
        dug,
        wall_us: start.elapsed().as_micros(),
        cpu_ticks: cpu_ticks() - cpu_start,
    }
}

fn legacy_spec(args: &[String]) -> Spec<'_> {
    assert!(matches!(args.len(), 6 | 7), "full_cheese <fresh9|cap9|100> <seed> <debt-cp> <formal|shared|screen> <atomic|adaptive> <gate> [base|skim40|blend55|piece_cost|long12|late12|hold_reserve|hold_challenger]");
    assert!(matches!(args[0].as_str(), "fresh9" | "cap9" | "100"));
    assert!(matches!(args[3].as_str(), "formal" | "shared" | "screen"));
    assert!(matches!(args[4].as_str(), "atomic" | "adaptive"));
    let variant = args.get(6).map_or("base", String::as_str);
    assert!(matches!(
        variant,
        "base" | "skim40" | "blend55" | "piece_cost" | "long12" | "late12" | "hold_reserve" | "hold_challenger"
    ));
    assert!(
        args[3] == "screen" || !matches!(variant, "long12" | "late12"),
        "PIMC budget reallocation was defined against the screen profile"
    );
    Spec {
        task: &args[0],
        seed: args[1].parse().unwrap(),
        debt: args[2].parse().unwrap(),
        profile: &args[3],
        reveal: &args[4],
        variant,
        gate: args[5].parse().unwrap(),
        scope: None,
        cap_override: None,
    }
}

fn visible100_spec(args: &[String]) -> Spec<'_> {
    assert!(
        matches!(args.len(), 3..=5),
        "full_cheese --visible100 <A|B|C> <seed> [piece-cap=280] [atomic|adaptive]"
    );
    let scope = Some(args[1].as_str());
    garbage_planning(scope);
    let reveal = args.get(4).map_or("atomic", String::as_str);
    assert!(matches!(reveal, "atomic" | "adaptive"));
    Spec {
        task: "100",
        seed: args[2].parse().unwrap(),
        debt: 0,
        profile: "formal",
        reveal,
        variant: "base",
        gate: 1,
        scope,
        cap_override: Some(args.get(3).map_or(280, |v| v.parse().unwrap())),
    }
}

#[cfg(feature = "research-profile")]
#[derive(Deserialize)]
struct Probe {
    id: String,
    before: Observation,
    remaining: u16,
    #[serde(default)]
    hold_committed: bool,
    #[serde(default)]
    search_seed: Option<u64>,
}

#[cfg(feature = "research-profile")]
#[derive(Serialize)]
struct ProbeResult {
    id: String,
    scope: String,
    visible: usize,
    action: Option<Placement>,
    inputs: Option<Vec<String>>,
    nodes: usize,
    search: SearchProfile,
}

#[cfg(feature = "research-profile")]
#[derive(Serialize)]
struct Placement {
    piece: char,
    use_hold: bool,
    cells: Vec<(i16, i16)>,
}

#[cfg(feature = "research-profile")]
fn placement(result: &BeamResult, shapes: &FastShapeTable) -> Placement {
    let fp = result.best_place;
    let orient = &shapes.shapes[fp.color_idx as usize].orients[fp.tf.2 as usize];
    let cells = (0..orient.mat_rows as usize)
        .flat_map(|r| {
            (0..orient.mat_cols).filter_map(move |c| {
                let occupied = orient.row_masks[r] & (1 << c) != 0;
                occupied.then(|| (fp.norm_i + r as i16, fp.norm_j + c as i16))
            })
        })
        .collect();
    Placement {
        piece: idx_to_color(fp.color_idx as usize).as_char(),
        use_hold: fp.did_hold,
        cells,
    }
}

#[cfg(feature = "research-profile")]
fn probe(args: &[String], model: Arc<SpatialValueModel>) {
    use blockfish::{BasicMatrix, Color};
    use std::convert::TryFrom;

    let color = |letter| Color::try_from(letter).expect("valid observed piece");
    assert_eq!(
        args.len(),
        3,
        "full_cheese --probe <A|B|C|worlds9|imitate9|audit9> <observations.json>"
    );
    let scope = &args[1];
    let probes: Vec<Probe> = serde_json::from_slice(&fs::read(&args[2]).unwrap()).unwrap();
    let worlds = matches!(scope.as_str(), "worlds9" | "imitate9" | "audit9");
    let mut config = search_config(model, if worlds { "screen" } else { "formal" });
    if !worlds {
        config.garbage_planning = garbage_planning(Some(scope));
    }
    let mut engine = FastAI::new(config.clone());
    let shapes = FastShapeTable::jstris_180();

    for Probe {
        id,
        before: obs,
        remaining,
        hold_committed,
        search_seed,
    } in probes
    {
        assert_eq!(obs.current_and_next_five.len(), 6);
        assert!(obs.deadline.trim().is_empty());
        let mut matrix = BasicMatrix::with_cols(10);
        for (r, row) in obs.board_bottom_up.iter().enumerate() {
            for (c, cell) in row.chars().enumerate() {
                if cell != '.' {
                    matrix.set((r as u16, c as u16));
                }
            }
        }
        let snapshot = Snapshot {
            hold: obs.hold.map(color),
            queue: obs.current_and_next_five.chars().map(color).collect(),
            matrix,
        };
        let ctx = GameContext {
            garbage_rows: Some(obs.garbage as u16),
            remaining_garbage: Some(remaining),
            next_bag_mask: Some(obs.bag_mask),
        };
        if worlds {
            assert!(!hold_committed && obs.garbage == remaining as usize);
            if scope == "audit9" {
                use blockfish::ai::fast::FastPlace;
                assert_eq!(remaining, 9);
                config.search_seed_override = search_seed;
                let mut audit = FastAI::new(config.clone());
                let (result, trace) =
                    search_profile::trace_roots(|| audit.search_with_ctx(&snapshot, ctx));
                let result = result.expect("audit requires a legal move");
                let key = |p: &FastPlace| (p.did_hold, p.color_idx, p.tf.0, p.tf.1, p.tf.2 as u8);
                let main: Vec<_> = trace
                    .main_beam
                    .iter()
                    .map(key)
                    .zip(trace.main_scores)
                    .collect();
                let scores: Vec<_> = trace
                    .world_scores
                    .iter()
                    .map(|(p, pre, costs)| (key(p), pre, costs))
                    .collect();
                println!(
                    "{}",
                    serde_json::json!({
                        "id": id, "seed": trace.search_seed, "queues": trace.world_queues,
                        "main": main, "scores": scores, "action": placement(&result, &shapes),
                        "inputs": result.inputs.iter().map(|i| format!("{:?}", i)).collect::<Vec<_>>(),
                        "nodes": result.nodes_evaluated,
                    })
                );
            } else if scope == "imitate9" {
                finite9_rank::imitate(&snapshot, remaining, &shapes, &id);
            } else {
                finite9_rank::probe_worlds(&mut engine, &snapshot, ctx, &shapes, &id);
            }
            continue;
        }
        let (result, search) = search_profile::measure(|| {
            if hold_committed {
                engine.search_after_hold(&snapshot, ctx)
            } else {
                engine.search_with_ctx(&snapshot, ctx)
            }
        });
        let result = ProbeResult {
            id,
            scope: scope.clone(),
            visible: obs.garbage,
            nodes: result.as_ref().map_or(0, |action| action.nodes_evaluated),
            action: result.as_ref().map(|action| placement(action, &shapes)),
            inputs: result.as_ref().map(|action| {
                action
                    .inputs
                    .iter()
                    .map(|input| format!("{:?}", input))
                    .collect()
            }),
            search,
        };
        println!("{}", serde_json::to_string(&result).unwrap());
    }
}

fn finite_value_features(args: &[String], model: &SpatialValueModel) {
    use blockfish::{
        ai::{
            fast::EMPTY_ROW,
            spatial_val::{extract_spatial_features_ex, DENSE_DIM, SPARSE_DIM},
        },
        Color,
    };
    use std::{
        convert::TryFrom,
        io::{BufRead, BufReader, BufWriter, Write},
    };

    assert_eq!(
        args.len(),
        2,
        "full_cheese --9l-value-features <observations.jsonl>"
    );
    let mut output = BufWriter::new(std::io::stdout().lock());
    let piece = |ch| color_to_idx(Color::try_from(ch).expect("valid piece")) as u8;
    for line in BufReader::new(fs::File::open(&args[1]).unwrap()).lines() {
        let obs: Observation = serde_json::from_str(&line.unwrap()).expect("finite observed state");
        let mut board = FastBoard::empty();
        assert!((1..=9).contains(&obs.garbage) && obs.board_bottom_up.len() >= obs.garbage);
        assert!(obs.board_bottom_up.len() < 20 && obs.deadline.trim().is_empty());
        board.garbage_rows = obs.garbage as u8;
        board.rows = obs.board_bottom_up.len() as u8;
        for (i, row) in obs.board_bottom_up.iter().enumerate() {
            assert_eq!(row.len(), 10);
            board.data[i] = row.bytes().enumerate().fold(EMPTY_ROW, |mask, (c, ch)| {
                mask | (u16::from(ch != b'.') << c)
            });
        }
        let queue: Vec<_> = obs.current_and_next_five.chars().map(piece).collect();
        assert_eq!(queue.len(), 6);
        // Match the in-hand and available-piece convention of the ordinary beam.
        let held = obs.hold.map(piece);
        let hand = held.or_else(|| queue.first().copied());
        let avail = queue[usize::from(held.is_none())..]
            .iter()
            .take(3)
            .fold(0, |mask, &p| mask | (1 << p));
        let mut bits = [0; SPARSE_DIM];
        let mut dense = [0.0; DENSE_DIM];
        let count = extract_spatial_features_ex(
            &board,
            obs.garbage as u16,
            hand,
            avail,
            model.needs_pe,
            &mut bits,
            &mut dense,
        );
        let base = model.predict_extracted(&bits[..count], &dense);
        serde_json::to_writer(&mut output, &(base, dense.as_slice())).unwrap();
        writeln!(output).unwrap();
    }
}

fn finite_value_game(args: &[String], baseline: Arc<SpatialValueModel>) {
    assert_eq!(args.len(), 5, "full_cheese --value-game <fresh9|cap9|100> <seed> <screen|shared|formal> <base|model-path>");
    let profile = match args[3].as_str() {
        "screen" => "screen",
        "shared" => "shared",
        "formal" => "formal",
        _ => panic!("unknown profile"),
    };
    let model = if args[4] == "base" {
        baseline.clone()
    } else {
        Arc::new(SpatialValueModel::load_from_file(&args[4]).expect("load tested value model"))
    };
    let spec = finite9_rank::spec(&args[1], args[2].parse().unwrap(), profile);
    println!(
        "{}",
        serde_json::to_string(&play_with_value(spec, baseline, model, None)).unwrap()
    );
}

#[cfg(feature = "research-profile")]
#[path = "support/projection.rs"]
mod projection;

fn main() {
    let args: Vec<_> = std::env::args().skip(1).collect();
    let mut model = SpatialValueModel::load_from_file("models/spatial_bc4.txt").expect("load BC-4");
    model.prepare_fast();
    let model = Arc::new(model);
    #[cfg(feature = "research-profile")]
    if args.first().map(String::as_str) == Some("--projection") {
        projection::run(model);
        return;
    }
    #[cfg(feature = "research-profile")]
    if args.first().map(String::as_str) == Some("--9l-teacher") {
        finite9_teacher::collect(&args, model);
        return;
    }
    #[cfg(feature = "research-profile")]
    if args.first().map(String::as_str) == Some("--9l-teacher-checkpoint") {
        finite9_teacher::checkpoint(&args, model);
        return;
    }
    match args.first().map(String::as_str) {
        Some("--9l-value-features") => {
            finite_value_features(&args, &model);
            return;
        }
        Some("--value-game") => {
            finite_value_game(&args, model);
            return;
        }
        Some("--placement") => {
            assert_eq!(args.len(), 4);
            assert!(matches!(args[1].as_str(), "fresh9" | "cap9"));
            let mut spec = finite9_rank::spec(&args[1], args[2].parse().unwrap(), "screen");
            spec.variant = "placement";
            let weights: Option<[f64; 28]> = (args[3] != "always").then(|| {
                serde_json::from_slice(&fs::read(&args[3]).unwrap()).unwrap()
            });
            let game = play_deal(spec, model.clone(), model, None, None, weights.as_ref());
            println!("{}", serde_json::to_string(&game).unwrap());
            return;
        }
        Some("--9l-diversity") => {
            assert!(args.len() == 5 || (args.len() == 6 && args[4] != "actual"));
            assert!(matches!(args[1].as_str(), "fresh9" | "cap9"));
            let mut spec = finite9_rank::spec(&args[1], args[2].parse().unwrap(), "screen");
            spec.variant = &args[3];
            assert!(matches!(
                spec.variant,
                "base" | "known80" | "plain160" | "strata160" | "two" | "entrance"
                    | "progress" | "reserve" | "world_reserve" | "combined"
                    | "once_main" | "once_world" | "once_plain160" | "first_placement"
            ) || (cfg!(feature = "research-profile") && matches!(
                spec.variant, "only_current" | "only_hold"
            )));
            let suffix = (args[4] != "actual").then(|| {
                let lock = args.get(5).map_or(1, |s| s.parse::<usize>().unwrap());
                assert!((1..=45).contains(&lock));
                (lock, args[4].parse::<u64>().unwrap())
            });
            assert!(
                suffix.is_some()
                    || !matches!(spec.variant, "once_main" | "once_world" | "once_plain160")
            );
            let game = play_deal(spec, model.clone(), model, None, suffix, None);
            println!("{}", serde_json::to_string(&game).unwrap());
            return;
        }
        Some("--rank-collect") => {
            finite9_rank::collect(&args, model);
            return;
        }
        Some("--rank-play") => {
            finite9_rank::play_ranked(&args, model);
            return;
        }
        Some("--9l-label-context" | "--9l-route-pair") => {
            finite9_rank::label_context(&args, model);
            return;
        }
        Some("--9l-propose") => {
            finite9_proposals::propose(&args, model);
            return;
        }
        Some("--9l-proposal-batch") => {
            finite9_proposals::batch(&args, model);
            return;
        }
        _ => {}
    }
    #[cfg(feature = "research-profile")]
    if args.first().map(String::as_str) == Some("--probe") {
        probe(&args, model);
        return;
    }
    let spec = if args.first().map(String::as_str) == Some("--visible100") {
        assert!(
            cfg!(feature = "research-profile"),
            "--visible100 requires research-profile"
        );
        visible100_spec(&args)
    } else {
        legacy_spec(&args)
    };
    let game = play(spec, model, None);
    println!("{}", serde_json::to_string(&game).unwrap());
}
