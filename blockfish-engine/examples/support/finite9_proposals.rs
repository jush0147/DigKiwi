//! Compare two legal root proposal sources with paired full-9L continuations.
use super::{
    act, act_with, cpu_ticks, entry, finite9_rank, observe, search_config, Entry, Observation, Turn,
};
use blockfish::ai::{
    fast::{color_to_idx, FastBoard, FastPlace, FastPlaceGen, FastShapeTable},
    BeamResult, FastAI, GameContext, Snapshot, SpatialValueModel,
};
use blockfish::{Orientation, StackerExt};
use serde::{Deserialize, Serialize};
use std::{fs, sync::Arc};

const FIRST: usize = 2;
const LAST: usize = 6;
const KNOWN_FINISH: i64 = -29_000_000;

#[derive(Clone, Copy, Deserialize, Serialize)]
struct Placement {
    piece: u8,
    row: i16,
    col: i16,
    rotation: u8,
    hold: bool,
}

impl Placement {
    fn from_place(place: FastPlace) -> Self {
        Self {
            piece: place.color_idx,
            row: place.norm_i,
            col: place.norm_j,
            rotation: place.tf.2 as u8,
            hold: place.did_hold,
        }
    }

    fn matching(self, other: FastPlace, shapes: &FastShapeTable) -> bool {
        let orientations = &shapes.shapes[self.piece as usize].orients;
        (self.piece, self.row, self.col, self.hold)
            == (other.color_idx, other.norm_i, other.norm_j, other.did_hold)
            && orientations[self.rotation as usize].local_mat_idx
                == orientations[other.tf.2 as usize].local_mat_idx
    }

    fn action(self, ai: &mut FastAI, snap: &Snapshot, shapes: &FastShapeTable) -> BeamResult {
        let orientation = &shapes.shapes[self.piece as usize].orients[self.rotation as usize];
        let place = FastPlace {
            color_idx: self.piece,
            did_hold: self.hold,
            norm_i: self.row,
            norm_j: self.col,
            tf: (
                self.row - orientation.offset.0,
                self.col - orientation.offset.1,
                Orientation::from_u8(self.rotation).unwrap(),
            ),
        };
        BeamResult {
            best_place: place,
            inputs: ai
                .inputs_for_place(&snap.matrix, place)
                .expect("reachable input"),
            nodes_evaluated: 0,
            rating: 0,
        }
    }
}

#[derive(Deserialize, Serialize)]
struct Proposal {
    roles: Vec<String>,
    placement: Placement,
    inputs: Vec<String>,
}

impl Proposal {
    fn new(role: &str, action: &BeamResult) -> Self {
        Self {
            roles: vec![role.into()],
            placement: Placement::from_place(action.best_place),
            inputs: inputs(action),
        }
    }
}

fn inputs(action: &BeamResult) -> Vec<String> {
    action
        .inputs
        .iter()
        .map(|input| format!("{:?}", input))
        .collect()
}

#[derive(Deserialize, Serialize)]
struct Anchor {
    task: String,
    seed: u64,
    lock: usize,
    observation: Observation,
    prefix_inputs: Vec<Vec<String>>,
    proposals: Vec<Proposal>,
}

#[derive(Serialize)]
struct Discovery {
    task: String,
    seed: u64,
    anchor: Option<Anchor>,
    compared_roots: usize,
    cpu_ticks: u64,
}

fn source(task: &str, seed: u64, model: Arc<SpatialValueModel>) -> Entry {
    assert!(matches!(task, "fresh9" | "cap9"));
    let mut source = entry(finite9_rank::spec(task, seed, "screen"), model);
    source.bag.see(&source.st.snapshot().unwrap(), source.draws);
    assert_eq!(source.st.garbage_rows(), 9);
    source
}

fn context(source: &Entry, remaining: u16) -> GameContext {
    assert_eq!(source.st.garbage_rows(), remaining as usize);
    GameContext {
        garbage_rows: Some(remaining),
        remaining_garbage: Some(remaining),
        next_bag_mask: Some(source.bag.mask),
    }
}

