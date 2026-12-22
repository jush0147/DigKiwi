//! CPU-only search for the 100-line hunt. The cap is the stack above
//! garbage. Six 10-bit rows fit in a u64. At most one garbage hole can
//! be filled per lock, so a search state only needs the cap and a cursor
//! in the sequence of holes. Near the representation limit the search
//! may omit moves or overestimate kicks. The engine always constructs a
//! real input path on the original matrix before returning an action.
use super::{
    fast::{color_to_idx, FastBoard, FastPlace, FastShapeTable},
    GameContext, Snapshot,
};
use crate::Orientation;

const ROW: u64 = 1023;
const COL: u64 = 0x4010040100401; // 0,10,20,30,40,50

#[derive(Clone, Copy, Default)]
struct Shape {
    mask: u64,
    range: u64,
    shifts: [u8; 4],
    dig: u16,
    rot: u8,
}
#[derive(Default, Clone, Copy, PartialEq, Eq)]
pub(crate) struct Move {
    pos: i8,
    rot: u8,
    piece: u8,
    swap: bool,
}

#[derive(Clone, Copy, Default)]
struct Node {
    cap: u64,
    cost: i32,
    hand: u8,
    digs: u8,
    first: Move,
}
#[derive(Copy, Clone, Default)]
struct Shift {
    mask: u64,
    columns: u64,
    offset: i16,
    delta: u32,
}
impl Shift {
    fn new(y: i16, x: i16) -> Self {
        let cols = if x >= 0 { ROW >> x } else { (ROW << -x) & ROW };
        let r = if y >= 0 {
            (ROW * COL) >> (10 * y)
        } else {
            ((ROW * COL) << (-10 * y)) & (ROW * COL)
        };
        Self {
            mask: cols * COL & r,
            columns: cols * COL,
            offset: y * 10 + x,
            delta: ((y * 10 + x) as u32) & 63,
        }
    }
    #[inline(always)]
    fn apply(self, a: u64) -> u64 {
        (a & self.mask).rotate_left(self.delta)
    }
}
#[derive(Default, Copy, Clone)]
struct Turn {
    delta: [Shift; 5],
    n: usize,
    to: usize,
}

impl Move {
    fn index(self) -> usize {
        self.swap as usize * 256 + self.rot as usize * 64 + (self.pos + 10) as usize
    }
}
impl Node {
    fn key(self) -> u64 {
        (self.cap | ((self.hand as u64 + 1) << 60)).wrapping_mul(0x9e3779b97f4a7c15)
            ^ (self.digs as u64).wrapping_mul(0x517cc1b727220a95)
    }
}
struct Piece {
    v2: bool,
    /// Moves may also start in mid air, as with a soft drop that can be stopped.
    air: bool,
    forms: Vec<Shape>,
    turns: [[Turn; 3]; 4],
    ind: [usize; 4],
}
impl Piece {
    fn new(piece: &super::fast::FastShape, forms: Vec<Shape>) -> Self {
        let mut turns = [[Turn::default(); 3]; 4];
        let mut ind = [0; 4];
        for (r, o) in piece.orients.iter().enumerate() {
            ind[r] = o.local_mat_idx as usize;
            for (i, (to, kicks)) in [
                ((r + 1) % 4, &o.kicks_cw[..o.n_kicks_cw as usize]),
                ((r + 3) % 4, &o.kicks_ccw[..o.n_kicks_ccw as usize]),
                ((r + 2) % 4, &o.kicks_180[..o.n_kicks_180 as usize]),
            ]
            .iter()
            .copied()
            .enumerate()
            {
                let (dy, dx) = piece.orients[to].offset;
                let turn = &mut turns[r][i];
                turn.to = to;
                turn.n = kicks.len();
                for (j, &(y, x)) in kicks.iter().enumerate() {
                    turn.delta[j] = Shift::new(dy - o.offset.0 + y, dx - o.offset.1 + x);
                }
            }
        }
        Self { forms, turns, ind, v2: false, air: false }
    }

    // Bit j + 10*(y+1) represents normalized column j, height y.
    // Start from all direct drops. Expand resting positions with shifts
    // and ordered kicks, then drop again until the frontier is empty.
    #[inline]
    fn landings(&self, a: u64, hole: u64) -> [u64; 4] {
        if self.air {
            self.landings_for::<true, true>(a, hole)
        } else if self.v2 {
            self.landings_for::<true, false>(a, hole)
        } else {
            self.landings_for::<false, false>(a, hole)
        }
    }

