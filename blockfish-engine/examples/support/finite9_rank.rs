//! Whole-task counterfactual labels and a small portable root-ranking head.
use super::{act, act_with, cpu_ticks, entry, play, search_config, Entry, Spec, Turn};
use blockfish::ai::{
    fast::{color_to_idx, idx_to_color, FastBoard, FastPlace, FastPlaceGen, FastShapeTable},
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
const FUTURE_COLUMNS: [&str; 4] = [
    "next_dig_max",
    "next_hold_dig_max",
    "next_dig_ways",
    "next_hold_dig_ways",
];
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
    imitation_gap: Option<f64>,
    weights: [f64; DIM],
    intervention_margin: f64,
    future_columns: Option<Vec<String>>,
    future_weights: Option<[f64; 4]>,
    lock_window: Option<[usize; 2]>,
    pub(super) max_switches: Option<usize>,
    close_race: Option<CloseRace>,
    world_weights: Option<[f64; 6]>,
}

// Ratings may originate in different search stages. This is an empirical
// feature of the existing ordering, not an estimated number of locks.
#[derive(Deserialize)]
struct CloseRace {
    exclusive_limit: i64,
    intercept: f64,
    slope: f64,
}

impl CloseRace {
    fn score(&self, gap: i64, geometry: f64) -> f64 {
        if (1..self.exclusive_limit).contains(&gap) {
            geometry + self.intercept + self.slope * gap as f64
        } else {
            // Zero leaves the original action ahead under a strict margin.
            0.0
        }
    }
}

#[derive(Serialize)]
pub(super) struct DecisionLog {
    pub(super) chosen_rank: usize,
    predicted_deltas: Vec<f64>,
    #[serde(skip_serializing_if = "Option::is_none")]
    rating_gaps: Option<Vec<i64>>,
    #[serde(skip_serializing_if = "Option::is_none")]
    world_inputs: Option<Vec<Option<[f64; 6]>>>,
}