pub(super) fn propose(args: &[String], model: Arc<SpatialValueModel>) {
    assert_eq!(
        args.len(),
        3,
        "full_cheese --9l-propose <fresh9|cap9> <seed>"
    );
    let start = cpu_ticks();
    let task = args[1].as_str();
    let seed: u64 = args[2].parse().unwrap();
    let mut source = source(task, seed, model.clone());
    let mut base = FastAI::new(search_config(model.clone(), "screen"));
    let mut stronger = FastAI::new(search_config(model, "shared"));
    let mut fallback = None;
    let mut anchor = None;
    let (mut remaining, mut compared_roots) = (9, 0);
    let mut prefix = Vec::<Vec<String>>::new();
    for lock in 1..=LAST {
        let Some(snap) = source.st.snapshot() else {
            break;
        };
        let ctx = context(&source, remaining);
        let Some(usual) = base.search_with_ctx(&snap, ctx) else {
            break;
        };
        if lock >= FIRST && remaining >= 5 && usual.rating > KNOWN_FINISH {
            compared_roots += 1;
            let mut proposals = vec![Proposal::new("baseline", &usual)];
            let native = finite9_rank::shortlist(
                &mut base,
                &snap,
                remaining,
                &source.shapes,
                finite9_rank::duplicate_action(&usual),
                3,
            );
            if let Some(second) = native.iter().skip(1).find(|c| {
                !proposals[0]
                    .placement
                    .matching(c.action.best_place, &source.shapes)
            }) {
                proposals.push(Proposal::new("native", &second.action));
            }
            let mut disagreement = false;
            if let Some(other) = stronger.search_with_ctx(&snap, ctx) {
                disagreement = !proposals[0]
                    .placement
                    .matching(other.best_place, &source.shapes);
                if disagreement {
                    if let Some(same) = proposals
                        .iter_mut()
                        .skip(1)
                        .find(|p| p.placement.matching(other.best_place, &source.shapes))
                    {
                        same.roles.push("h10".into());
                    } else {
                        proposals.push(Proposal::new("h10", &other));
                    }
                }
            }
            if proposals.len() > 1 && (disagreement || fallback.is_none()) {
                let position = Anchor {
                    task: task.into(),
                    seed,
                    lock,
                    observation: observe(&source.st, &snap, &source.bag),
                    prefix_inputs: prefix.clone(),
                    proposals,
                };
                if disagreement {
                    anchor = Some(position);
                    break;
                }
                fallback = Some(position);
            }
        }
        let turn = act_with(
            &mut source.st,
            snap,
            &mut source.bag,
            &mut base,
            &source.shapes,
            remaining,
            false,
            |_, _, _| (Some(usual), None),
        );
        let Some(turn) = turn else { break };
        remaining -= turn.dug as u16;
        prefix.push(turn.inputs);
        if remaining < 5 {
            break;
        }
        let Some(snap) = source.st.snapshot() else {
            break;
        };
        source.bag.see(&snap, 1);
    }
    let row = Discovery {
        task: task.into(),
        seed,
        anchor: anchor.or(fallback),
        compared_roots,
        cpu_ticks: cpu_ticks() - start,
    };
    println!("{}", serde_json::to_string(&row).unwrap());
}

#[derive(Serialize)]
struct Label<'a> {
    roles: &'a [String],
    inputs: &'a [String],
    costs: Vec<usize>,
    rollouts: Vec<finite9_rank::Fork>,
}

#[derive(Serialize)]
struct Batch<'a> {
    task: &'a str,
    seed: u64,
    lock: usize,
    offset: usize,
    observation: Observation,
    roll_in: Vec<Turn>,
    prefix: Vec<Turn>,
    labels: Vec<Label<'a>>,
    cpu_ticks: u64,
}

pub(super) fn batch(args: &[String], model: Arc<SpatialValueModel>) {
    assert_eq!(
        args.len(),
        4,
        "full_cheese --9l-proposal-batch <frozen-anchor.json> <world-offset> <world-count>"
    );
    let start = cpu_ticks();
    let anchor: Anchor = serde_json::from_slice(&fs::read(&args[1]).unwrap()).unwrap();
    let offset: usize = args[2].parse().unwrap();
    let worlds: usize = args[3].parse().unwrap();
    assert!((1..=8).contains(&worlds) && offset <= 1024 && (FIRST..=LAST).contains(&anchor.lock));
    assert!(
        (2..=3).contains(&anchor.proposals.len()) && anchor.prefix_inputs.len() == anchor.lock - 1
    );
    let mut source = source(&anchor.task, anchor.seed, model.clone());
    let mut ai = FastAI::new(search_config(model.clone(), "screen"));
    let mut prefix = Vec::new();
    let mut remaining = 9;
    for expected in &anchor.prefix_inputs {
        let snap = source.st.snapshot().expect("prefix remains live");
        let turn = act(
            &mut source.st,
            snap,
            &mut source.bag,
            &mut ai,
            &source.shapes,
            remaining,
            false,
        )
        .expect("legal prefix");
        assert_eq!(turn.inputs, *expected);
        remaining -= turn.dug as u16;
        prefix.push(turn);
        source
            .bag
            .see(&source.st.snapshot().expect("live anchor"), 1);
    }
    let snap = source.st.snapshot().unwrap();
    let observation = observe(&source.st, &snap, &source.bag);
    assert!(observation == anchor.observation && remaining >= 5);
    let board = FastBoard::from_basic_matrix(&snap.matrix, remaining);
    let current = color_to_idx(snap.queue[0]) as u8;
    let hold = snap.hold.unwrap_or(snap.queue[1]);
    let mut legal = Vec::new();
    FastPlaceGen::new().generate_for_state(
        &source.shapes,
        &board,
        Some(current),
        Some(color_to_idx(hold) as u8),
        &mut legal,
    );
    let labels = anchor
        .proposals
        .iter()
        .map(|p| {
            assert!(legal
                .iter()
                .any(|&place| p.placement.matching(place, &source.shapes)));
            let action = p.placement.action(&mut ai, &snap, &source.shapes);
            assert_eq!(p.inputs, inputs(&action));
            let rollouts: Vec<_> = (offset + 1..=offset + worlds)
                .map(|i| {
                    let suffix = anchor.seed.wrapping_mul(0x94d049bb133111eb)
                        ^ (anchor.lock as u64).wrapping_mul(0xd1b54a32d192ed03)
                        ^ (i as u64).wrapping_mul(0xa24baed4963ee407);
                    finite9_rank::continuation(
                        &source,
                        remaining,
                        &action,
                        model.clone(),
                        Some(suffix),
                    )
                })
                .collect();
            Label {
                roles: &p.roles,
                inputs: &p.inputs,
                costs: rollouts.iter().map(finite9_rank::Fork::cost).collect(),
                rollouts,
            }
        })
        .collect();
    let row = Batch {
        task: &anchor.task,
        seed: anchor.seed,
        lock: anchor.lock,
        offset,
        observation,
        roll_in: source.roll_in,
        prefix,
        labels,
        cpu_ticks: cpu_ticks() - start,
    };
    println!("{}", serde_json::to_string(&row).unwrap());
}
