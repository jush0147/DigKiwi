//! Offline full-information witnesses and independent legal continuation tests.
use super::{
    act_with, cpu_ticks, entry, finite9_rank, observe, search_config, Entry, Observation, Spec,
    Turn,
};
use blockfish::ai::{
    fast::{color_to_idx, idx_to_color, FastBoard, FastPlace, FastPlaceGen, FastShapeTable},
    search_profile::trace_roots,
    BeamResult, FastAI, GameContext, SpatialValueModel,
};
use blockfish::{Color, StackerExt};
use serde::Serialize;
use std::{collections::HashSet, convert::TryFrom, sync::Arc};

const DISCOVERY: usize = 3;
const CHECK: usize = 4;
const MAX_LOCKS: usize = 22;
const WIDTH: usize = 384;

fn same(a: FastPlace, b: FastPlace, shapes: &FastShapeTable) -> bool {
    let shape =
        |p: FastPlace| shapes.shapes[p.color_idx as usize].orients[p.tf.2 as usize].local_mat_idx;
    (a.color_idx, a.norm_i, a.norm_j, a.did_hold, shape(a))
        == (b.color_idx, b.norm_i, b.norm_j, b.did_hold, shape(b))
}

#[derive(Clone, Copy, Eq, Hash, PartialEq)]
struct State {
    board: FastBoard,
    held: Option<u8>,
    cursor: usize,
}

#[derive(Clone, Copy)]
struct Edge {
    parent: usize,
    place: FastPlace,
}

struct Found {
    path: Option<Vec<FastPlace>>,
    expanded: usize,
}

fn solve(
    initial: State,
    queue: &[u8],
    shapes: &FastShapeTable,
    model: &SpatialValueModel,
    cap: usize,
    forced: Option<FastPlace>,
) -> Found {
    let mut expanded = 0;
    let mut frontier = vec![initial];
    let mut history: Vec<Vec<Edge>> = Vec::new();
    let mut generator = FastPlaceGen::new();
    let mut places = Vec::new();
    let mut seen = HashSet::new();
    let mut next = Vec::new();
    for lock in 1..=cap {
        next.clear();
        seen.clear();
        let mut goal = None;
        for (parent, state) in frontier.iter().enumerate() {
            let current = queue[state.cursor];
            let hold_piece = state.held.or_else(|| queue.get(state.cursor + 1).copied());
            generator.generate_for_state(
                shapes,
                &state.board,
                Some(current),
                hold_piece,
                &mut places,
            );
            for &place in &places {
                if lock == 1 && forced.is_some_and(|fixed| !same(fixed, place, shapes)) {
                    continue;
                }
                expanded += 1;
                let mut after = *state;
                let orient = &shapes.shapes[place.color_idx as usize].orients[place.tf.2 as usize];
                after
                    .board
                    .place_and_sift(orient, place.norm_i, place.norm_j);
                let g = after.board.garbage_rows as usize;
                // Even an I cannot fill more than four distinct garbage rows in a lock.
                if after.board.rows >= 20 || lock + g.div_ceil(4) > cap {
                    continue;
                }
                let edge = Edge { parent, place };
                if g == 0 {
                    let cells = after.board.data[..after.board.rows as usize]
                        .iter()
                        .map(|row| (row & 0x3ff).count_ones())
                        .sum::<u32>();
                    if goal.as_ref().is_none_or(|&(best, _)| cells < best) {
                        goal = Some((cells, edge));
                    }
                    continue;
                }
                after.cursor += 1 + usize::from(place.did_hold && state.held.is_none());
                if place.did_hold {
                    after.held = Some(current);
                }
                if !seen.insert(after) {
                    continue;
                }
                let known = &queue[after.cursor..];
                let hand = after.held.or_else(|| known.first().copied());
                let mask = known
                    .iter()
                    .skip(usize::from(after.held.is_none()))
                    .take(5)
                    .fold(0, |mask, &p| mask | (1 << p));
                let score = model.evaluate_board_with_bag(&after.board, g as u16, hand, mask);
                // Generation order fixes the result on ties without relying on hash order.
                next.push(((score, next.len()), after, edge));
            }
        }
        if let Some((_, mut edge)) = goal {
            let mut path = vec![edge.place];
            for layer in history.iter().rev() {
                edge = layer[edge.parent];
                path.push(edge.place);
            }
            path.reverse();
            return Found {
                path: Some(path),
                expanded,
            };
        }
        if next.is_empty() {
            break;
        }
        if next.len() > WIDTH {
            next.select_nth_unstable_by_key(WIDTH, |item| item.0);
            next.truncate(WIDTH);
        }
        next.sort_unstable_by_key(|item| item.0);
        frontier.clear();
        let mut edges = Vec::with_capacity(next.len());
        for &(_, state, edge) in &next {
            frontier.push(state);
            edges.push(edge);
        }
        history.push(edges);
    }
    Found {
        path: None,
        expanded,
    }
}

