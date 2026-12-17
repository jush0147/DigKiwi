use std::collections::{BinaryHeap, HashMap, HashSet};
use thiserror::Error;

use crate::{
    common::{Input, Orientation},
    matrix::BasicMatrix,
    shape::{NormalizedShapeTransform, ShapeRef, Transform},
};

#[derive(Debug, Error)]
#[error("no valid input sequences found")]
pub struct FinesseNotFoundError;

/// Data structure for computing (minimum-)inputs to accomplish a placement. This type has
/// a mutable interface so that the internal data structures may be reused for performing
/// the algorithm multiple times.
///
/// Current implementation uses Djikstra's algorithm to ensure a shortest path is found.
/// It's perhaps not as efficient as A* but it does the job simply.
pub struct FinesseFinder {
    // Used only by the pinned v0.1 CLI for byte-compatible replay paths.
    pub(crate) legacy_bc4: bool,
    frontier: BinaryHeap<FinesseNode>,
    explored: HashSet<Transform>,
    back_links: HashMap<Transform, (Transform, Input)>,
}

impl FinesseFinder {
    /// Constructs a new `FinesseFinder`.
    pub fn new() -> Self {
        Self {
            legacy_bc4: false,
            frontier: BinaryHeap::new(),
            explored: HashSet::new(),
            back_links: HashMap::new(),
        }
    }

    /// Runs the finesse finder algorithm to find a path for `shape` to get from its spawn
    /// location to `target`.
    pub fn find(
        &mut self,
        matrix: &BasicMatrix,
        shape: ShapeRef,
        target: NormalizedShapeTransform,
    ) -> Result<Vec<Input>, FinesseNotFoundError> {
        self.explored.clear();
        self.back_links.clear();
        self.frontier.clear();
        // Match Jstris/Guideline spawn row (17 for I, 18 for J/L/S/T/Z/O, shifted up by 1
        // if row 19 overlaps) on standard 20-row boards; fall back to matrix.rows() on tall boards.
        let spawn_col = shape.spawn_col();
        let spawn_row = if !self.legacy_bc4 && matrix.rows() <= 20 {
            let (off_i, _, _, _) = shape.raw_orient(Orientation::R0);
            let mut r = 19 - off_i;
            if shape.intersects(matrix, (r, spawn_col, Orientation::R0)) {
                r += 1;
            }
            r
        } else {
            matrix.rows() as i16
        };
        self.frontier.push(FinesseNode::new((
            spawn_row,
            spawn_col,
            Orientation::R0,
        )));
        loop {
            if let Some(tf) = self.step(matrix, shape, target)? {
                return Ok(self.reconstruct_inputs(tf));
            }
        }
    }

    /// Run one step of Djikstra's. Returns `Ok(Some(tf))` if the algorithm successfully
    /// found a path to `target` via final transform `tf` (this can be used as the
    /// argument to `reconstruct_inputs()`). Returns `Ok(None)` if the algorithm is still
    /// searching.  Returns `Err(FinesseNotFoundError)` if the algorithm gave up.
    fn step(
        &mut self,
        matrix: &BasicMatrix,
        shape: ShapeRef,
        target: NormalizedShapeTransform,
    ) -> Result<Option<Transform>, FinesseNotFoundError> {
        // pop next node in priority queue with least KPP
        let node = self.frontier.pop().ok_or(FinesseNotFoundError)?;
        let tf0 = node.tf;
        self.explored.insert(tf0);

        // halt if the placement would hard-drop at the target location (normalized)
        let sd_tf = shape.sonic_drop(matrix, tf0);
        let norm = shape.normalize(sd_tf);
        if norm == target {
            return Ok(Some(tf0));
        }

        // try moving in every direction (including sonic-drop and 180° when enabled by kick table)
        let neighbors = [
            Input::CW,
            Input::CCW,
            Input::Rot180,
            Input::Left,
            Input::Right,
            Input::SD,
        ]
            .iter()
            .filter_map(|&input| {
                match input {
                    Input::SD => Some(sd_tf),
                    _ => shape.try_input(matrix, tf0, input),
                }
                .map(|tf| (tf, input))
            });

        for (tf, input) in neighbors {
            // push if placement is newly discovered; never overwrite an earlier shortest back-link
            if self.explored.contains(&tf) || (!self.legacy_bc4 && self.back_links.contains_key(&tf)) {
                continue;
            }
            self.frontier.push(node.succ(tf, input));
            self.back_links.insert(tf, (tf0, input));
        }

        Ok(None)
    }

