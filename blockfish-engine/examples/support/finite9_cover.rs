//! Independent finite-race search. Only the placement generator and input
//! reconstruction are shared with the regular engine. No simulator or value net.
use super::{color_to_idx, BeamResult, FastAI, FastBoard, FastShapeTable, Snapshot};
use blockfish::ai::fast::{FastPlace, FastPlaceGen};
use serde::Serialize;
use std::collections::HashSet;

#[path = "finite9_agree.rs"]
pub(super) mod agree;

const LIMIT: usize = 26;
const WIDTH: usize = 256;
const PER_ROOT: usize = 48;
const ROOTS: usize = 4;
const WORLD_WIDTH: usize = 32;
const WORLDS: usize = 4;

#[derive(Clone, Copy, Hash, PartialEq, Eq)]
struct State {
    board: FastBoard,
    hold: Option<u8>,
    cursor: usize,
}
#[derive(Clone, Copy)]
struct Node {
    state: State,
    root: usize,
    rank: i32,
}

#[derive(Serialize, Default)]
pub(super) struct Trace {
    known_locks: usize,
    known_finish: Option<usize>,
    candidates: Vec<(usize, i32, [usize; WORLDS])>,
    chosen: usize,
    expanded: usize,
}

// Approximate extra cells needed before dig d. The preceding d-1 digs can
// contribute three ordinary cells each. Column height also charges for gaps
// that could in fact be tucked under, so this is NOT an admissible bound.
fn rank(board: &FastBoard, hold: Option<u8>) -> i32 {
    let g = board.garbage_rows as usize;
    let mut above = 0u16;
    let mut buried = 0;
    let mut cells = 0;
    for &row in board.data[g..board.rows as usize].iter().rev() {
        buried += (above & !row).count_ones() as i32;
        above |= row & 1023;
        cells += (row & 1023).count_ones() as i32;
    }
    let mut h = 0;
    let mut gaps = 0;
    let mut worst = 0;
    let mut early = 0;
    // Find the union of obstructing rows across each prefix, counting
    // overlapping fill obligations only once.
    for d in 0..g {
        let hole = !board.data[g - 1 - d] & 1023;
        let mut top = board.rows as usize;
        while top > g + h && board.data[top - 1] & hole == 0 {
            top -= 1;
        }
        while g + h < top {
            gaps += (!board.data[g + h] & 1023).count_ones() as i32;
            h += 1;
        }
        let debt = (gaps - 3 * d as i32).max(0);
        worst = worst.max(debt);
        if d < 3 {
            early += debt * [7, 4, 2][d];
        }
    }
    let height = board.rows as i32 - g as i32;
    let reserve = match hold {
        Some(0) => -15,
        Some(1) => 14,
        _ => 0,
    };
    100 * g as i32 + 17 * worst + early + 42 * buried + 3 * height * height + 2 * cells + reserve
}

// Search randomness depends only on the public bag and preview. All roots
// use the same four continuations. Consume the forced seventh piece once.
fn queues(snap: &Snapshot, mask: u8) -> (usize, [Vec<u8>; WORLDS]) {
    sampled(snap, mask, 0)
}

fn sampled<const N: usize>(
    snap: &Snapshot,
    mut mask: u8,
    salt_extra: u64,
) -> (usize, [Vec<u8>; N]) {
    assert!(mask > 0 && mask <= 0x7f);
    assert_eq!(snap.queue.len(), 6);
    let mut prefix: Vec<_> = snap
        .queue
        .iter()
        .copied()
        .map(|p| color_to_idx(p) as u8)
        .collect();
    if mask.count_ones() == 1 {
        prefix.push(mask.trailing_zeros() as u8);
        mask = 0x7f;
    }
    let depth = prefix.len() - usize::from(snap.hold.is_none());
    let salt = prefix
        .iter()
        .fold(0x519bd311c48a79e3u64, |v, &p| v.rotate_left(5) ^ p as u64);
    let worlds = std::array::from_fn(|i| {
        let mut rng = salt ^ salt_extra ^ (i as u64 + 1).wrapping_mul(0x9e3779b97f4a7c15);
        let mut q = prefix.clone();
        let mut bag = mask;
        while q.len() < LIMIT + 2 {
            rng ^= rng << 13;
            rng ^= rng >> 7;
            rng ^= rng << 17;
            let mut bits = bag;
            for _ in 0..(rng % bag.count_ones() as u64) {
                bits &= bits - 1;
            }
            let piece = bits.trailing_zeros() as u8;
            q.push(piece);
            bag ^= 1 << piece;
            if bag == 0 {
                bag = 127;
            }
        }
        q
    });
    (depth, worlds)
}