#[derive(Serialize)]
struct Disagreement {
    lock: usize,
    legal_first: Vec<String>,
    generated: bool,
    main_beam: bool,
    sampled: bool,
    sampled_roots: usize,
    final_rank: Option<usize>,
}

#[derive(Serialize)]
struct Witness {
    expanded: usize,
    status: &'static str,
    turns: Vec<Turn>,
    first_disagreement: Option<Disagreement>,
}

fn replay(source: &Entry, found: &Found, suffix: u64, model: Arc<SpatialValueModel>) -> Witness {
    let mut witness = Witness {
        expanded: found.expanded,
        status: "no_witness",
        turns: Vec::new(),
        first_disagreement: None,
    };
    let Some(path) = &found.path else {
        return witness;
    };
    let mut st = finite9_rank::sampled_stacker(source, Some(suffix));
    let mut bag = source.bag.clone();
    let mut ai = FastAI::new(search_config(model, "screen"));
    let mut remaining = 9;
    for (i, &place) in path.iter().enumerate() {
        let Some(snap) = st.snapshot() else {
            witness.status = "replay_rejected";
            return witness;
        };
        if i > 0 {
            bag.see(&snap, 1);
        }
        if witness.first_disagreement.is_none() {
            let ctx = GameContext {
                garbage_rows: Some(remaining),
                remaining_garbage: Some(remaining),
                next_bag_mask: Some(bag.mask),
            };
            let (legal, trace) = trace_roots(|| ai.search_with_ctx(&snap, ctx));
            if !legal
                .as_ref()
                .is_some_and(|a| same(a.best_place, place, &source.shapes))
            {
                let contains =
                    |places: &[FastPlace]| places.iter().any(|&p| same(p, place, &source.shapes));
                witness.first_disagreement = Some(Disagreement {
                    lock: i + 1,
                    legal_first: legal.map_or_else(Vec::new, |action| inputs(&action)),
                    generated: contains(&trace.generated),
                    main_beam: contains(&trace.main_beam),
                    sampled: contains(&trace.sampled),
                    sampled_roots: trace.sampled.len(),
                    final_rank: trace
                        .final_order
                        .iter()
                        .position(|&p| same(p, place, &source.shapes))
                        .map(|n| n + 1),
                });
            }
        }
        let turn = act_with(
            &mut st,
            snap,
            &mut bag,
            &mut ai,
            &source.shapes,
            remaining,
            false,
            |ai, snap, _| (action_for(ai, snap, place), None),
        );
        let Some(turn) = turn else {
            witness.status = "replay_rejected";
            return witness;
        };
        remaining -= turn.dug as u16;
        witness.turns.push(turn);
    }
    assert_eq!(remaining, 0);
    witness.status = if st.is_top_out() {
        "replay_rejected"
    } else {
        "finished"
    };
    witness
}

fn action_for(
    ai: &mut FastAI,
    snap: &blockfish::ai::Snapshot,
    place: FastPlace,
) -> Option<BeamResult> {
    ai.inputs_for_place(&snap.matrix, place)
        .map(|inputs| BeamResult {
            best_place: place,
            inputs,
            rating: 0,
            nodes_evaluated: 0,
        })
}

fn inputs(action: &BeamResult) -> Vec<String> {
    action
        .inputs
        .iter()
        .map(|input| format!("{:?}", input))
        .collect()
}

#[derive(Serialize)]
struct Discovery {
    suffix: u64,
    cap: usize,
    baseline: finite9_rank::Fork,
    forced: Witness,
    free: Witness,
}

#[derive(Serialize)]
struct Candidate {
    inputs: Vec<String>,
    piece: char,
    screening: Vec<finite9_rank::Fork>,
}

#[derive(Serialize)]
struct Validation {
    suffix: u64,
    baseline: finite9_rank::Fork,
    alternate: Option<finite9_rank::Fork>,
}