pub(super) struct Candidate {
    pub(super) action: BeamResult,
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

fn next_dig_features(
    snapshot: &Snapshot,
    mut board: FastBoard,
    place: FastPlace,
    shapes: &FastShapeTable,
) -> [f64; 4] {
    let orientation = |p: FastPlace| &shapes.shapes[p.color_idx as usize].orients[p.tf.2 as usize];
    board.place_and_sift(orientation(place), place.norm_i, place.norm_j);
    let cursor = 1 + usize::from(place.did_hold && snapshot.hold.is_none());
    let Some(&current) = snapshot.queue.get(cursor) else {
        return [0.0; 4];
    };
    let held = if place.did_hold {
        snapshot.queue.first().copied()
    } else {
        snapshot.hold
    };
    let alternative = held.or_else(|| snapshot.queue.get(cursor + 1).copied());
    let current = color_to_idx(current) as u8;
    let alternative = alternative.map(|p| color_to_idx(p) as u8);
    let mut choices = Vec::new();
    FastPlaceGen::new().generate_for_state(
        shapes,
        &board,
        Some(current),
        alternative,
        &mut choices,
    );
    let mut largest = [0u8; 2];
    let mut ways = [0u8; 2];
    for p in choices {
        let mut after = board;
        let (_, dug, _) = after.place_and_sift(orientation(p), p.norm_i, p.norm_j);
        if after.rows >= 20 {
            continue;
        }
        let held = usize::from(p.did_hold);
        largest[held] = largest[held].max(dug);
        ways[held] = (ways[held] + u8::from(dug > 0)).min(8);
    }
    if alternative == Some(current) {
        largest[1] = largest[0];
        ways[1] = ways[0];
    }
    [
        largest[0] as f64,
        largest[1] as f64,
        ways[0] as f64,
        ways[1] as f64,
    ]
}

/// All inputs are computed before the move, including before an empty Hold reveal.
#[derive(Serialize)]
pub(super) struct Placement {
    columns: Vec<&'static str>,
    diff: Vec<f64>,
    prediction: Option<f64>,
    pub(super) take: bool,
}

pub(super) fn placement(
    snapshot: &Snapshot,
    g: u16,
    shapes: &FastShapeTable,
    base: FastPlace,
    alt: FastPlace,
    weights: Option<&[f64; 28]>,
) -> Placement {
    assert_eq!((base.color_idx, base.did_hold), (alt.color_idx, alt.did_hold));
    let board = FastBoard::from_basic_matrix(&snapshot.matrix, g);
    let features = |p| {
        let mut x = feature_vector(snapshot, board, p, shapes, 0).to_vec();
        x.extend(next_dig_features(snapshot, board, p, shapes));
        x
    };
    let diff: Vec<_> = features(alt)
        .into_iter()
        .zip(features(base))
        .map(|(a, b)| a - b)
        .collect();
    let prediction = weights.map(|w| placement_cost(w, &diff));
    Placement {
        columns: [COLUMNS.as_slice(), FUTURE_COLUMNS.as_slice()].concat(),
        diff,
        prediction,
        take: prediction.is_none_or(|p| p < 0.0),
    }
}

fn placement_cost(weights: &[f64; DIM + 4], diff: &[f64]) -> f64 {
    assert_eq!(diff.len(), weights.len());
    weights.iter().zip(diff).map(|(a, b)| a * b).sum()
}

#[test]
fn placement_cost_preserves_sign_and_ties() {
    let mut weights = [0.0; DIM + 4];
    weights[DIM] = -0.5;
    let mut diff = [0.0; DIM + 4];
    assert_eq!(placement_cost(&weights, &diff), 0.0);
    diff[DIM] = 2.0;
    assert_eq!(placement_cost(&weights, &diff), -1.0);
    assert_eq!(placement_cost(&weights, &diff.map(|x| -x)), 1.0);
}

fn same_place(a: FastPlace, b: FastPlace) -> bool {
    (a.color_idx, a.norm_i, a.norm_j, a.tf.2, a.did_hold)
        == (b.color_idx, b.norm_i, b.norm_j, b.tf.2, b.did_hold)
}

pub(super) fn shortlist(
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

fn projected_column_obstructions(board: &FastBoard) -> u32 {
    let g = board.garbage_rows as usize;
    board.data[..g]
        .iter()
        .rev()
        .enumerate()
        .map(|(depth, row)| {
            let hole = !row & 0x3ff;
            let blockers = board.data[g..board.rows as usize]
                .iter()
                .filter(|&&stack_row| stack_row & hole != 0)
                .count() as u32;
            blockers * (9 - depth as u32)
        })
        .sum()
}

fn diverse_proposals(
    ai: &mut FastAI,
    snapshot: &Snapshot,
    ctx: GameContext,
    shapes: &FastShapeTable,
    ranked: &[Candidate],
) -> Vec<(&'static str, Candidate)> {
    let g = ctx.garbage_rows.unwrap();
    let board = FastBoard::from_basic_matrix(&snapshot.matrix, g);
    let current = color_to_idx(snapshot.queue[0]) as u8;
    let held = snapshot.hold.map(|piece| color_to_idx(piece) as u8);
    let hold_piece = held.unwrap_or_else(|| color_to_idx(snapshot.queue[1]) as u8);
    let mut places = Vec::new();
    FastPlaceGen::new().generate_for_state(
        shapes,
        &board,
        Some(current),
        Some(hold_piece),
        &mut places,
    );
    let model = ai.beam_config.spatial_model.as_ref().unwrap();
    let orientation =
        |fp: FastPlace| &shapes.shapes[fp.color_idx as usize].orients[fp.tf.2 as usize];
    let mut proposals = Vec::new();
    for fp in places {
        let orient = orientation(fp);
        if ranked.iter().any(|alt| {
            let other = alt.action.best_place;
            (
                other.color_idx,
                other.did_hold,
                other.norm_i,
                other.norm_j,
                orientation(other).local_mat_idx,
            ) == (
                fp.color_idx,
                fp.did_hold,
                fp.norm_i,
                fp.norm_j,
                orient.local_mat_idx,
            )
        }) {
            continue;
        }
        let mut after = board;
        after.place_and_sift(orient, fp.norm_i, fp.norm_j);
        let next_held = if fp.did_hold { Some(current) } else { held };
        let cursor = 1 + usize::from(fp.did_hold && held.is_none());
        let next_hand =
            next_held.or_else(|| snapshot.queue.get(cursor).map(|&p| color_to_idx(p) as u8));
        let mask = snapshot.queue[cursor + usize::from(next_held.is_none())..]
            .iter()
            .take(3)
            .fold(0, |mask, &piece| mask | (1u8 << color_to_idx(piece)));
        let score =
            model.evaluate_board_with_bag(&after, after.garbage_rows as u16, next_hand, mask);
        if score < 5_000_000 {
            proposals.push((fp, score, projected_column_obstructions(&after)));
        }
    }
    proposals.sort_by_key(|&(_, score, _)| score);
    let baseline_hold = ranked[0].action.best_place.did_hold;
    let opposite: Vec<_> = proposals
        .iter()
        .filter(|&&(fp, _, _)| fp.did_hold != baseline_hold)
        .collect();
    let mut routes: Vec<_> = proposals
        .iter()
        .filter(|&&(fp, _, _)| fp.did_hold == baseline_hold)
        .take(12)
        .collect();
    routes.sort_by_key(|&&(_, score, obstruction)| (obstruction, score));
    let mut result = Vec::new();
    for (name, candidates) in [("opposite_hold", opposite), ("open_columns", routes)] {
        if let Some((fp, score, inputs)) = candidates.into_iter().find_map(|&(fp, score, _)| {
            ai.inputs_for_place(&snapshot.matrix, fp)
                .map(|inputs| (fp, score, inputs))
        }) {
            result.push((
                name,
                Candidate {
                    features: feature_vector(
                        snapshot,
                        board,
                        fp,
                        shapes,
                        ranked.len() + result.len(),
                    ),
                    action: BeamResult {
                        best_place: fp,
                        inputs,
                        rating: score,
                        nodes_evaluated: ranked[0].action.nodes_evaluated,
                    },
                },
            ));
        }
    }
    result
}

impl Head {
    pub(super) fn applies_at(&self, lock: usize) -> bool {
        self.lock_window
            .is_none_or(|[first, last]| (first..=last).contains(&lock))
    }

    pub(super) fn choose(
        &self,
        ai: &mut FastAI,
        snapshot: &Snapshot,
        ctx: GameContext,
        shapes: &FastShapeTable,
    ) -> (Option<BeamResult>, Option<DecisionLog>) {
        let g = ctx.garbage_rows.expect("visible count");
        #[cfg(feature = "research-profile")]
        let (result, trace) = if self.world_weights.is_some() {
            blockfish::ai::search_profile::trace_roots(|| ai.search_with_ctx(snapshot, ctx))
        } else {
            (ai.search_with_ctx(snapshot, ctx), Default::default())
        };
        #[cfg(not(feature = "research-profile"))]
        let result = ai.search_with_ctx(snapshot, ctx);
        let Some(base) = result else {
            return (None, None);
        };
        if (g < MIN_GARBAGE && self.imitation_gap.is_none())
            || base.rating <= KNOWN_FINISH
            || (ai.beam_config.endgame_solver && ctx.remaining_garbage == Some(g))
        {
            return (Some(base), None);
        }

        let mut candidates = shortlist(ai, snapshot, g, shapes, base, SHORTLIST);
        let baseline = candidates[0].features;
        let future = self.future_weights.map(|weights| {
            let board = FastBoard::from_basic_matrix(&snapshot.matrix, g);
            let first = next_dig_features(snapshot, board, candidates[0].action.best_place, shapes);
            (weights, first, board)
        });
        let rating_gaps = (self.close_race.is_some() || self.imitation_gap.is_some()).then(|| {
            let best = candidates[0].action.rating;
            candidates
                .iter()
                .map(|c| c.action.rating - best)
                .collect::<Vec<_>>()
        });
        #[cfg(feature = "research-profile")]
        let world_inputs = self.world_weights.map(|_| {
            candidates
                .iter()
                .map(|other| {
                    let (u, x) = sampled_costs(&trace, &candidates[0])?;
                    let (v, y) = sampled_costs(&trace, other)?;
                    world_features(
                        other.action.rating - candidates[0].action.rating,
                        u,
                        v,
                        x,
                        y,
                    )
                })
                .collect::<Vec<_>>()
        });
        #[cfg(not(feature = "research-profile"))]
        let world_inputs: Option<Vec<Option<[f64; 6]>>> = None;
        let deltas: Vec<f64> = candidates
            .iter()
            .enumerate()
            .map(|(i, row)| {
                if let (Some(w), Some(values)) = (self.world_weights, &world_inputs) {
                    return values[i].map_or(0., |x| x.iter().zip(w).map(|(a, b)| a * b).sum());
                }
                let base_delta: f64 = row
                    .features
                    .iter()
                    .zip(baseline)
                    .zip(self.weights)
                    .map(|((&feature, before), weight)| (feature - before) * weight)
                    .sum();
                if let Some(scale) = self.imitation_gap {
                    let gap = row.action.rating - candidates[0].action.rating;
                    return base_delta + scale * gap.max(0) as f64;
                }
                if let (Some(rule), Some(gaps)) = (&self.close_race, &rating_gaps) {
                    return rule.score(gaps[i], base_delta);
                }
                if let Some((weights, before, board)) = future.filter(|_| i > 0) {
                    let after = next_dig_features(snapshot, board, row.action.best_place, shapes);
                    base_delta
                        + after
                            .iter()
                            .copied()
                            .zip(before)
                            .zip(weights)
                            .map(|((feature, base), weight)| (feature - base) * weight)
                            .sum::<f64>()
                } else {
                    base_delta
                }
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
                rating_gaps,
                world_inputs,
            }),
        )
    }
}

pub(super) fn spec<'a>(task: &'a str, seed: u64, profile: &'static str) -> Spec<'a> {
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
pub(super) struct Fork {
    #[serde(skip_serializing_if = "Vec::is_empty")]
    cache_hits: Vec<usize>,
    suffix_seed: Option<u64>,
    turns: Vec<Turn>,
    finish: &'static str,
}

impl Fork {
    pub(super) fn cost(&self) -> usize {
        if self.finish == "finished" {
            self.turns.len()
        } else {
            LOCK_CAP + 1
        }
    }
}

#[derive(Serialize)]
struct Label {
    #[serde(skip_serializing_if = "Option::is_none")]
    proposal: Option<&'static str>,
    features: [f64; DIM],
    #[serde(skip_serializing_if = "Option::is_none")]
    future_features: Option<[f64; 4]>,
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

#[derive(Serialize)]
struct ContextLabels<'a> {
    lock: usize,
    origin_suffix: Option<u64>,
    #[serde(skip_serializing_if = "Option::is_none")]
    validation_rank: Option<usize>,
    #[serde(skip_serializing_if = "Option::is_none")]
    world_offset: Option<usize>,
    future_columns: [&'static str; 4],
    #[serde(flatten)]
    data: Collection<'a>,
}

pub(super) fn duplicate_action(action: &BeamResult) -> BeamResult {
    BeamResult {
        best_place: action.best_place,
        inputs: action.inputs.clone(),
        rating: action.rating,
        nodes_evaluated: action.nodes_evaluated,
    }
}

pub(super) fn sampled_stacker(source: &Entry, suffix_seed: Option<u64>) -> block_stacker::Stacker {
    let mut st = source.st.clone();
    let remainder: Vec<char> = (0..7)
        .filter(|i| source.bag.mask & (1 << i) != 0)
        .map(|i| idx_to_color(i).as_char())
        .collect();
    if let Some(seed) = suffix_seed {
        st.resample_unseen_piece_bag(&remainder, seed);
    }
    st
}

pub(super) fn continuation(
    source: &Entry,
    remain: u16,
    first: &BeamResult,
    model: Arc<SpatialValueModel>,
    suffix_seed: Option<u64>,
) -> Fork {
    simulate(source, remain, first, model, suffix_seed, None)
}

// Local to one root, one frozen model and the screen profile. Cache the
// chosen action only. Each simulated bag continues independently after it.
type ActionCache = std::collections::HashMap<(super::Observation, u16), BeamResult>;

fn simulate(
    source: &Entry,
    remain: u16,
    first: &BeamResult,
    model: Arc<SpatialValueModel>,
    suffix_seed: Option<u64>,
    mut cache: Option<&mut ActionCache>,
) -> Fork {
    let mut cache_hits = Vec::new();
    let mut st = sampled_stacker(source, suffix_seed);
    let mut bag = source.bag.clone();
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
        } else if let Some(table) = cache.as_deref_mut() {
            let key = (super::observe(&st, &snapshot, &bag), remaining);
            act_with(
                &mut st,
                snapshot,
                &mut bag,
                &mut ai,
                &source.shapes,
                remaining,
                false,
                |ai, snap, ctx| {
                    if let Some(hit) = table.get(&key) {
                        cache_hits.push(turns.len());
                        let mut action = duplicate_action(hit);
                        action.nodes_evaluated = 0;
                        return (Some(action), None);
                    }
                    let result = ai.search_with_ctx(snap, ctx);
                    if let Some(action) = &result {
                        table.insert(key, duplicate_action(action));
                    }
                    (result, None)
                },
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
        cache_hits,
        suffix_seed,
        turns,
        finish,
    }
}

pub(super) fn collect(args: &[String], model: Arc<SpatialValueModel>) {
    assert!(
        matches!(args.len(), 4 | 5),
        "full_cheese --rank-collect <fresh9|cap9> <seed> <suffix-count> [outside|first-actual|diverse|confirm-hold|repeat-top|blind-first|merge-first|prune-first]"
    );
    let mode = args.get(4).map_or("top", String::as_str);
    assert!(matches!(
        mode,
        "top"
            | "outside"
            | "first-actual"
            | "diverse"
            | "confirm-hold"
            | "repeat-top"
            | "blind-first"
            | "merge-first"
            | "prune-first"
    ));
    let outside = mode == "outside";
    let confirm_hold = mode == "confirm-hold";
    let diverse = mode == "diverse" || confirm_hold;
    let cpu = cpu_ticks();
    let seed = args[2].parse::<u64>().unwrap();
    let task = &args[1];
    assert!(matches!(task.as_str(), "fresh9" | "cap9"));
    let worlds = args[3].parse::<usize>().unwrap();
    let max_worlds = match mode {
        "merge-first" => 8,
        "confirm-hold" | "repeat-top" => 8,
        "diverse" => 6,
        _ => 4,
    };
    assert!((1..=max_worlds).contains(&worlds));
    assert!(mode != "first-actual" || worlds == 1);
    let mut source = entry(spec(task, seed, "screen"), model.clone());
    let mut prefix = Vec::new();
    let mut remaining = 9;
    let mut policy = FastAI::new(search_config(model.clone(), "screen"));
    let prefix_locks = if diverse
        || matches!(
            mode,
            "first-actual" | "blind-first" | "merge-first" | "prune-first"
        ) {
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
    let ranked = if g >= MIN_GARBAGE && base.rating > KNOWN_FINISH {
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
    let additions = if diverse && !ranked.is_empty() {
        diverse_proposals(&mut policy, &snapshot, ctx, &source.shapes, &ranked)
    } else {
        Vec::new()
    };
    let overlap = if mode == "prune-first" {
        intersections(&snapshot, g, &source.shapes, &ranked)
    } else {
        Vec::new()
    };
    let candidates: Vec<_> = ranked
        .into_iter()
        .enumerate()
        .filter(|(rank, _)| *rank == 0 || !overlap.iter().any(|layer| layer[*rank] > 0))
        .map(|(rank, candidate)| (diverse.then(|| ["base", "rank2", "rank3"][rank]), candidate))
        .chain(
            additions
                .into_iter()
                .map(|(name, candidate)| (Some(name), candidate)),
        )
        .filter(|(name, _)| !confirm_hold || matches!(name, Some("base" | "opposite_hold")))
        .collect();
    let mut labels = Vec::new();
    if candidates.len() >= 2 {
        // The confirmation reuses the position and proposals, with disjoint suffixes.
        let offset = match mode {
            "confirm-hold" => 6,
            "repeat-top" => 4,
            _ => 0,
        };
        // The prospective controller never seeds sampling from the environment.
        // Use a fixed salt and the six already visible pieces only.
        let sample_key = if matches!(mode, "blind-first" | "merge-first" | "prune-first") {
            snapshot
                .queue
                .iter()
                .take(6)
                .fold(0x7d50d9ea1764c803_u64, |k, &p| {
                    k.wrapping_mul(7).wrapping_add(color_to_idx(p) as u64)
                })
        } else {
            seed
        };
        let suffixes: Vec<_> = (1 + offset..=worlds + offset)
            .map(|i| {
                (mode != "first-actual").then(|| {
                    sample_key.wrapping_mul(0x9e3779b97f4a7c15)
                        ^ (i as u64).wrapping_mul(0xbf58476d1ce4e5b9)
                })
            })
            .collect();
        let mut cache = matches!(mode, "merge-first" | "prune-first").then(ActionCache::new);
        for (proposal, candidate) in candidates {
            let rollouts: Vec<_> = suffixes
                .iter()
                .map(|&suffix| {
                    simulate(
                        &source,
                        remaining,
                        &candidate.action,
                        model.clone(),
                        suffix,
                        cache.as_mut(),
                    )
                })
                .collect();
            labels.push(Label {
                proposal,
                features: candidate.features,
                future_features: None,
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
        if let Some(scale) = head.imitation_gap {
            assert!(scale.is_finite() && scale > 0. && head.weights[0] == 0.);
            assert!(
                head.world_weights.is_none()
                    && head.close_race.is_none()
                    && head.future_weights.is_none()
            );
        }
        if let Some(w) = head.world_weights {
            assert!(cfg!(feature = "research-profile") && profile == "screen");
            assert!(head.close_race.is_none() && head.future_weights.is_none());
            assert!(w.iter().all(|x| x.is_finite()));
        }
        if let Some(rule) = &head.close_race {
            assert!(head.future_weights.is_none() && rule.exclusive_limit > 1);
            assert!(rule.intercept.is_finite() && rule.slope.is_finite());
        }
        if let Some(weights) = head.future_weights {
            assert!(weights.iter().all(|x| x.is_finite()));
            assert!(head
                .future_columns
                .as_ref()
                .unwrap()
                .iter()
                .map(String::as_str)
                .eq(FUTURE_COLUMNS));
        } else {
            assert!(head.future_columns.is_none());
        }
        if let Some([first, last]) = head.lock_window {
            assert!((1..=last).contains(&first));
        }
        Some(head)
    };
    let game = play(case, model, head.as_ref().map(|h| (args[4].as_str(), h)));
    println!("{}", serde_json::to_string(&game).unwrap());
}

pub(super) fn label_context(args: &[String], model: Arc<SpatialValueModel>) {
    assert!(
        matches!(args.len(), 6 | 8),
        "full_cheese --9l-label-context <fresh9|cap9> <seed> <origin-suffix|actual> <lock> <worlds> [validation-rank world-offset]"
    );
    let start = cpu_ticks();
    let (task, seed) = (args[1].as_str(), args[2].parse::<u64>().unwrap());
    let origin_suffix = (args[3] != "actual").then(|| args[3].parse::<u64>().unwrap());
    let lock: usize = args[4].parse().unwrap();
    let worlds: usize = args[5].parse().unwrap();
    // --9l-route-pair task seed actual lock worlds model-file offset
    // Recreate both proposals from the same legal observation. Only the
    // environment receives a new suffix, after the two actions are fixed.
    let route = args[0] == "--9l-route-pair";
    let validation = args.get(6).map(|rank| {
        let rank = if route {
            0
        } else {
            rank.parse::<usize>().unwrap()
        };
        let offset = args[7].parse::<usize>().unwrap();
        assert!(route || (1..SHORTLIST).contains(&rank));
        assert!((64..=10_000).contains(&offset));
        (rank, offset)
    });
    assert!(matches!(task, "fresh9" | "cap9"));
    if route {
        assert!(origin_suffix.is_none() && validation.is_some() && (1..=10).contains(&lock));
    } else {
        assert!((1..=6).contains(&lock));
    }
    assert!(if validation.is_some() {
        (1..=8).contains(&worlds)
    } else if origin_suffix.is_some() {
        (3..=4).contains(&worlds)
    } else {
        worlds == 1
    });
    let mut source = entry(spec(task, seed, "screen"), model.clone());
    source.bag.see(&source.st.snapshot().unwrap(), source.draws);
    source.st = sampled_stacker(&source, origin_suffix);
    let mut ai = FastAI::new(search_config(model.clone(), "screen"));
    let mut prefix = Vec::new();
    let mut remaining = 9;
    for _ in 1..lock {
        let snapshot = source.st.snapshot().expect("baseline prefix");
        let turn = act(
            &mut source.st,
            snapshot,
            &mut source.bag,
            &mut ai,
            &source.shapes,
            remaining,
            false,
        )
        .expect("legal baseline prefix");
        remaining -= turn.dug as u16;
        prefix.push(turn);
        source
            .bag
            .see(&source.st.snapshot().expect("live context"), 1);
    }
    let observation = source.st.snapshot().expect("live context");
    let ctx = GameContext {
        garbage_rows: Some(remaining),
        remaining_garbage: Some(remaining),
        next_bag_mask: Some(source.bag.mask),
    };
    let base = ai.search_with_ctx(&observation, ctx).unwrap();
    let mut labels = Vec::new();
    if remaining >= MIN_GARBAGE && base.rating > KNOWN_FINISH {
        let offset = validation.map_or(0, |(_, offset)| offset);
        let future_seeds: Vec<_> = (offset + 1..=offset + worlds)
            .map(|i| {
                origin_suffix
                    // With an actual prefix, a validation rank requests new
                    // suffixes only after the observed decision point.
                    .or(validation.is_some().then_some(0xabbacafe97201354))
                    .map(|origin| {
                        origin.rotate_left(19)
                            ^ seed.rotate_right(9)
                            ^ (lock as u64).wrapping_mul(0x9e3779b97f4a7c15)
                            ^ (i as u64).wrapping_mul(0xa24baed4963ee407)
                    })
            })
            .collect();
        let mut ranked = shortlist(
            &mut ai,
            &observation,
            remaining,
            &source.shapes,
            base,
            SHORTLIST,
        );
        if route {
            let other = Arc::new(SpatialValueModel::load_from_file(&args[6]).unwrap());
            let mut challenger = FastAI::new(search_config(other, "screen"));
            let action = challenger.search_with_ctx(&observation, ctx).unwrap();
            let place = action.best_place;
            let rank = ranked
                .iter()
                .position(|c| same_place(c.action.best_place, place))
                .unwrap_or(SHORTLIST);
            let board = FastBoard::from_basic_matrix(&observation.matrix, remaining);
            ranked.truncate(1);
            ranked.push(Candidate {
                features: feature_vector(&observation, board, place, &source.shapes, rank),
                action,
            });
        } else if let Some((rank, _)) = validation {
            let alternate = ranked.remove(rank);
            ranked.truncate(1);
            ranked.push(alternate);
        }
        let board = FastBoard::from_basic_matrix(&observation.matrix, remaining);
        if ranked.len() >= 2 {
            for candidate in ranked {
                let rollouts: Vec<_> = future_seeds
                    .iter()
                    .map(|&suffix| {
                        continuation(&source, remaining, &candidate.action, model.clone(), suffix)
                    })
                    .collect();
                let place = candidate.action.best_place;
                labels.push(Label {
                    proposal: None,
                    features: candidate.features,
                    future_features: Some(next_dig_features(
                        &observation,
                        board,
                        place,
                        &source.shapes,
                    )),
                    forecast_rating: candidate.action.rating,
                    inputs: candidate
                        .action
                        .inputs
                        .iter()
                        .map(|input| format!("{:?}", input))
                        .collect(),
                    piece: idx_to_color(place.color_idx as usize).as_char(),
                    costs: rollouts.iter().map(Fork::cost).collect(),
                    rollouts,
                });
            }
        }
    }
    let row = ContextLabels {
        lock,
        origin_suffix,
        validation_rank: validation.filter(|_| !route).map(|(rank, _)| rank),
        world_offset: validation.map(|(_, offset)| offset),
        future_columns: FUTURE_COLUMNS,
        data: Collection {
            task,
            seed,
            remaining,
            columns: COLUMNS,
            observation: super::observe(&source.st, &observation, &source.bag),
            roll_in: source.roll_in,
            prefix,
            labels,
            cpu_ticks: cpu_ticks() - start,
        },
    };
    println!("{}", serde_json::to_string(&row).unwrap());
}

#[cfg(test)]
#[test]
fn close_race_excludes_ties_and_out_of_band_scores() {
    let rule = CloseRace {
        exclusive_limit: 100,
        intercept: 0.25,
        slope: 0.5,
    };
    for gap in [-1, 0, 100, 300] {
        assert_eq!(rule.score(gap, -500.0), 0.0);
    }
    assert_eq!(rule.score(1, -1.0), -0.25);
    assert_eq!(rule.score(99, -1.0), 48.75);
}

#[cfg(feature = "research-profile")]
fn sampled_costs<'a>(
    trace: &'a blockfish::ai::search_profile::RootTrace,
    candidate: &Candidate,
) -> Option<(i64, &'a [i64])> {
    trace
        .world_scores
        .iter()
        .find(|(p, _, _)| same_place(*p, candidate.action.best_place))
        .map(|(_, prior, scores)| (*prior, scores.as_slice()))
}

#[cfg(feature = "research-profile")]
pub(super) fn probe_worlds(
    ai: &mut FastAI,
    snap: &Snapshot,
    ctx: GameContext,
    shapes: &FastShapeTable,
    id: &str,
) {
    let (base, trace) =
        blockfish::ai::search_profile::trace_roots(|| ai.search_with_ctx(snap, ctx));
    let candidates = shortlist(
        ai,
        snap,
        ctx.garbage_rows.unwrap(),
        shapes,
        base.unwrap(),
        SHORTLIST,
    );
    let rows: Vec<_> = candidates
        .iter()
        .map(|c| {
            let inputs: Vec<_> = c.action.inputs.iter().map(|i| format!("{:?}", i)).collect();
            serde_json::json!({
                "rating": c.action.rating,
                "inputs": inputs,
                "sampled": sampled_costs(&trace,c),
            })
        })
        .collect();
    let start = blockfish::ai::search_profile::cpu_ns();
    let mut frontier = Vec::new();
    let overlap = visible_layers(
        snap,
        ctx.garbage_rows.unwrap(),
        shapes,
        &candidates,
        Some(&mut frontier),
    );
    let ns = blockfish::ai::search_profile::cpu_ns() - start;
    println!(
        "{}",
        serde_json::json!({"id":id,"candidates":rows,"overlap":overlap,"frontier":frontier,"frontier_and_overlap_cpu_ns":ns})
    );
}

// Preserve common world order until the paired differences have been formed.
// Exclude sentinel costs for solved / unreachable leaves from regression.
#[cfg(feature = "research-profile")]
fn world_features(gap: i64, u: i64, v: i64, x: &[i64], y: &[i64]) -> Option<[f64; 6]> {
    if x.len() != 4
        || y.len() != 4
        || x.iter()
            .chain(y)
            .chain([&u, &v])
            .any(|n| n.unsigned_abs() >= 100_000)
    {
        return None;
    }
    let mut d = [0_i64; 4];
    for i in 0..4 {
        d[i] = y[i] - x[i];
    }
    d.sort_unstable();
    Some([
        gap as f64 / 100.,
        (v - u) as f64 / 100.,
        d.iter().sum::<i64>() as f64 / 400.,
        (d[1] + d[2]) as f64 / 200.,
        d.iter().map(|z| z.signum()).sum::<i64>() as f64 / 4.,
        (y.iter().max()? - x.iter().max()?) as f64 / 100.,
    ])
}

#[cfg(all(test, feature = "research-profile"))]
#[test]
fn paired_features_preserve_order_and_reverse() {
    let x = [100, 200, 300, 400];
    let y = [210, 110, 330, 400];
    let a = world_features(32, 50, 80, &x, &y).unwrap();
    assert_eq!(a, [0.32, 0.3, 0.125, 0.15, 0.25, 0.]);
    assert_eq!(world_features(-32, 80, 50, &y, &x).unwrap(), a.map(|v| -v));
    assert!(world_features(1, 1, 1, &x, &y[..3]).is_none());
    assert!(world_features(1, 1, 1, &x, &[0, 0, 0, -14999100]).is_none());
}

// This is a reachability diagnostic, not an equivalence relation for policies.
// For a common root the cursor fixes both the remaining visible queue and
// which draws will be revealed. No unseen pieces are filled in.
#[derive(Clone, Copy, PartialEq, Eq, Hash)]
struct VisibleNode {
    board: FastBoard,
    cursor: usize,
    held: Option<u8>,
}

impl VisibleNode {
    fn advance(self, p: FastPlace, queue: &[u8], shapes: &FastShapeTable) -> Option<Self> {
        let mut after = self;
        if p.did_hold {
            after.held = Some(queue[self.cursor]);
            after.cursor += usize::from(self.held.is_none());
        }
        after.cursor += 1;
        let orient = &shapes.shapes[p.color_idx as usize].orients[p.tf.2 as usize];
        after.board.place_and_sift(orient, p.norm_i, p.norm_j);
        if after.board.rows >= 20 || after.board.garbage_rows == 0 {
            return None;
        }
        after.board.data[after.board.rows as usize..].fill(blockfish::ai::fast::EMPTY_ROW);
        Some(after)
    }
}

fn intersections(
    snap: &Snapshot,
    g: u16,
    shapes: &FastShapeTable,
    roots: &[Candidate],
) -> Vec<Vec<usize>> {
    visible_layers(snap, g, shapes, roots, None)
}

// At equal lock count, prefer more garbage cleared and fewer ordinary
// blocks above the holes in all remaining garbage rows. Track how many
// different pieces can still be held among similarly good continuations.
fn frontier_stats(group: &std::collections::HashSet<VisibleNode>) -> [u32; 5] {
    let Some(g) = group.iter().map(|n| n.board.garbage_rows).min() else {
        return [10, 500, 0, 0, 0];
    };
    let paths: Vec<_> = group
        .iter()
        .filter(|n| n.board.garbage_rows == g)
        .map(|n| (projected_column_obstructions(&n.board), n.held))
        .collect();
    let best = paths.iter().map(|p| p.0).min().unwrap();
    let mut near = 0;
    let mut held = 0u32;
    for &(score, h) in &paths {
        if score <= best + 9 {
            near += 1;
            if let Some(piece) = h {
                held |= 1 << piece;
            }
        }
    }
    [g as u32, best, paths.len() as u32, near, held.count_ones()]
}

fn visible_layers(
    snap: &Snapshot,
    g: u16,
    shapes: &FastShapeTable,
    roots: &[Candidate],
    mut stats: Option<&mut Vec<[u32; 5]>>,
) -> Vec<Vec<usize>> {
    use std::collections::HashSet;
    let q: Vec<_> = snap
        .queue
        .iter()
        .take(6)
        .map(|&c| color_to_idx(c) as u8)
        .collect();
    assert_eq!(q.len(), 6);
    let root = VisibleNode {
        board: FastBoard::from_basic_matrix(&snap.matrix, g),
        cursor: 0,
        held: snap.hold.map(|c| color_to_idx(c) as u8),
    };
    let mut frontier: Vec<HashSet<VisibleNode>> = roots
        .iter()
        .map(|r| {
            root.advance(r.action.best_place, &q, shapes)
                .into_iter()
                .collect()
        })
        .collect();
    let mut counts = Vec::new();
    let mut gen = FastPlaceGen::new();
    let mut places = Vec::new();
    for depth in 1..=3 {
        counts.push(
            frontier
                .iter()
                .map(|f| f.intersection(&frontier[0]).count())
                .collect(),
        );
        if depth == 3 {
            if let Some(output) = stats.take() {
                output.extend(frontier.iter().map(frontier_stats));
            }
            break;
        }
        for group in &mut frontier {
            let mut next = HashSet::new();
            for node in group.drain() {
                let current = q[node.cursor];
                let held = node.held.unwrap_or(q[node.cursor + 1]);
                gen.generate_for_state(shapes, &node.board, Some(current), Some(held), &mut places);
                for &p in &places {
                    if let Some(child) = node.advance(p, &q, shapes) {
                        next.insert(child);
                    }
                }
            }
            *group = next;
        }
    }
    counts
}

#[test]
fn frontier_counts_distinct_reserves_only_at_best_dig_depth() {
    let mut board = FastBoard::empty();
    board.rows = 1;
    board.garbage_rows = 1;
    board.data[0] |= 0x3fe;
    let first = VisibleNode {
        board,
        cursor: 3,
        held: Some(1),
    };
    let mut group = std::collections::HashSet::new();
    group.insert(first);
    group.insert(VisibleNode {
        held: None,
        ..first
    });
    board.rows = 2;
    board.data[1] |= 1;
    group.insert(VisibleNode {
        board,
        held: Some(2),
        ..first
    });
    board.rows = 3;
    board.data[2] |= 1;
    group.insert(VisibleNode {
        board,
        held: Some(3),
        ..first
    });
    board.garbage_rows = 2;
    board.data[1] |= 0x3fd;
    group.insert(VisibleNode {
        board,
        held: Some(4),
        ..first
    });
    assert_eq!(frontier_stats(&group), [1, 0, 4, 3, 2]);
}

// Offline choice sets. Match recorded moves by occupancy and Hold in Python.
// No state beyond the observed queue enters the feature extractor.
#[cfg(feature = "research-profile")]
pub(super) fn imitate(snap: &Snapshot, g: u16, shapes: &FastShapeTable, id: &str) {
    let board = FastBoard::from_basic_matrix(&snap.matrix, g);
    let current = color_to_idx(snap.queue[0]) as u8;
    let reserve = color_to_idx(snap.hold.unwrap_or(snap.queue[1])) as u8;
    let mut places = Vec::new();
    FastPlaceGen::new().generate_for_state(
        shapes,
        &board,
        Some(current),
        Some(reserve),
        &mut places,
    );
    let rows: Vec<_> = places
        .into_iter()
        .map(|fp| {
            let mut after = board;
            let o = &shapes.shapes[fp.color_idx as usize].orients[fp.tf.2 as usize];
            after.place_and_sift(o, fp.norm_i, fp.norm_j);
            let bits: Vec<_> = after.data[..after.rows as usize]
                .iter()
                .map(|r| r & 0x3ff)
                .collect();
            (
                fp.did_hold,
                bits,
                feature_vector(snap, board, fp, shapes, 0),
            )
        })
        .collect();
    println!("{}", serde_json::to_string(&(id, rows)).unwrap());
}