struct Search<'a> {
    shapes: &'a FastShapeTable,
    generator: FastPlaceGen,
    places: Vec<FastPlace>,
    roots: Vec<FastPlace>,
    pool: Vec<Node>,
    order: Vec<(i32, usize)>,
    seen: HashSet<State>,
    count: usize,
}

impl Search<'_> {
    fn step(&mut self, beam: &mut Vec<Node>, q: &[u8], first: bool, prefix: bool) -> Option<usize> {
        self.pool.clear();
        self.order.clear();
        let mut goal = None;
        for node in beam.iter() {
            let s = node.state;
            let current = q[s.cursor];
            let alternative = s.hold.unwrap_or_else(|| q[s.cursor + 1]);
            self.generator.generate_for_state(
                self.shapes,
                &s.board,
                Some(current),
                Some(alternative),
                &mut self.places,
            );
            if first {
                self.roots.clone_from(&self.places);
            }
            for (idx, &fp) in self.places.iter().enumerate() {
                let root = if first { idx } else { node.root };
                let mut after = s;
                let shape = &self.shapes.shapes[fp.color_idx as usize].orients[fp.tf.2 as usize];
                after.board.place_and_sift(shape, fp.norm_i, fp.norm_j);
                self.count += 1;
                if after.board.rows >= 20 {
                    continue;
                }
                if after.board.garbage_rows == 0 {
                    let cells: u32 = after.board.data[..after.board.rows as usize]
                        .iter()
                        .map(|r| (r & 1023).count_ones())
                        .sum();
                    goal = Some(goal.unwrap_or((cells, root)).min((cells, root)));
                    continue;
                }
                after.cursor += 1 + usize::from(fp.did_hold && s.hold.is_none());
                if fp.did_hold {
                    after.hold = Some(current);
                }
                let score = rank(&after.board, after.hold);
                self.order.push((score, self.pool.len()));
                self.pool.push(Node {
                    state: after,
                    root,
                    rank: score,
                });
            }
        }
        if let Some((_, root)) = goal {
            return Some(root);
        }
        beam.clear();
        self.seen.clear();
        let width = if prefix { WIDTH } else { WORLD_WIDTH };
        let mut counts = [0usize; 256];
        // Select in sorted batches, so duplicates and per-root quotas never
        // deprive a lower-ranked eligible state of the remaining slots.
        let mut rest = &mut self.order[..];
        while !rest.is_empty() {
            let n = (width * 2).min(rest.len());
            if n < rest.len() {
                rest.select_nth_unstable(n);
            }
            let (batch, tail) = rest.split_at_mut(n);
            batch.sort_unstable();
            for &(_, j) in batch.iter() {
                let child = self.pool[j];
                if prefix && counts[child.root] >= PER_ROOT {
                    continue;
                }
                if self.seen.insert(child.state) {
                    beam.push(child);
                    counts[child.root] += 1;
                    if beam.len() == width {
                        return None;
                    }
                }
            }
            rest = tail;
        }
        None
    }
}