#[derive(Serialize)]
struct ResultRow<'a> {
    task: &'a str,
    seed: u64,
    observation: Observation,
    roll_in: Vec<Turn>,
    discovery: Vec<Discovery>,
    candidates: Vec<Candidate>,
    selected: Option<usize>,
    validation: Vec<Validation>,
    width: usize,
    cpu_ticks: u64,
}

fn source_entry(task: &str, seed: u64, model: Arc<SpatialValueModel>) -> Entry {
    let mut source = entry(
        Spec {
            task,
            seed,
            debt: 0,
            profile: "screen",
            reveal: "atomic",
            variant: "base",
            gate: 1,
            scope: None,
            cap_override: None,
        },
        model,
    );
    let snap = source.st.snapshot().unwrap();
    source.bag.see(&snap, source.draws);
    assert_eq!(source.st.garbage_rows(), 9);
    source
}

fn sample_seed(seed: u64, i: usize) -> u64 {
    seed.wrapping_mul(0x9e3779b97f4a7c15) ^ ((i + 1) as u64).wrapping_mul(0xd1b54a32d192ed03)
}

fn visible_context(source: &Entry) -> GameContext {
    let g = source.st.garbage_rows() as u16;
    GameContext {
        garbage_rows: Some(g),
        remaining_garbage: Some(g),
        next_bag_mask: Some(source.bag.mask),
    }
}

fn known_to_teacher(st: &block_stacker::Stacker) -> Vec<u8> {
    st.peek_future_pieces(MAX_LOCKS + 7)
        .into_iter()
        .map(|p| color_to_idx(Color::try_from(p).unwrap()) as u8)
        .collect()
}

pub(super) fn collect(args: &[String], model: Arc<SpatialValueModel>) {
    assert_eq!(
        args.len(),
        3,
        "full_cheese --9l-teacher <fresh9|cap9> <seed>"
    );
    let task = args[1].as_str();
    assert!(matches!(task, "fresh9" | "cap9"));
    let seed: u64 = args[2].parse().unwrap();
    let start = cpu_ticks();
    let source = source_entry(task, seed, model.clone());
    let snap = source.st.snapshot().unwrap();
    let observation = observe(&source.st, &snap, &source.bag);
    let initial = State {
        board: FastBoard::from_basic_matrix(&snap.matrix, 9),
        held: snap.hold.map(|p| color_to_idx(p) as u8),
        cursor: 0,
    };
    let mut ai = FastAI::new(search_config(model.clone(), "screen"));
    let baseline = ai.search_with_ctx(&snap, visible_context(&source)).unwrap();
    let suffix = |i: usize| sample_seed(seed, i);
    let legal_run = |first: &BeamResult, suffix| {
        finite9_rank::continuation(&source, 9, first, model.clone(), Some(suffix))
    };
    let mut discovery = Vec::new();
    let mut actions: Vec<BeamResult> = Vec::new();
    for i in 0..DISCOVERY {
        let tail = suffix(i);
        let control = legal_run(&baseline, tail);
        // Both teachers have the same horizon and must improve on the legal replay.
        let cap = (control.cost() - 1).min(MAX_LOCKS);
        let st = finite9_rank::sampled_stacker(&source, Some(tail));
        let queue = known_to_teacher(&st);
        assert!(queue
            .iter()
            .take(6)
            .copied()
            .eq(snap.queue.iter().map(|&p| color_to_idx(p) as u8)));
        let forced = solve(
            initial,
            &queue,
            &source.shapes,
            &model,
            cap,
            Some(baseline.best_place),
        );
        let free = solve(initial, &queue, &source.shapes, &model, cap, None);
        let fixed_witness = replay(&source, &forced, tail, model.clone());
        let free_witness = replay(&source, &free, tail, model.clone());
        if free_witness.status == "finished" {
            let candidate = free.path.as_ref().unwrap()[0];
            if !same(baseline.best_place, candidate, &source.shapes)
                && !actions
                    .iter()
                    .any(|a| same(a.best_place, candidate, &source.shapes))
            {
                actions.push(action_for(&mut ai, &snap, candidate).unwrap());
            }
        }
        discovery.push(Discovery {
            suffix: tail,
            cap,
            baseline: control,
            forced: fixed_witness,
            free: free_witness,
        });
    }
    let candidates: Vec<_> = actions
        .iter()
        .map(|action| Candidate {
            inputs: inputs(action),
            piece: idx_to_color(action.best_place.color_idx as usize).as_char(),
            screening: discovery
                .iter()
                .map(|world| legal_run(action, world.suffix))
                .collect(),
        })
        .collect();
    let base_cost = discovery
        .iter()
        .map(|world| world.baseline.cost())
        .sum::<usize>();
    let selected = candidates
        .iter()
        .enumerate()
        .map(|(i, c)| {
            (
                c.screening
                    .iter()
                    .map(finite9_rank::Fork::cost)
                    .sum::<usize>(),
                i,
            )
        })
        .min()
        .filter(|&(score, _)| score + 2 <= base_cost)
        .map(|(_, i)| i);
    let validation = (DISCOVERY..DISCOVERY + CHECK)
        .map(|i| {
            let tail = suffix(i);
            Validation {
                suffix: tail,
                baseline: legal_run(&baseline, tail),
                alternate: selected.map(|i| legal_run(&actions[i], tail)),
            }
        })
        .collect();
    let row = ResultRow {
        task,
        seed,
        observation,
        roll_in: source.roll_in,
        discovery,
        candidates,
        selected,
        validation,
        width: WIDTH,
        cpu_ticks: cpu_ticks() - start,
    };
    println!("{}", serde_json::to_string(&row).unwrap());
}