    // Neon 9b3069d. Select per search instance, never by a process-wide build flag.
    fn landings_for<const V2: bool, const AIR: bool>(&self, a: u64, hole: u64) -> [u64; 4] {
        let mut valid = [0; 4];
        let mut rest = [0; 4];
        let mut drops = [0; 4];
        let mut open = [0; 4];
        let mut tucks = 0;
        for (r, shape) in self.forms.iter().enumerate() {
            let [u, v, w, z] = shape.shifts;
            let collision = (a >> u) | (a >> v) | (a >> w) | (a >> z);
            let dig = if shape.dig == 0 {
                0
            } else {
                let dig = (hole >> u) & shape.range;
                dig & !((a >> (v - 10)) | (a >> (w - 10)) | (a >> (z - 10)))
            };
            let roof = collision | (collision >> 10);
            let roof = roof | (roof >> 20);
            let roof = roof | (roof >> 20);
            valid[r] = ((shape.range & !collision) << 10) & (COL * ROW) | dig;
            rest[r] = valid[r] & !(valid[r] << 10);
            drops[r] = rest[r] & !roof;
            open[r] = valid[r] & !roof;
            tucks |= rest[r] & roof;
        }
        if tucks == 0 {
            return drops;
        }
        // A valid kick above the six-row cap still suppresses later kicks.
        // Store only its occupancy for kick priority, never as a new node.
        // Bit (y+1)*10+x uses the same normalized coordinates as valid.
        // Note: valid[r] shifts shape.range left by 10 and masks to 60 bits
        // (y in 0..=4), so horizontal-I's y=5 row in shape.range is NOT in
        // valid[r] and MUST remain in above[r] via `& ((1u64 << 50) - 1)`.
        let mut above = [0u128; 4];
        if V2 {
            for (r, shape) in self.forms.iter().enumerate() {
                let [u, v, w, z] = shape.shifts;
                let collision = (a >> u) | (a >> v) | (a >> w) | (a >> z);
                let columns = (shape.range & ROW) as u128;
                // Ten possible anchor rows, including targets beyond the cap.
                let grid = ((1u128 << 100) - 1) / ROW as u128;
                above[r] = ((columns * grid)
                    & !(((shape.range & ((1u64 << 50) - 1)) | collision) as u128))
                    << 10;
            }
        }
        let mut front = self.ind.map(|i| if AIR { open[i] } else { drops[i] });
        let mut seen = front;
        let mut result = drops;
        loop {
            let mut next = [0; 4];
            for r in 0..4 {
                let src = front[r];
                if src == 0 {
                    continue;
                }
                next[r] |= ((src & !(COL * 512)) << 1) | ((src & !COL) >> 1);
                for turn in &self.turns[r] {
                    let target = valid[self.ind[turn.to]];
                    let mut left = src;
                    for shift in &turn.delta[..turn.n] {
                        let hit = shift.apply(left) & target;
                        next[turn.to] |= hit;
                        if V2 {
                            let upper = above[self.ind[turn.to]];
                            let higher = if shift.offset >= 0 {
                                upper >> shift.offset
                            } else {
                                upper << -shift.offset
                            };
                            let suppressed = higher as u64 & shift.columns;
                            left &= !(hit.rotate_right(shift.delta) | suppressed);
                        } else {
                            left &= !hit.rotate_right(shift.delta);
                        }
                        if left == 0 {
                            break;
                        }
                    }
                }
            }
            let mut changed = 0;
            for r in 0..4 {
                let i = self.ind[r];
                let mut moved = next[r] & valid[i];
                let mut fall = moved & !rest[i];
                while fall != 0 {
                    fall >>= 10;
                    moved |= fall;
                    fall &= !rest[i];
                }
                let add = moved & if AIR { !0 } else { rest[i] } & !seen[r];
                seen[r] |= add;
                front[r] = add;
                changed |= add;
                result[i] |= add & rest[i];
            }
            if changed == 0 {
                break;
            }
        }
        result
    }
}

const GOAL: i32 = -1_000_000;
pub(super) struct Search {
    #[cfg(feature = "tail-train")]
    teacher_depth: usize,
    shapes: [Piece; 7],
    beam: Vec<Node>,
    next: Vec<Node>,
    table: Vec<u64>,
    weights: [i16; SIZE],
    #[cfg(feature = "exit-study")]
    exit: Option<(std::sync::Arc<exit::Net>, u8)>,
    pub nodes: usize,
}
impl Search {
    #[cfg(any(feature = "convert-study", all(test, feature = "block-stacker")))]
    pub(super) fn enable_v2_landings(&mut self) {
        for shape in &mut self.shapes {
            shape.v2 = true;
        }
    }

    #[cfg(any(feature = "exit-study", test))]
    pub(super) fn enable_air(&mut self) {
        for shape in &mut self.shapes {
            shape.air = true;
        }
    }

