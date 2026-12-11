//! Whole-task counterfactual labels and a small portable root-ranking head.
use super::{act, act_with, cpu_ticks, entry, play, search_config, Entry, Spec, Turn};
use blockfish::ai::{
    fast::{color_to_idx, idx_to_color, FastBoard, FastPlace, FastShapeTable},
    spatial_val::{extract_spatial_features_ex, DENSE_DIM, SPARSE_DIM},
    BeamResult, FastAI, GameContext, Snapshot, SpatialValueModel,
};
use blockfish::{Color, Orientation, StackerExt};
use serde::{Deserialize, Serialize};
use std::{convert::TryFrom, fs, sync::Arc};

const DIM: usize = 24;
const MIN_GARBAGE: u16 = 5;
const KNOWN_FINISH: i64 = -29_000_000;
const SHORTLIST: usize = 3;
const LOCK_CAP: usize = 45;
const COLUMNS: [&str; DIM] = [
    "alternative_rank",
    "dug_here",
    "normal_lines_here",
    "used_hold",
    "stack_cells",
    "upper_cells",
    "cap_height",
    "over_two_squared",
    "covered_stack_holes",
    "above_stack_holes",
    "h1_blocks",
    "h1_height",
    "h1_narrow",
    "h2_blocks",
    "h2_extra_empty",
    "h3_blocks",
    "h4_blocks",
    "height_bump",
    "i_dependency",
    "o_spots",
    "clearable_skims",
    "h1_clean_fits",
    "distinct_deep_holes_below_cap",
    "next_piece_is_o",
];

#[derive(Deserialize)]
pub(super) struct Head {
    columns: Vec<String>,
    weights: [f64; DIM],
    intervention_margin: f64,
}

#[derive(Serialize)]
pub(super) struct DecisionLog {
    chosen_rank: usize,
    predicted_deltas: Vec<f64>,
}

struct Candidate {
    action: BeamResult,
    features: [f64; DIM],
}

fn feature_vector(
    snapshot: &Snapshot,
    board: FastBoard,
    fp: FastPlace,
    shapes: &FastShapeTable,
    rank: usize,
) -> [f64; DIM] {
    let mut after = board;
    let orient = &shapes.shapes[fp.color_idx as usize].orients[fp.tf.2 as usize];
    let (lines, dug, _) = after.place_and_sift(orient, fp.norm_i, fp.norm_j);
    let mut dense = [0.0; DENSE_DIM];
    let mut active = [0; SPARSE_DIM];
    let visible = after.garbage_rows as usize;
    extract_spatial_features_ex(
        &after,
        visible as u16,
        None,
        0,
        false,
        &mut active,
        &mut dense,
    );
    let mut cap_cols = 0u16;
    for &row in &after.data[visible..after.rows as usize] {
        cap_cols |= row & 0x3ff;
    }
    let mut deep_holes = 0u16;
    for &row in &after.data[..visible.saturating_sub(2)] {
        deep_holes |= !row & 0x3ff;
    }
    let consumed = 1 + usize::from(fp.did_hold && snapshot.hold.is_none());
    let next_is_o = snapshot
        .queue
        .get(consumed)
        .is_some_and(|piece| piece.as_char() == 'O');
    [
        rank as f64,
        f64::from(dug),
        f64::from(lines - dug),
        f64::from(fp.did_hold),
        f64::from(dense[3]),
        f64::from(dense[7]),
        f64::from(dense[18]),
        f64::from(dense[21]),
        f64::from(dense[23]),
        f64::from(dense[25]),
        f64::from(dense[28]),
        f64::from(dense[29]),
        f64::from(dense[32]),
        f64::from(dense[36]),
        f64::from(dense[38]),
        f64::from(dense[42]),
        f64::from(dense[44]),
        f64::from(dense[47]),
        f64::from(dense[51]),
        f64::from(dense[54]),
        f64::from(dense[61]),
        f64::from(dense[82]),
        f64::from((cap_cols & deep_holes).count_ones()),
        f64::from(next_is_o),
    ]
}