pub(super) fn choose(
    ai: &mut FastAI,
    snap: &Snapshot,
    rem: usize,
    mask: u8,
    shapes: &FastShapeTable,
    direct: bool,
) -> (BeamResult, Trace) {
    let (depth, q) = queues(snap, mask);
    let mut trace = Trace {
        known_locks: depth,
        ..Trace::default()
    };
    let initial = State {
        board: FastBoard::from_basic_matrix(&snap.matrix, rem as u16),
        hold: snap.hold.map(|p| color_to_idx(p) as u8),
        cursor: 0,
    };
    let mut search = Search {
        shapes,
        generator: FastPlaceGen::new(),
        places: vec![],
        roots: vec![],
        pool: vec![],
        order: vec![],
        seen: HashSet::new(),
        count: 0,
    };
    let mut beam = vec![Node {
        state: initial,
        root: 0,
        rank: 0,
    }];
    for lock in 1..=depth {
        if let Some(root) = search.step(
            &mut beam,
            &q[0][..depth + usize::from(snap.hold.is_none())],
            lock == 1,
            true,
        ) {
            trace.known_finish = Some(lock);
            trace.chosen = root;
            break;
        }
        assert!(!beam.is_empty(), "visible beam exhausted");
    }
    if trace.known_finish.is_none() && direct {
        trace.chosen = beam[0].root;
    } else if trace.known_finish.is_none() {
        for item in &beam {
            if trace.candidates.iter().any(|r| r.0 == item.root) {
                continue;
            }
            let mut costs = [LIMIT + 1; WORLDS];
            for (w, queue) in q.iter().enumerate() {
                let mut branch: Vec<_> = beam
                    .iter()
                    .filter(|v| v.root == item.root)
                    .take(WORLD_WIDTH)
                    .copied()
                    .collect();
                for lock in depth + 1..=LIMIT {
                    if search.step(&mut branch, queue, false, false).is_some() {
                        costs[w] = lock;
                        break;
                    }
                    if branch.is_empty() {
                        break;
                    }
                }
            }
            trace.candidates.push((item.root, item.rank, costs));
            if trace.candidates.len() == ROOTS {
                break;
            }
        }
        trace.chosen = trace
            .candidates
            .iter()
            .min_by_key(|(_, r, c)| (c.iter().sum::<usize>(), *r))
            .unwrap()
            .0;
    }
    trace.expanded = search.count;
    let fp = search.roots[trace.chosen];
    let action = BeamResult {
        best_place: fp,
        inputs: ai
            .inputs_for_place(&snap.matrix, fp)
            .expect("unreachable root"),
        rating: 0,
        nodes_evaluated: search.count,
    };
    (action, trace)
}

#[cfg(test)]
mod tests {
    use super::*;
    use blockfish::ai::fast::idx_to_color;
    use blockfish::BasicMatrix;

    #[test]
    fn sampled_tails_respect_partial_bags_and_forced_extension() {
        for mask in 1u8..128 {
            for held in [false, true] {
                let snap = Snapshot {
                    queue: (0..6).map(idx_to_color).collect(),
                    hold: held.then(|| idx_to_color(3)),
                    matrix: BasicMatrix::with_cols(10),
                };
                let (depth, worlds) = queues(&snap, mask);
                assert_eq!(
                    depth,
                    5 + usize::from(held) + usize::from(mask.count_ones() == 1)
                );
                for q in &worlds {
                    assert_eq!(q[..6], [0, 1, 2, 3, 4, 5]);
                    let mut bag = mask;
                    for &p in &q[6..] {
                        assert_ne!(bag & (1 << p), 0);
                        bag ^= 1 << p;
                        if bag == 0 {
                            bag = 127;
                        }
                    }
                }
            }
        }
    }

    #[test]
    fn rank_sees_a_cover_only_beyond_the_eighth_hole() {
        let mut b = FastBoard::empty();
        b.garbage_rows = 9;
        b.rows = 12;
        for r in 0..9 {
            b.data[r] = !(1 << (r % 2));
        }
        for r in 9..12 {
            b.data[r] |= 1 << 5;
        }
        let before = rank(&b, None);
        b.data[0] = !(1 << 5);
        // Three rows of nine missing cells minus eight prior digs times three.
        assert_eq!(rank(&b, None) - before, 17 * 3);
    }
}