    pub fn new(fst: &FastShapeTable) -> Self {
        let shapes = std::array::from_fn(|p| {
            let mut shapes = vec![];
            for (r, o) in fst.shapes[p].orients.iter().enumerate() {
                if (o.local_mat_idx as usize) < shapes.len() {
                    continue;
                }
                let mask = o
                    .row_masks
                    .iter()
                    .rev()
                    .fold(0u64, |x, &v| (x << 10) | v as u64);
                let mut m = mask;
                let shifts = std::array::from_fn(|_| {
                    let s = m.trailing_zeros();
                    m &= m - 1;
                    s as u8
                });
                let range = ((1u64 << (11 - o.mat_cols)) - 1)
                    * (COL & ((1u64 << (10 * (7 - o.mat_rows))) - 1));
                let dig = if o.row_masks[0].count_ones() == 1 {
                    o.row_masks[0]
                } else {
                    0
                };
                shapes.push(Shape {
                    mask,
                    range,
                    shifts,
                    dig,
                    rot: r as u8,
                });
            }
            Piece::new(&fst.shapes[p], shapes)
        });
        let mut weights = [0; SIZE];
        let mut values = include_str!("../../../models/flux.txt").split_whitespace();
        for w in &mut weights {
            *w = values.next().unwrap().parse().unwrap()
        }
        assert!(values.next().is_none());
        Self {
            shapes,
            #[cfg(feature = "tail-train")]
            teacher_depth: 0,
            weights,
            #[cfg(feature = "exit-study")]
            exit: None,
            beam: vec![],
            next: vec![],
            table: vec![0; 4096],
            nodes: 0,
        }
    }

    pub fn plan(
        &mut self,
        fst: &FastShapeTable,
        s: &Snapshot,
        ctx: GameContext,
        panel: &mut Vec<super::panel::Row>,
    ) -> Vec<(FastPlace, i32)> {
        let g = ctx.garbage_rows.unwrap() as usize;
        let rem = ctx.remaining_garbage.unwrap() as usize;
        let b = FastBoard::from_basic_matrix(&s.matrix, g as u16);
        let mut cap = 0;
        if b.rows as usize > g + 6 {
            return vec![];
        }
        for y in (g..b.rows as usize).rev() {
            cap = cap << 10 | (b.data[y] as u64 & ROW)
        }
        let mut holes = [0u64; 16];
        for d in 0..g {
            holes[d] = (!b.data[g - 1 - d]) as u64 & ROW
        }
        // Treat the two options symmetrically. Empty Hold means that
        // these are Current and Next-1. In either case, one stays
        // available and subsequent locks each consume one more option.
        assert_eq!(s.queue.len(), 6);
        let mut q = [0u8; 14];
        let mut n = 0;
        for &c in s.hold.iter().chain(s.queue.iter()) {
            q[n] = color_to_idx(c) as u8;
            n += 1
        }
        let mut mask = ctx.next_bag_mask.unwrap();
        // Only a singleton unseen bag is deterministic.
        if mask.count_ones() == 1 {
            q[n] = mask.trailing_zeros() as u8;
            n += 1;
            mask = 127
        }
        self.nodes = 0;
        // Width is a function of public progress, including in audit mode,
        // which can call the engine on non-consecutive snapshots.
        let (breadth, worlds, roots, width, horizon) = match rem {
            100 if s.hold.is_none() && cap == 0 => (20, 0, 0, 0, 0),
            93..=100 => (32, 0, 0, 0, 0),
            84..=92 => (52, 0, 0, 0, 0),
            75..=83 => (88, 0, 0, 0, 0),
            66..=74 => (96, 5, 5, 24, 10),
            55..=65 => (120, 9, 7, 36, 10),
            36..=54 => (160, 12, 8, 48, 10),
            16..=35 => (224, 16, 10, 64, 11),
            10..=15 => (360, 20, 10, 80, 11),
            _ => (1200, 24, 12, 128, 12),
        };
        let mut prev = self.run(
            cap,
            &holes,
            &q[..n],
            rem,
            g,
            s.hold.is_some(),
            breadth,
            true,
        );
        if prev.is_empty() {
            return vec![];
        }
        // Ranking considers multiple futures for each shortlisted *first*
        // placement. A score from a sampled future never commits its suffix.
        let mut history: Vec<(Move, Vec<i64>, bool)> = Vec::new();
        if worlds > 0 && prev[0].cost > GOAL / 2 {
            let mut candidates: Vec<Contender> = Vec::new();
            for r in &prev {
                if candidates.len() >= roots || r.cost - prev[0].cost > 1500 {
                    break;
                }
                if !candidates.iter().any(|c| c.root.first == r.first) {
                    // Root afterstates follow the beam exits in the returned list.
                    if let Some(root) = prev.iter().rev().find(|t| t.first == r.first) {
                        history.push((root.first, vec![], false));
                        candidates.push(Contender {
                            root: *root,
                            total: 0,
                            worst: i32::MIN,
                        });
                    }
                }
            }
            // Private simulation stream. Its only variable inputs are visible.
            let mut rng =
                0x519633d25dcd4e1u64 ^ cap.wrapping_mul(0x9e3779b97f4a7c15) ^ (rem as u64);
            for i in 0..worlds {
                if candidates.len() <= 1 {
                    break;
                }
                sample(&mut rng, i, mask, &mut q[n..=horizon], &mut holes, g);
                for c in &mut candidates {
                    let r = c.root;
                    // q[0] and q[1] are the player's options at the root.
                    // One has just been locked. The other is still available.
                    q[1] = r.hand;
                    let mut gh = holes;
                    gh.rotate_left(r.digs as usize);
                    let rows = self.run(
                        r.cap,
                        &gh,
                        &q[1..=horizon],
                        rem - r.digs as usize,
                        16,
                        true,
                        width,
                        false,
                    );
                    let value = rows.first().map_or(9000, |x| {
                        if x.cost < GOAL / 2 {
                            // Convert a win at depth k to the same scale as a
                            // horizon exit. A win also avoids further cleanup.
                            -1000 * rem as i32 - 530 * (horizon as i32 - 1 - (x.cost - GOAL))
                        } else {
                            x.cost - 1000 * r.digs as i32
                        }
                    });
                    history
                        .iter_mut()
                        .find(|item| item.0 == r.first)
                        .unwrap()
                        .1
                        .push(i64::from(value));
                    c.total += value;
                    c.worst = c.worst.max(value);
                }
                let score = |c: &Contender| c.total * 4 + c.worst * (i + 1) as i32;
                candidates.sort_by_key(score);
                if matches!(i, 1 | 3 | 7) {
                    let threshold = score(&candidates[0]) + if i == 1 { 9000 } else { 11000 };
                    candidates.retain(|c| {
                        let keep = score(c) <= threshold;
                        if !keep {
                            history
                                .iter_mut()
                                .find(|item| item.0 == c.root.first)
                                .unwrap()
                                .2 = true
                        }
                        keep
                    });
                }
            }
            if let Some(c) = candidates.first() {
                if let Some(i) = prev.iter().position(|r| r.first == c.root.first) {
                    prev.swap(0, i)
                }
            }
        }
        let mut used = [false; 512];
        let mut out = Vec::new();
        for node in prev.iter() {
            let m = node.first;
            let y = (m.pos + 10) as i16 / 10 + g as i16 - 1;
            let x = (m.pos + 10) as i16 % 10;
            let o = &fst.shapes[m.piece as usize].orients[m.rot as usize];
            let fp = FastPlace {
                norm_i: y,
                norm_j: x,
                color_idx: m.piece,
                did_hold: m.swap,
                tf: (
                    y - o.offset.0,
                    x - o.offset.1,
                    Orientation::from_u8(m.rot).unwrap(),
                ),
            };
            if !used[m.index()] {
                // The panel logs the final order, plus unaggregated simulated
                // costs for the roots that took part in the second pass.
                let (_, scores, dropped) = history
                    .iter()
                    .position(|x| x.0 == m)
                    .map(|i| history.swap_remove(i))
                    .unwrap_or((m, vec![], false));
                let color = super::fast::idx_to_color(m.piece as usize).as_char();
                panel.push(super::panel::Row {
                    root: out.len() as u16,
                    action: (color, y, x, m.rot, m.swap),
                    stage1: i64::from(node.cost),
                    scores,
                    dropped,
                    ranking: out.len() as i64,
                });
                out.push((fp, node.cost));
                used[m.index()] = true
            }
        }
        out
    }