fn same_place(a: FastPlace, b: FastPlace) -> bool {
    (a.color_idx, a.norm_i, a.norm_j, a.tf.2, a.did_hold)
        == (b.color_idx, b.norm_i, b.norm_j, b.tf.2, b.did_hold)
}

fn shortlist(
    ai: &mut FastAI,
    snapshot: &Snapshot,
    g: u16,
    shapes: &FastShapeTable,
    base: BeamResult,
    limit: usize,
) -> Vec<Candidate> {
    let board = FastBoard::from_basic_matrix(&snapshot.matrix, g);
    let nodes = base.nodes_evaluated;
    let ref_place = base.best_place;
    let mut candidates = vec![Candidate {
        features: feature_vector(snapshot, board, ref_place, shapes, 0),
        action: base,
    }];
    let ranked = ai.last_top_candidates().to_vec();
    // Preserve each policy's ordinal shortlist. These diagnostics can include
    // scores from different stages, so their numerical gaps are not compared.
    for (color, i, j, rot, held, rating) in ranked {
        if candidates.len() == limit || rating <= KNOWN_FINISH {
            break;
        }
        let p = color_to_idx(Color::try_from(color).unwrap()) as u8;
        let o = &shapes.shapes[p as usize].orients[rot as usize];
        let fp = FastPlace {
            color_idx: p,
            tf: (
                i - o.offset.0,
                j - o.offset.1,
                Orientation::from_u8(rot).unwrap(),
            ),
            norm_i: i,
            norm_j: j,
            did_hold: held,
        };
        if same_place(fp, ref_place) {
            continue;
        }
        let Some(inputs) = ai.inputs_for_place(&snapshot.matrix, fp) else {
            continue;
        };
        candidates.push(Candidate {
            features: feature_vector(snapshot, board, fp, shapes, candidates.len()),
            action: BeamResult {
                best_place: fp,
                inputs,
                rating,
                nodes_evaluated: nodes,
            },
        });
    }
    candidates
}

impl Head {
    pub(super) fn choose(
        &self,
        ai: &mut FastAI,
        snapshot: &Snapshot,
        ctx: GameContext,
        shapes: &FastShapeTable,
    ) -> (Option<BeamResult>, Option<DecisionLog>) {
        let g = ctx.garbage_rows.expect("visible count");
        let Some(base) = ai.search_with_ctx(snapshot, ctx) else {
            return (None, None);
        };
        if g < MIN_GARBAGE
            || base.rating <= KNOWN_FINISH
            || (ai.beam_config.endgame_solver && ctx.remaining_garbage == Some(g))
        {
            return (Some(base), None);
        }

        let mut candidates = shortlist(ai, snapshot, g, shapes, base, SHORTLIST);
        let baseline = candidates[0].features;
        let deltas: Vec<f64> = candidates
            .iter()
            .map(|row| {
                row.features
                    .iter()
                    .zip(baseline)
                    .zip(self.weights)
                    .map(|((&feature, before), weight)| (feature - before) * weight)
                    .sum()
            })
            .collect();
        let mut chosen = 0;
        let mut best = -self.intervention_margin;
        for (i, &delta) in deltas.iter().enumerate().skip(1) {
            if delta < best {
                best = delta;
                chosen = i;
            }
        }
        (
            Some(candidates.swap_remove(chosen).action),
            Some(DecisionLog {
                chosen_rank: chosen,
                predicted_deltas: deltas,
            }),
        )
    }
}

fn spec<'a>(task: &'a str, seed: u64, profile: &'static str) -> Spec<'a> {
    assert!(matches!(task, "fresh9" | "cap9" | "100"));
    Spec {
        task,
        seed,
        debt: 0,
        profile,
        reveal: "atomic",
        variant: "base",
        gate: 1,
        scope: None,
        cap_override: None,
    }
}

