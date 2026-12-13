//! Matched-budget features for the two actions. The eight queues are generated
//! only from public information and a fixed salt, independently of labels.
use super::super::{placement, Observation};
use super::*;
use serde_json::{json, Value};
use std::convert::TryFrom;

pub const DIM: usize = 6;
const DRAWS: usize = 8;

#[derive(Serialize)]
pub struct Reading {
    pub x: [f64; DIM],
    pub costs: [usize; DRAWS],
    pub expanded: usize,
}

pub fn read(
    snap: &Snapshot,
    rem: usize,
    mask: u8,
    shapes: &FastShapeTable,
    fp: FastPlace,
) -> Reading {
    let (depth, q) = sampled::<DRAWS>(snap, mask, 0x8645_d62a_d298_7219);
    let known = &q[0][..depth + usize::from(snap.hold.is_none())];
    let mut board = FastBoard::from_basic_matrix(&snap.matrix, rem as u16);
    let orient = &shapes.shapes[fp.color_idx as usize].orients[fp.tf.2 as usize];
    let (_, dug, _) = board.place_and_sift(orient, fp.norm_i, fp.norm_j);
    let hold = if fp.did_hold {
        Some(known[0])
    } else {
        snap.hold.map(|p| color_to_idx(p) as u8)
    };
    let cursor = 1 + usize::from(fp.did_hold && snap.hold.is_none());
    let first = rank(&board, hold);
    let mut search = Search {
        shapes,
        generator: FastPlaceGen::new(),
        places: vec![],
        roots: vec![],
        pool: vec![],
        order: vec![],
        seen: HashSet::new(),
        count: 1,
    };
    let mut beam = vec![Node {
        state: State {
            board,
            hold,
            cursor,
        },
        root: 0,
        rank: first,
    }];
    let mut finish = (board.garbage_rows == 0).then_some(1);
    for lock in 2..=depth {
        if finish.is_some() || beam.is_empty() {
            break;
        }
        if search.step(&mut beam, known, false, true).is_some() {
            finish = Some(lock);
        }
    }
    let mut costs = [LIMIT + 1; DRAWS];
    let (best, avg) = if let Some(n) = finish {
        costs.fill(n);
        let score = 100. * (n as f64 - depth as f64 - 1.);
        (score, score)
    } else if beam.is_empty() {
        (2700., 2700.)
    } else {
        let k = beam.len().min(8);
        let sum = beam[..k].iter().map(|b| b.rank as f64).sum::<f64>();
        beam.truncate(WORLD_WIDTH);
        for (i, queue) in q.iter().enumerate() {
            let mut states = beam.clone();
            for lock in depth + 1..=LIMIT {
                if search.step(&mut states, queue, false, false).is_some() {
                    costs[i] = lock;
                    break;
                }
                if states.is_empty() {
                    break;
                }
            }
        }
        (beam[0].rank as f64, sum / k as f64)
    };
    let x = [
        fp.norm_i as f64 - rem as f64,
        dug as f64,
        first as f64,
        best,
        avg,
        costs.iter().sum::<usize>() as f64 / DRAWS as f64,
    ];
    Reading {
        x,
        costs,
        expanded: search.count,
    }
}

// Rebuild the same physical root from an archived public observation. No
// action labels, simulator, future bag or suffix identifiers enter read().
pub fn export(pairs: &Value) {
    let shapes = FastShapeTable::jstris_180();
    let mut generator = FastPlaceGen::new();
    for pair in pairs.as_array().unwrap() {
        let obs: Observation = serde_json::from_value(pair["obs"].clone()).unwrap();
        let mut matrix = blockfish::BasicMatrix::with_cols(10);
        assert!(obs.deadline.trim().is_empty());
        for (r, row) in obs.board_bottom_up.iter().enumerate() {
            for (c, cell) in row.chars().enumerate() {
                if cell != '.' {
                    matrix.set((r as u16, c as u16));
                }
            }
        }
        let color = |p| blockfish::Color::try_from(p).unwrap();
        let snap = Snapshot {
            matrix,
            hold: obs.hold.map(color),
            queue: obs.current_and_next_five.chars().map(color).collect(),
        };
        let board = FastBoard::from_basic_matrix(&snap.matrix, obs.garbage as u16);
        let mut places = vec![];
        generator.generate_for_state(
            &shapes,
            &board,
            Some(color_to_idx(snap.queue[0]) as u8),
            Some(color_to_idx(snap.hold.unwrap_or(snap.queue[1])) as u8),
            &mut places,
        );
        let readings: Vec<_> = pair["moves"]
            .as_array()
            .unwrap()
            .iter()
            .map(|mv| {
                let fp = places
                    .iter()
                    .copied()
                    .find(|&p| {
                        let a = BeamResult {
                            best_place: p,
                            inputs: vec![],
                            rating: 0,
                            nodes_evaluated: 0,
                        };
                        json!(placement(&a, &shapes)) == *mv
                    })
                    .expect("missing physical candidate");
                read(&snap, obs.garbage, obs.bag_mask, &shapes, fp)
            })
            .collect();
        println!("{}", json!(readings));
    }
}