    fn run(
        &mut self,
        cap: u64,
        holes: &[u64; 16],
        q: &[u8],
        rem: usize,
        g: usize,
        held: bool,
        width: usize,
        main: bool,
    ) -> Vec<Node> {
        let n = q.len();
        let mut roots = Vec::new();
        self.beam.clear();
        self.beam.push(Node {
            cap,
            hand: q[0],
            ..Default::default()
        });
        #[cfg(feature = "tail-train")]
        {
            self.teacher_depth = 0;
        }
        let mut exit = None;
        let mut best_exit = i32::MAX;
        let mut prev = vec![];
        for depth in 1..n {
            let mut bound = i32::MAX;

            self.next.clear();
            let mut solved = false;
            for parent in self.beam.iter() {
                let h = parent.hand;
                let c = q[depth];
                let a = parent.cap;
                let d = parent.digs as usize;
                let hole = holes[d];
                for (piece, hand, swap) in [(h, c, true), (c, h, false)] {
                    if !swap && c == h {
                        continue;
                    }
                    let geom = &self.shapes[piece as usize];
                    let land = geom.landings(a, hole);
                    for (shape, &bits) in geom.forms.iter().zip(land.iter()) {
                        let mut spots = bits;
                        while spots != 0 {
                            let i = spots.trailing_zeros();
                            spots &= spots - 1;
                            let pos = i as i8 - 10;
                            let (placed, dd) = if i < 10 {
                                (a | ((shape.mask >> 10) << i), d + 1)
                            } else {
                                (a | (shape.mask << (i - 10)), d)
                            };
                            self.nodes += 1;
                            let cap = sift(placed);
                            let first = if depth == 1 {
                                Move {
                                    pos,
                                    rot: shape.rot,
                                    piece,
                                    swap: swap == held,
                                }
                            } else {
                                parent.first
                            };
                            let finish = dd == rem;
                            if solved && !finish {
                                continue;
                            }
                            let cost = if finish {
                                GOAL + depth as i32
                            } else {
                                let cost = predict(cap, hand, &holes[dd..], &self.weights)
                                    + 50 * (cap >> 30).count_ones() as i32
                                    + 5 * cap.count_ones() as i32;
                                let cost = if rem - dd <= 3 {
                                    cost - (cap.count_ones() as i32 * 20)
                                        - (((cap >> 30).count_ones() as i32) * 100)
                                } else {
                                    cost
                                };
                                let div = if depth + 1 == n { 1000 } else { 920 };
                                cost - div * dd as i32
                            };
                            if cost >= bound && depth > 1 {
                                continue;
                            }
                            let node = Node {
                                cap,
                                cost,
                                hand,
                                digs: dd as u8,
                                first,
                            };
                            if main && depth == 1 {
                                roots.push(node);
                            }
                            if dd == g && !finish {
                                let end = cost + depth as i32 * 530;
                                if end < best_exit {
                                    best_exit = end;
                                    exit = Some(node)
                                }
                                continue;
                            }
                            if finish && !solved {
                                solved = true;
                                self.next.clear()
                            }
                            self.next.push(node);
                            if self.next.len() >= width * 2 && depth > 1 {
                                self.next.select_nth_unstable_by_key(width, |x| x.cost);
                                self.next.truncate(width);
                                bound = self.next.iter().map(|x| x.cost).max().unwrap();
                            }
                        }
                    }
                }
            }
            self.next.sort_unstable_by_key(|x| x.cost);
            if self.next.is_empty() {
                break;
            }

            prev.clear();
            self.beam.clear();
            let mut counts = [0u16; 512];
            // At a fixed depth, cap population determines digs mod 10.
            // Include the full count in the key for longer rollouts.
            for node in self.next.iter() {
                let key = node.key();
                let idx = (key >> 52) as usize;
                if self.table[idx] == key {
                    continue;
                }
                if main && width >= 96 && depth >= 2 && !solved {
                    let k = node.first.index();
                    if counts[k] as usize >= width / 4 {
                        continue;
                    }
                    counts[k] += 1;
                }
                self.table[idx] = key;
                self.beam.push(*node);
                if self.beam.len() >= width {
                    break;
                }
            }
            for node in &self.beam {
                let key = node.key();
                self.table[(key >> 52) as usize] = 0;
            }
            if self.beam.is_empty() {
                break;
            }
            #[cfg(feature = "tail-train")]
            {
                self.teacher_depth = depth;
            }
            prev.extend_from_slice(&self.beam);
            if solved {
                break;
            }
        }

        if let Some(mut node) = exit {
            node.cost = best_exit - (n as i32 - 1) * 530;
            if prev.is_empty() || node.cost < prev[0].cost {
                prev.insert(0, node)
            }
        }
        roots.sort_unstable_by_key(|x| x.cost);
        prev.extend_from_slice(&roots);
        prev
    }
}