    /// Constructs the optimal input sequence arriving at `tf` by following the backwards
    /// links created during Djikstra's algorithm.
    fn reconstruct_inputs(&self, mut tf: Transform) -> Vec<Input> {
        let mut inputs = vec![];
        while let Some(&(prev_tf, input)) = self.back_links.get(&tf) {
            tf = prev_tf;
            inputs.push(input);
        }
        inputs.reverse();
        inputs
    }
}

/// Wrapper around Transforms for use in Djikstra's algorithm. `FinesseNode`s are
/// `Ord`ered by most KPP, so that the binary (max-)heap in `FinesseFinder` orders them by
/// least-KPP first.
#[derive(Debug)]
struct FinesseNode {
    tf: Transform,
    kpp: usize,
}

impl FinesseNode {
    fn new(tf: Transform) -> Self {
        Self { tf, kpp: 0 }
    }

    fn succ(&self, new_tf: Transform, _: Input) -> Self {
        Self {
            tf: new_tf,
            kpp: self.kpp + 1,
        }
    }
}

impl Eq for FinesseNode {}

impl PartialEq for FinesseNode {
    fn eq(&self, rhs: &Self) -> bool {
        rhs.kpp == self.kpp
    }
}

impl PartialOrd for FinesseNode {
    fn partial_cmp(&self, rhs: &Self) -> Option<std::cmp::Ordering> {
        Some(self.cmp(rhs))
    }
}

impl Ord for FinesseNode {
    fn cmp(&self, rhs: &Self) -> std::cmp::Ordering {
        rhs.kpp.cmp(&self.kpp)
    }
}

#[cfg(test)]
mod test {
    use super::*;
    use crate::{
        common::{Color, Input::*, Orientation::*},
        shape::srs,
    };

    #[test]
    fn test_ord_kpp() {
        let tf = (0, 0, R0);
        let n0 = FinesseNode::new(tf);
        let n1 = n0.succ(tf, CW); // kpp = 1
        let n2 = n0.succ(tf, Left).succ(tf, Right); // kpp = 2
        let n2_alt = n0.succ(tf, Left).succ(tf, CW); // kpp = 2
        assert!(n1 > n2); // order reversed to create a min-heap in FinesseFinder
        assert!(n0 > n1);
        assert!(n0 == n0);
        assert!(n2 == n2_alt);
        assert!(n2 != n0);
    }

    fn all_finesse(color: char, i: i16, r: Orientation) -> Vec<Vec<Input>> {
        let srs = srs();
        let color = Color::n(color);
        let matrix = BasicMatrix::with_cols(10);
        let shape = srs.shape(color).unwrap();
        let mut ffind = FinesseFinder::new();
        shape
            .valid_cols(r, matrix.cols())
            .map(|j| {
                let tgt = shape.normalize((i, j, r));
                ffind.find(&matrix, shape, tgt).map_err(|e| (j, e))
            })
            .collect::<Result<Vec<_>, _>>()
            .unwrap()
    }

    #[test]
    fn test_o_finesse() {
        assert_eq!(
            all_finesse('O', -1, R0),
            vec![
                // 0 1 2 3 4 5 6 7 8 9
                // o o . . . . . . . .
                // o o . . . . . . . .
                vec![Left, Left, Left, Left],
                vec![Left, Left, Left],
                vec![Left, Left],
                vec![Left],
                // . . . . o o . . . .
                // . . . . o o . . . .
                vec![],
                vec![Right],
                vec![Right, Right],
                vec![Right, Right, Right],
                vec![Right, Right, Right, Right],
                // . . . . . . . . o o
                // . . . . . . . . o o
            ]
        );
    }