#[derive(Serialize)]
struct Fork {
    suffix_seed: Option<u64>,
    turns: Vec<Turn>,
    finish: &'static str,
}

impl Fork {
    fn cost(&self) -> usize {
        if self.finish == "finished" {
            self.turns.len()
        } else {
            LOCK_CAP + 1
        }
    }
}

#[derive(Serialize)]
struct Label {
    features: [f64; DIM],
    forecast_rating: i64,
    inputs: Vec<String>,
    piece: char,
    costs: Vec<usize>,
    rollouts: Vec<Fork>,
}

#[derive(Serialize)]
struct Collection<'a> {
    task: &'a str,
    seed: u64,
    remaining: u16,
    columns: [&'static str; DIM],
    roll_in: Vec<Turn>,
    prefix: Vec<Turn>,
    observation: super::Observation,
    labels: Vec<Label>,
    cpu_ticks: u64,
}

fn duplicate_action(action: &BeamResult) -> BeamResult {
    BeamResult {
        best_place: action.best_place,
        inputs: action.inputs.clone(),
        rating: action.rating,
        nodes_evaluated: action.nodes_evaluated,
    }
}

fn continuation(
    source: &Entry,
    remain: u16,
    first: &BeamResult,
    model: Arc<SpatialValueModel>,
    suffix_seed: Option<u64>,
) -> Fork {
    let mut st = source.st.clone();
    let mut bag = source.bag.clone();
    let remainder: Vec<char> = (0..7)
        .filter(|i| bag.mask & (1 << i) != 0)
        .map(|i| idx_to_color(i).as_char())
        .collect();
    if let Some(seed) = suffix_seed {
        st.resample_unseen_piece_bag(&remainder, seed);
    }
    let mut ai = FastAI::new(search_config(model, "screen"));
    let mut turns = Vec::new();
    let mut remaining = remain;
    let finish = loop {
        if st.is_top_out() {
            break "top_out";
        }
        if remaining == 0 {
            break "finished";
        }
        if turns.len() == LOCK_CAP {
            break "piece_cap";
        }
        let snapshot = st.snapshot().expect("active in live game");
        if !turns.is_empty() {
            bag.see(&snapshot, 1);
        }
        let turn = if turns.is_empty() {
            act_with(
                &mut st,
                snapshot,
                &mut bag,
                &mut ai,
                &source.shapes,
                remaining,
                false,
                |_, _, _| (Some(duplicate_action(first)), None),
            )
        } else {
            act(
                &mut st,
                snapshot,
                &mut bag,
                &mut ai,
                &source.shapes,
                remaining,
                false,
            )
        };
        let Some(turn) = turn else { break "no_action" };
        remaining -= turn.dug as u16;
        turns.push(turn);
    };
    Fork {
        suffix_seed,
        turns,
        finish,
    }
}