#[inline(always)]
fn sift(mut a: u64) -> u64 {
    let x = a & (a >> 1);
    let x = x & (x >> 2);
    let mut full = x & (x >> 4) & (a >> 8) & (a >> 9) & COL;
    while full != 0 {
        let i = 63 - full.leading_zeros();
        let keep = (1u64 << i) - 1;
        a = a & keep | (a >> 10) & !keep;
        full &= keep;
    }
    a
}

const SIZE: usize = 4096;
#[inline(always)]
fn features(a: u64, hand: u8, h: &[u64], mut emit: impl FnMut(usize)) -> i32 {
    let p = a | (a >> 10);
    let p = p | (p >> 20);
    let p = p | (p >> 20);
    let gaps = (p ^ a).count_ones() as usize;
    let t = ((a ^ (a >> 1)) & (COL * 511)).count_ones() as usize;
    emit(gaps.min(9));
    emit(10 + t.min(19));
    emit(30 + a.count_ones().min(39) as usize);
    emit(70 + hand as usize);
    emit(80 + ((a >> 10).count_ones() as usize).min(29));
    emit(110 + ((a >> 20).count_ones() as usize).min(19));
    let mut blocked = 0;
    for i in 0..3 {
        let r = (a >> (10 * i)) & ROW;
        let b = (r & h[0] != 0) as usize
            + 2 * (r & h[1] != 0) as usize
            + 4 * (r & h[2] != 0) as usize
            + 8 * (r & h[3] != 0) as usize;
        blocked |= b;
        emit(160 + 160 * i + 10 * b + r.count_ones() as usize);
    }
    emit(640 + blocked);
    let p = (a & ROW) << 1 | 2049;
    let q = ((a >> 10) & ROW) << 1 | 2049;
    let r = ((a >> 20) & ROW) << 1 | 2049;
    for i in 0..2 {
        // An absent future hole has no cover bits. Its local pattern
        // uses column zero as a fixed proxy.
        let x = h[i].trailing_zeros() & 15;
        let pat = (((p >> x) & 7) | (((q >> x) & 7) << 3) | (((r >> x) & 7) << 6)) as usize;
        emit(672 + i * 512 + pat);
        if i == 0 {
            emit(1696 + hand as usize * 64 + (pat & 63));
        }
    }
    emit(2144 + (a & ROW) as usize);
    (gaps * 260 + t * 85) as i32
        + 70 * (a >> 10).count_ones() as i32
        + 50 * (a >> 20).count_ones() as i32
        + 160 * (a >> 30).count_ones() as i32
}
#[inline(always)]
fn predict(a: u64, hand: u8, h: &[u64], weights: &[i16; SIZE]) -> i32 {
    let mut cost = 0;
    let base = features(a, hand, h, |i| cost += weights[i] as i32);
    cost + base
}
struct Contender {
    root: Node,
    total: i32,
    worst: i32,
}