    #[test]
    fn test_s_finesse() {
        assert_eq!(
            all_finesse('S', 0, R1),
            vec![
                // 0 1 2 3 4 5 6 7 8 9
                // s . . . . . . . . .
                // s s . . . . . . . .
                // . s . . . . . . . .
                vec![Left, Left, Left, CCW],
                vec![Left, Left, CCW],
                vec![Left, CCW],
                // . . . s . . . . . .
                // . . . s s . . . . .
                // . . . . s . . . . .
                vec![CCW],
                // . . . . s . . . . .
                // . . . . s s . . . .
                // . . . . . s . . . .
                vec![CW],
                vec![CW, Right],
                vec![CW, Right, Right],
                vec![CW, Right, Right, Right],
                vec![CW, Right, Right, Right, Right],
                // . . . . . . . . s .
                // . . . . . . . . s s
                // . . . . . . . . . s
            ]
        );
        assert_eq!(all_finesse('S', -1, R0), all_finesse('S', 0, R2));
        assert_eq!(all_finesse('S', 0, R1), all_finesse('S', 0, R3));
    }

    #[cfg(feature = "block-stacker")]
    #[test]
    fn test_tilt_turn_103_high_board_i_matches_stacker() {
        use crate::{shape::jstris_180, StackerExt};
        use block_stacker::{Ruleset, Stacker};

        // Exact rows 10..19 from Tilt seed 7458803121814958063, turn 103.
        let high_rows: &[(u16, &str)] = &[
            (10, "#######.##"),
            (11, "#######..#"),
            (12, ".#########"),
            (13, "######.###"),
            (14, ".#########"),
            (15, "#######.##"),
            (16, ".#####.###"),
            (17, ".#########"),
            (18, ".##.#####."),
        ];
        let mut occupied = Vec::new();
        let mut bm = BasicMatrix::with_cols(10);
        for &(r, pat) in high_rows {
            for (c, ch) in pat.chars().enumerate() {
                if ch == '#' {
                    occupied.push(((r, c as u16), 'G'));
                    bm.set((r, c as u16));
                }
            }
        }
        let shtb = jstris_180();
        let shape = shtb.shape(Color::n('I')).unwrap();
        // Target: vertical I in column 0, rows 16..19 (norm_i=16, norm_j=0, R3 -> tf=(16, -1, R3)).
        let target = shape.normalize((16, -1, R3));
        let mut ffind = FinesseFinder::new();
        let path = ffind.find(&bm, shape, target).expect("path must exist");
        assert!(
            path.len() <= 5,
            "expected shortest path (<=5 inputs), got {:?}",
            path
        );

        // Execute the exact returned path on Stacker (Jstris 180) and verify landing matches!
        // Placing I at (16..=19, 0) fills and clears row 17, leaving (16,0), (17,0), (18,0).
        let mut st = Stacker::from_jstris_state(
            Ruleset::jstris_180().into(),
            &occupied,
            &[],
            'I',
            None,
            &['O', 'I', 'S', 'J', 'Z'],
        );
        st.run(path.iter().copied());
        let (lines_cleared, _) = st.hard_drop();
        assert_eq!(lines_cleared, 1);
        let placed_i: Vec<_> = st
            .matrix()
            .filter(|&(_, cc)| cc == 'I')
            .map(|(coord, _)| coord)
            .collect();
        assert_eq!(placed_i, vec![(16, 0), (17, 0), (18, 0)]);
        assert!(st.deadline().iter().all(|&c| c == ' '));
    }

    #[cfg(feature = "block-stacker")]
    #[test]
    fn test_shape_table_kicks_match_block_stacker_jstris_180() {
        use crate::shape::jstris_180;
        use block_stacker::Ruleset;

        let rules = Ruleset::jstris_180();
        let shtb = jstris_180();
        let orients = [R0, R1, R2, R3];
        for piece in ['I', 'O', 'T', 'S', 'Z', 'J', 'L'] {
            let sr = shtb.shape(Color::n(piece)).unwrap();
            for (r0_idx, &r0) in orients.iter().enumerate() {
                for (dr, r1) in [(1i32, r0.cw()), (-1i32, r0.ccw()), (2i32, r0.rot180())] {
                    let expected: Vec<_> = rules.kicks(piece, r0_idx as i32, r0_idx as i32 + dr).collect();
                    let actual = sr.kicks(r0, r1);
                    assert_eq!(
                        actual,
                        expected.as_slice(),
                        "kick mismatch for piece={} {:?}->{:?}",
                        piece,
                        r0,
                        r1
                    );
                }
            }
        }
    }
}