pub(super) fn collect(args: &[String], model: Arc<SpatialValueModel>) {
    assert!(
        matches!(args.len(), 4 | 5),
        "full_cheese --rank-collect <fresh9|cap9> <seed> <suffix-count> [outside|first-actual]"
    );
    let mode = args.get(4).map_or("top", String::as_str);
    assert!(matches!(mode, "top" | "outside" | "first-actual"));
    let outside = mode == "outside";
    let cpu = cpu_ticks();
    let seed = args[2].parse::<u64>().unwrap();
    let task = &args[1];
    assert!(matches!(task.as_str(), "fresh9" | "cap9"));
    let worlds = args[3].parse::<usize>().unwrap();
    assert!((1..=4).contains(&worlds));
    assert!(mode != "first-actual" || worlds == 1);
    let mut source = entry(spec(task, seed, "screen"), model.clone());
    let mut prefix = Vec::new();
    let mut remaining = 9;
    let mut policy = FastAI::new(search_config(model.clone(), "screen"));
    let prefix_locks = if mode == "first-actual" {
        0
    } else {
        (seed >> 14) % 4
    };
    while prefix.len() < prefix_locks as usize {
        let snapshot = source.st.snapshot().expect("live prefix");
        source.bag.see(&snapshot, source.draws);
        let turn = act(
            &mut source.st,
            snapshot,
            &mut source.bag,
            &mut policy,
            &source.shapes,
            remaining,
            false,
        )
        .expect("legal prefix action");
        source.draws = 1;
        remaining -= turn.dug as u16;
        prefix.push(turn);
    }
    let snapshot = source.st.snapshot().expect("live collection state");
    source.bag.see(&snapshot, source.draws);
    let g = source.st.garbage_rows() as u16;
    let ctx = GameContext {
        garbage_rows: Some(g),
        remaining_garbage: Some(remaining),
        next_bag_mask: Some(source.bag.mask),
    };
    let base = policy
        .search_with_ctx(&snapshot, ctx)
        .expect("baseline action");
    let candidates = if g >= MIN_GARBAGE && base.rating > KNOWN_FINISH {
        let limit = if outside { 7 } else { SHORTLIST };
        let ranked = shortlist(&mut policy, &snapshot, g, &source.shapes, base, limit);
        if outside {
            ranked
                .into_iter()
                .enumerate()
                .filter_map(|(rank, candidate)| matches!(rank, 0 | 3 | 6).then_some(candidate))
                .collect()
        } else {
            ranked
        }
    } else {
        Vec::new()
    };
    let mut labels = Vec::new();
    if candidates.len() >= 2 {
        let suffixes: Vec<_> = (1..=worlds)
            .map(|i| {
                (mode != "first-actual").then(|| {
                    seed.wrapping_mul(0x9e3779b97f4a7c15)
                        ^ (i as u64).wrapping_mul(0xbf58476d1ce4e5b9)
                })
            })
            .collect();
        for candidate in candidates {
            let rollouts: Vec<_> = suffixes
                .iter()
                .map(|&suffix| {
                    continuation(&source, remaining, &candidate.action, model.clone(), suffix)
                })
                .collect();
            labels.push(Label {
                features: candidate.features,
                forecast_rating: candidate.action.rating,
                inputs: candidate
                    .action
                    .inputs
                    .iter()
                    .map(|input| format!("{:?}", input))
                    .collect(),
                piece: idx_to_color(candidate.action.best_place.color_idx as usize).as_char(),
                costs: rollouts.iter().map(Fork::cost).collect(),
                rollouts,
            });
        }
    }
    let data = Collection {
        task,
        seed,
        remaining,
        columns: COLUMNS,
        observation: super::observe(&source.st, &snapshot, &source.bag),
        roll_in: source.roll_in,
        prefix,
        labels,
        cpu_ticks: cpu_ticks() - cpu,
    };
    println!("{}", serde_json::to_string(&data).unwrap());
}

pub(super) fn play_ranked(args: &[String], model: Arc<SpatialValueModel>) {
    assert_eq!(
        args.len(),
        5,
        "full_cheese --rank-play <fresh9|cap9|100> <seed> <screen|shared|formal> <base|head-path>"
    );
    let profile = match args[3].as_str() {
        "screen" => "screen",
        "shared" => "shared",
        "formal" => "formal",
        _ => panic!("unknown profile"),
    };
    let case = spec(&args[1], args[2].parse().unwrap(), profile);
    let head = if args[4] == "base" {
        None
    } else {
        let head: Head = serde_json::from_slice(&fs::read(&args[4]).unwrap()).unwrap();
        assert_eq!(head.columns, COLUMNS);
        assert!(head.intervention_margin.is_finite() && head.intervention_margin >= 0.0);
        assert!(head.weights.iter().all(|x| x.is_finite()));
        Some(head)
    };
    let game = play(case, model, head.as_ref().map(|h| (args[4].as_str(), h)));
    println!("{}", serde_json::to_string(&game).unwrap());
}