// Stratify the first unknown draw. Subsequent draws are without replacement.
// A hypothetical hole only affects the simulated cap once we dig down to it,
// or indirectly through the leaf estimate. Actual refills come from Stacker.
fn sample(
    rng: &mut u64,
    world: usize,
    mut mask: u8,
    queue: &mut [u8],
    holes: &mut [u64; 16],
    visible: usize,
) {
    let mut rand = |n: u32| {
        *rng ^= *rng << 13;
        *rng ^= *rng >> 7;
        *rng ^= *rng << 17;
        (((*rng >> 32) * n as u64) >> 32) as u32
    };
    for (i, draw) in queue.iter_mut().enumerate() {
        if mask == 0 {
            mask = 127
        }
        let mut p = mask;
        let index = if i == 0 {
            world as u32 % mask.count_ones()
        } else {
            rand(mask.count_ones())
        };
        for _ in 0..index {
            p &= p - 1
        }
        *draw = p.trailing_zeros() as u8;
        mask ^= 1 << *draw;
    }
    for j in visible..16 {
        let x = holes[j - 1].trailing_zeros();
        holes[j] = 1 << ((x + 1 + rand(9)) % 10);
    }
}

#[cfg(all(test, feature = "block-stacker"))]
mod tests {
    use super::super::{
        fast::FastPlaceGen, panel::Panel, BagTracker, BeamConfig, FastAI, LandingCache,
    };
    use super::*;
    use crate::{Input, StackerExt};
    use block_stacker::{Config, Ruleset, Stacker};

    #[test]
    fn compact_clear_matches_row_filter() {
        let mut a = 3u64;
        for pattern in 0..64 {
            for y in 0..6 {
                a = a.wrapping_mul(6364136223846793005).wrapping_add(1);
                let mut b = a & (ROW * COL);
                for i in 0..6 {
                    if pattern & (1 << i) != 0 {
                        b |= ROW << (10 * i)
                    }
                }
                b &= !(1u64 << (y * 10));
                let mut expected = 0;
                for i in (0..6).rev() {
                    let row = (b >> (i * 10)) & ROW;
                    if row != ROW {
                        expected = (expected << 10) | row;
                    }
                }
                assert_eq!(sift(b), expected);
            }
        }
    }

    #[test]
    fn empty_cap_landings_match_engine() {
        let fst = FastShapeTable::jstris_180();
        let search = Search::new(&fst);
        let mut gen = FastPlaceGen::new();
        for col in 0..10 {
            let mut b = FastBoard::empty();
            b.rows = 1;
            b.garbage_rows = 1;
            b.data[0] = !(1 << col);
            for piece in 0..7 {
                let mut moves = vec![];
                gen.generate_for_state(&fst, &b, Some(piece), None, &mut moves);
                let mut expected = [0; 4];
                for fp in moves {
                    let o = &fst.shapes[piece as usize].orients[fp.tf.2 as usize];
                    expected[o.local_mat_idx as usize] |= 1 << (fp.norm_i * 10 + fp.norm_j);
                }
                assert_eq!(
                    search.shapes[piece as usize].landings(0, 1 << col),
                    expected
                );
            }
        }
    }

    #[test]
    fn suffix_obeys_residual_bag_and_preserves_visible_holes() {
        let mut rng = 717;
        for mask in 1u8..=127 {
            let mut q = [0; 14];
            let mut h = [2; 16];
            let mut seen = 0u8;
            for w in 0..mask.count_ones() {
                sample(&mut rng, w as usize, mask, &mut q, &mut h, 1);
                assert_eq!(h[0], 2);
                assert!(h
                    .windows(2)
                    .all(|p| p[0] != p[1] && p[1].count_ones() == 1 && p[1] <= 512));
                seen |= 1 << q[0];
                let mut rem = mask;
                for p in q {
                    if rem == 0 {
                        rem = 127;
                    }
                    assert_ne!(rem & (1 << p), 0);
                    rem ^= 1 << p;
                }
            }
            assert_eq!(seen, mask);
        }
    }