#[derive(Serialize)]
struct Checkpoint<'a> {
    task: &'a str,
    seed: u64,
    originating_suffix: u64,
    roll_in: Vec<Turn>,
    first_turn: Turn,
    disagreement: Disagreement,
    baseline_inputs: Vec<String>,
    alternate_inputs: Vec<String>,
    validation: Vec<Validation>,
    cpu_ticks: u64,
}

pub(super) fn checkpoint(args: &[String], model: Arc<SpatialValueModel>) {
    assert_eq!(
        args.len(),
        4,
        "full_cheese --9l-teacher-checkpoint <fresh9|cap9> <seed> <world:1..3>"
    );
    let task = args[1].as_str();
    assert!(matches!(task, "fresh9" | "cap9"));
    let seed: u64 = args[2].parse().unwrap();
    let world: usize = args[3].parse().unwrap();
    assert!((1..=DISCOVERY).contains(&world));
    let start = cpu_ticks();
    let mut source = source_entry(task, seed, model.clone());
    let snap = source.st.snapshot().unwrap();
    let mut ai = FastAI::new(search_config(model.clone(), "screen"));
    let first = ai.search_with_ctx(&snap, visible_context(&source)).unwrap();
    let tail = sample_seed(seed, world - 1);
    let control = finite9_rank::continuation(&source, 9, &first, model.clone(), Some(tail));
    let st = finite9_rank::sampled_stacker(&source, Some(tail));
    let found = solve(
        State {
            board: FastBoard::from_basic_matrix(&snap.matrix, 9),
            held: snap.hold.map(|p| color_to_idx(p) as u8),
            cursor: 0,
        },
        &known_to_teacher(&st),
        &source.shapes,
        &model,
        (control.cost() - 1).min(MAX_LOCKS),
        Some(first.best_place),
    );
    let witness = replay(&source, &found, tail, model.clone());
    assert_eq!(witness.status, "finished");
    let disagreement = witness.first_disagreement.unwrap();
    assert_eq!(disagreement.lock, 2);

    source.st = st;
    let first_turn = act_with(
        &mut source.st,
        snap,
        &mut source.bag,
        &mut ai,
        &source.shapes,
        9,
        false,
        |_, _, _| (Some(first), None),
    )
    .unwrap();
    let snap = source.st.snapshot().unwrap();
    source.bag.see(&snap, 1);
    let ctx = visible_context(&source);
    let remaining = ctx.garbage_rows.unwrap();
    let baseline = ai.search_with_ctx(&snap, ctx).unwrap();
    let alternate = action_for(&mut ai, &snap, found.path.unwrap()[1]).unwrap();
    assert_eq!(inputs(&baseline), disagreement.legal_first);
    let validation = (100..108)
        .map(|i| {
            let suffix = sample_seed(seed, i);
            let run = |action| {
                finite9_rank::continuation(&source, remaining, action, model.clone(), Some(suffix))
            };
            Validation {
                suffix,
                baseline: run(&baseline),
                alternate: Some(run(&alternate)),
            }
        })
        .collect();
    let row = Checkpoint {
        task,
        seed,
        originating_suffix: tail,
        roll_in: source.roll_in,
        first_turn,
        disagreement,
        baseline_inputs: inputs(&baseline),
        alternate_inputs: inputs(&alternate),
        validation,
        cpu_ticks: cpu_ticks() - start,
    };
    println!("{}", serde_json::to_string(&row).unwrap());
}