    #[test]
    fn history_independent_choice_and_legal_hold() {
        let make = || {
            let mut ai = FastAI::new(BeamConfig {
                jstris_official_rules: true,
                ..Default::default()
            });
            ai.enable_flux(true);
            ai.set_landing_cache(LandingCache::On);
            ai.set_panel(Some(Panel::Margin));
            ai
        };
        let mut ai = make();
        let mut bag = BagTracker::new();
        let mut cfg = Config::jstris_100l(Some(1100));
        cfg.jstris_first_bag = false;
        let mut st = Stacker::new(Ruleset::jstris_180().into(), cfg);
        let mut rem = 100;
        for turn in 0..16 {
            let s = st.snapshot().unwrap();
            let ctx = GameContext {
                garbage_rows: Some(st.garbage_rows() as u16),
                remaining_garbage: Some(rem),
                next_bag_mask: Some(bag.observe(s.hold, &s.queue)),
            };
            let mut mv = ai.search_with_ctx(&s, ctx).unwrap();
            assert_eq!(mv.inputs, make().search_with_ctx(&s, ctx).unwrap().inputs);
            let used = if mv.best_place.did_hold {
                s.hold.unwrap_or(s.queue[1])
            } else {
                s.queue[0]
            };
            assert_eq!(color_to_idx(used), mv.best_place.color_idx as usize);
            assert_eq!(
                mv.inputs.first() == Some(&Input::Hold),
                mv.best_place.did_hold
            );
            assert_eq!(mv.inputs.pop(), Some(Input::HD));
            assert_eq!(
                s.queue.len() + usize::from(s.hold.is_some()),
                if turn == 0 { 6 } else { 7 }
            );
            st.run(mv.inputs);
            rem -= st.hard_drop().1 as u16;
        }
    }

    fn exact_cap_landings(
        fst: &FastShapeTable,
        gen: &mut FastPlaceGen,
        cap: u64,
        hole_col: usize,
        piece: u8,
    ) -> [u64; 4] {
        let mut b = FastBoard::empty();
        b.rows = 12;
        b.garbage_rows = 1;
        b.data[0] = ((1u16 << 10) - 1) ^ (1u16 << hole_col);
        for row in 0..6 {
            b.data[row + 1] = ((cap >> (10 * row)) & 0x3ff) as u16;
        }
        let mut moves = vec![];
        gen.generate_for_state(fst, &b, Some(piece), None, &mut moves);
        let mut exact = [0u64; 4];
        for fp in moves {
            if fp.norm_i < 6 {
                let o = &fst.shapes[piece as usize].orients[fp.tf.2 as usize];
                exact[o.local_mat_idx as usize] |= 1u64 << (fp.norm_i * 10 + fp.norm_j);
            }
        }
        exact
    }

    #[test]
    fn landings_above_cap_kick_suppresses_horizontal_i_y5() {
        // Witness where Astra's priority.patch still hallucinates an illegal I placement
        // because shape.range for horizontal I includes y=5, which valid[r] drops.
        let fst = FastShapeTable::jstris_180();
        let mut search = Search::new(&fst);
        search.enable_v2_landings();
        let mut gen = FastPlaceGen::new();
        let cap: u64 = 0x0000_0890_28f4_63d;
        let hole_col: usize = 5;
        let piece = color_to_idx(crate::Color::n('I')) as u8;
        let exact = exact_cap_landings(&fst, &mut gen, cap, hole_col, piece);
        let got = search.shapes[piece as usize].landings(cap, 1u64 << hole_col);
        let legacy = Search::new(&fst).shapes[piece as usize].landings(cap, 1u64 << hole_col);
        assert_ne!(legacy, got, "this witness must distinguish V0 and V2");
        for idx in 0..4 {
            assert_eq!(
                got[idx] & !exact[idx],
                0,
                "false positive in I orientation {idx}: got={:#x}, exact={:#x}",
                got[idx],
                exact[idx]
            );
        }
    }

    /// Every landing reachable by single steps left, right, down and ordered kicks.
    fn stepwise_landings(fst: &FastShapeTable, cap: u64, hole_col: usize, piece: u8) -> [u64; 4] {
        let mut b = FastBoard::empty();
        b.rows = 12;
        b.garbage_rows = 1;
        b.data[0] = 1023 ^ (1u16 << hole_col);
        for row in 0..6 {
            b.data[row + 1] = ((cap >> (10 * row)) & 1023) as u16;
        }
        let shape = &fst.shapes[piece as usize];
        let mut seen = std::collections::HashSet::new();
        let mut todo = vec![];
        for r in 0..4 {
            for j in shape.orients[r].col_min..=shape.orients[r].col_max {
                todo.push((12i16, j, r));
            }
        }
        let mut out = [0u64; 4];
        while let Some((i, j, r)) = todo.pop() {
            if !seen.insert((i, j, r)) {
                continue;
            }
            let o = &shape.orients[r];
            if shape.intersects(&b, i - 1, j, r) {
                let (y, x) = (i + o.offset.0, j + o.offset.1);
                if (0..6).contains(&y) {
                    out[o.local_mat_idx as usize] |= 1 << (y * 10 + x);
                }
            } else {
                todo.push((i - 1, j, r));
            }
            for d in [-1, 1] {
                if !shape.intersects(&b, i, j + d, r) {
                    todo.push((i, j + d, r));
                }
            }
            for (to, kicks) in [
                ((r + 1) % 4, &o.kicks_cw[..o.n_kicks_cw as usize]),
                ((r + 3) % 4, &o.kicks_ccw[..o.n_kicks_ccw as usize]),
                ((r + 2) % 4, &o.kicks_180[..o.n_kicks_180 as usize]),
            ] {
                if let Some(&(y, x)) = kicks.iter().find(|&&(y, x)| !shape.intersects(&b, i + y, j + x, to)) {
                    todo.push((i + y, j + x, to));
                }
            }
        }
        out
    }

    #[test]
    fn mid_air_landings_match_single_steps() {
        let fst = FastShapeTable::jstris_180();
        let mut search = Search::new(&fst);
        search.enable_air();
        let mut rng: u64 = 0x1234_5678_9abc_def1;
        let mut roll = |n: u64| {
            rng ^= rng << 13;
            rng ^= rng >> 7;
            rng ^= rng << 17;
            (rng >> 33) % n
        };
        let mut resting = Search::new(&fst);
        resting.enable_v2_landings();
        let (mut total, mut missed, mut gained) = ([0; 6], [0; 6], [0; 6]);
        for _ in 0..4000 {
            let (hole, rows, dense) = (roll(10) as usize, 1 + roll(5), 2 + roll(7));
            let mut cap = 0u64;
            for y in 0..rows {
                let mut m = (0..10).fold(0, |m, x| m | ((roll(10) < dense) as u64) << x);
                if m == 1023 {
                    m ^= 1 << roll(10);
                }
                cap |= m << (10 * y);
            }
            for piece in 0..7u8 {
                let exact = stepwise_landings(&fst, cap, hole, piece);
                let got = search.shapes[piece as usize].landings(cap, 1 << hole);
                let old = resting.shapes[piece as usize].landings(cap, 1 << hole);
                // Row -1 of the search is the garbage row, row 0 of the reference.
                for r in 0..4 {
                    let want = exact[r] & ((1 << 60) - 1);
                    assert_eq!(got[r] & !want, 0, "illegal landing, cap {cap:#x} hole {hole} piece {piece}");
                    total[rows as usize] += want.count_ones();
                    missed[rows as usize] += (want & !got[r]).count_ones();
                    gained[rows as usize] += (got[r] & !old[r]).count_ones();
                }
            }
        }
        println!("missed {missed:?}, only from mid air {gained:?}, of {total:?} by cap height");
        // Taller caps lose landings that stick out of the six row window, as in every search here.
        assert_eq!(missed[..3], [0; 3]);
    }

    #[test]
    fn landings_never_hallucinates_illegal_placements_random_caps() {
        let fst = FastShapeTable::jstris_180();
        let mut search = Search::new(&fst);
        search.enable_v2_landings();
        let mut gen = FastPlaceGen::new();
        let mut rng: u64 = 0x5eed_cafe_1234_5678;
        let next_u64 = |s: &mut u64| {
            *s = s.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
            *s
        };
        for _ in 0..2000 {
            let hole_col = (next_u64(&mut rng) % 10) as usize;
            let mut cap = 0u64;
            let density = 1 + (next_u64(&mut rng) % 8) as usize;
            for row in 0..6 {
                let mut rmask = 0u64;
                for col in 0..10 {
                    if (next_u64(&mut rng) % 10) < density as u64 {
                        rmask |= 1u64 << col;
                    }
                }
                if rmask == 0x3ff {
                    rmask ^= 1u64 << (next_u64(&mut rng) % 10);
                }
                cap |= rmask << (10 * row);
            }
            for piece in 0..7u8 {
                let exact = exact_cap_landings(&fst, &mut gen, cap, hole_col, piece);
                let got = search.shapes[piece as usize].landings(cap, 1u64 << hole_col);
                for idx in 0..4 {
                    assert_eq!(
                        got[idx] & !exact[idx],
                        0,
                        "false positive for piece={piece} idx={idx} cap={cap:#017x} hole={hole_col}"
                    );
                }
            }
        }
    }
}

#[cfg(feature = "decision")]
pub mod kite;
#[cfg(feature = "exit-study")]
pub mod exit;
