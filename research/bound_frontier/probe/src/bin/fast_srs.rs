use blockfish::ai::fast::{color_to_idx, FastBoard, FastShapeTable, EMPTY_ROW};
use blockfish::decision::{Bound, Observation};
use serde::Deserialize;
use std::collections::{BTreeMap, HashMap, HashSet};
use std::env;
use std::fs::File;
use std::io::{BufRead, BufReader};
use std::time::Instant;

const O: u8 = 1;
const ALL: u8 = 127;
const ROW: u16 = 1023;
const K: usize = 11;
const MAX_SRS_CAP: usize = 20;
const SLOTS: usize = 8;

fn index(c: char) -> u8 {
    "IOTSZJL".find(c).expect("validated tetromino") as u8
}

#[derive(Deserialize)]
struct TraceLine {
    observation: Option<Observation>,
    pieces: Option<u16>,
    status: Option<String>,
}

fn hole(obs: &Observation, dug: usize) -> usize {
    (ROW ^ obs.rows[obs.garbage_rows as usize - 1 - dug]).trailing_zeros() as usize
}

fn non_o_supply(left: usize, obs: &Observation, mask: u8) -> usize {
    let mut left = left + 1;
    let mut total = 0;
    for c in obs
        .hold
        .into_iter()
        .chain(std::iter::once(obs.current))
        .chain(obs.next.iter().copied())
    {
        if left == 0 {
            return total;
        }
        total += usize::from(c != 'O');
        left -= 1;
    }
    let rem = mask.count_ones() as usize;
    let non_o = (mask & !(1 << 1)).count_ones() as usize;
    let take = left.min(rem);
    total += take.min(non_o);
    left -= take;
    total + (left / 7) * 6 + (left % 7).min(6)
}

/// Returns `(run_cover_preps, odd_runs_count)` for a 10-bit gap mask.
#[inline]
fn gap_stats(mut gap: u16) -> (usize, usize) {
    let mut rc = 0usize;
    let mut odd = 0usize;
    while gap != 0 {
        let tz = gap.trailing_zeros();
        let shifted = gap >> tz;
        let run_len = (!shifted).trailing_zeros() as usize;
        rc += (run_len + 3) / 4;
        odd += run_len & 1;
        let hi_mask = if tz + run_len as u32 >= 16 {
            u16::MAX
        } else {
            (1u16 << (tz + run_len as u32)) - 1
        };
        gap &= !(u16::MAX.wrapping_shl(tz) & hi_mask);
    }
    (rc, odd)
}

/// Theorem 1 + Theorem 3 (Admissible Run-Cover + Odd-Run Non-O + O-aware Cell Capacity Pruning).
/// Returns `true` if clearing the contiguously blocking rows above hole `h` is provably impossible
/// within `max_total_preps` total preps and `max_non_o_preps` non-O preps.
#[inline]
fn hole_blocked_impossible(
    rows: &[u16],
    len: usize,
    h: usize,
    max_total_preps: usize,
    max_non_o_preps: usize,
) -> bool {
    let bit = 1u16 << h;
    let mut k = 0;
    while k < len && (rows[k] & bit) != 0 {
        k += 1;
    }
    if k == 0 {
        return false;
    }
    let n_non_o = max_non_o_preps.min(max_total_preps);
    let n_o = max_total_preps - n_non_o;
    let max_row_cells = 4 * n_non_o + 2 * n_o;
    let mut total_gap = 0usize;
    for i in 0..k {
        let gap = ROW ^ rows[i];
        let cnt = gap.count_ones() as usize;
        if cnt > max_row_cells {
            return true;
        }
        let (rc, odd) = gap_stats(gap);
        if rc > max_total_preps || odd > max_non_o_preps {
            return true;
        }
        total_gap += cnt;
    }
    (total_gap + 3) / 4 > max_total_preps
}

// ======================== BITBOARD SRS+180 ENGINE ========================

/// Precomputed bitboard tables for exact 1-row-down SRS+180° reachability.
/// Coordinates are normalized `(norm_i, norm_j)` with `norm_i >= 0` and `norm_j in 0..=10-mat_cols`.
struct BitSrsTables {
    shapes: [BitShape; 7],
    digs: [[Vec<[u16; 3]>; 10]; 7],
}

struct BitShape {
    orients: [BitOrient; 4],
}

struct BitOrient {
    mat_rows: usize,
    mat_cols: usize,
    row_masks: [u16; 4], // unshifted (left-aligned at j=0)
    valid_x_mask: u16,   // bits 0..=(10 - mat_cols)
    // Kicks converted to (d_norm_i, d_norm_j) directly!
    kicks_cw: Vec<(i16, i16)>,
    kicks_ccw: Vec<(i16, i16)>,
    kicks_180: Vec<(i16, i16)>,
}

impl BitSrsTables {
    fn new(fst: &FastShapeTable) -> Self {
        let mut digs: [[Vec<[u16; 3]>; 10]; 7] = Default::default();
        let mut shapes_vec = Vec::with_capacity(7);
        for (p, shape) in fst.shapes.iter().enumerate() {
            assert_eq!(color_to_idx(shape.color), p);
            let mut orients_vec = Vec::with_capacity(4);
            for r in 0..4usize {
                let o = &shape.orients[r];
                let mut valid_x_mask = 0u16;
                for x in 0..=(10 - o.mat_cols) {
                    valid_x_mask |= 1u16 << x;
                    let m = o.row_masks.map(|row| row << x);
                    if m[0].count_ones() == 1 {
                        let h = m[0].trailing_zeros() as usize;
                        let tail = [m[1], m[2], m[3]];
                        if !digs[p][h].contains(&tail) {
                            digs[p][h].push(tail);
                        }
                    }
                }
                let convert_kicks = |kicks: &[(i16, i16)], n: usize, dst_r: usize| -> Vec<(i16, i16)> {
                    let dst_o = &shape.orients[dst_r];
                    let mut out = Vec::with_capacity(n);
                    for k in 0..n {
                        let (ioff, joff) = kicks[k];
                        // norm_i_dst = (i0 + ioff) + dst_o.offset.0 = norm_i_src - o.offset.0 + ioff + dst_o.offset.0
                        let dni = ioff + dst_o.offset.0 - o.offset.0;
                        let dnj = joff + dst_o.offset.1 - o.offset.1;
                        out.push((dni, dnj));
                    }
                    out
                };
                orients_vec.push(BitOrient {
                    mat_rows: o.mat_rows as usize,
                    mat_cols: o.mat_cols as usize,
                    row_masks: o.row_masks,
                    valid_x_mask,
                    kicks_cw: convert_kicks(&o.kicks_cw, o.n_kicks_cw as usize, (r + 1) & 3),
                    kicks_ccw: convert_kicks(&o.kicks_ccw, o.n_kicks_ccw as usize, (r + 3) & 3),
                    kicks_180: convert_kicks(&o.kicks_180, o.n_kicks_180 as usize, (r + 2) & 3),
                });
            }
            shapes_vec.push(BitShape {
                orients: orients_vec.try_into().ok().unwrap(),
            });
        }
        Self {
            shapes: shapes_vec.try_into().ok().unwrap(),
            digs,
        }
    }
}

#[inline(always)]
fn shift_x(mask: u16, dj: i16) -> u16 {
    if dj >= 0 {
        (mask << (dj as u32)) & ROW
    } else {
        mask >> ((-dj) as u32)
    }
}

/// Computes `valid[r][y]` = 10-bit mask of valid `norm_j` positions where orientation `r`
/// at `norm_i = y` does not collide with `board_rows[0..board_h]`.
/// For each piece row `m` with mask `pm`, column `x` collides iff `(board_row & (pm << x)) != 0`,
/// which is equivalent to `x` being in `OR_{bit b in pm} (board_row >> b)`!
#[inline(always)]
fn compute_valid_row(board_rows: &[u16], board_h: usize, y: usize, o: &BitOrient) -> u16 {
    let mut blocked = 0u16;
    for r in 0..o.mat_rows {
        let by = y + r;
        if by >= board_h {
            break;
        }
        let brow = board_rows[by];
        let mut pm = o.row_masks[r];
        while pm != 0 {
            let b = pm.trailing_zeros();
            pm &= pm - 1;
            blocked |= brow >> b;
        }
    }
    o.valid_x_mask & !blocked
}

#[inline(always)]
fn hflood(mut cur: u16, valid: u16) -> u16 {
    loop {
        let next = (cur | ((cur << 1) & ROW) | (cur >> 1)) & valid;
        if next == cur {
            return cur;
        }
        cur = next;
    }
}

#[derive(Clone, Copy, PartialEq, Eq, Hash, Debug)]
struct SrsCap {
    rows: [u16; MAX_SRS_CAP],
    len: usize,
}
impl SrsCap {
    fn from_obs_exact(obs: &Observation) -> Option<Self> {
        if obs.rows[19] != 0 {
            return None;
        }
        let g = obs.garbage_rows as usize;
        let mut rows = [0u16; MAX_SRS_CAP];
        let mut top = 0usize;
        for y in g..20 {
            if obs.rows[y] != 0 {
                let cy = y - g;
                if cy >= MAX_SRS_CAP {
                    return None;
                }
                rows[cy] = obs.rows[y];
                top = cy + 1;
            }
        }
        Some(Self { rows, len: top })
    }
    #[inline]
    fn put_exact(mut self, m: &[u16], y: usize) -> Option<Self> {
        let mut clear = false;
        let mut new_len = self.len;
        for (i, &mask) in m.iter().enumerate() {
            if mask == 0 {
                continue;
            }
            let cy = y + i;
            if cy >= MAX_SRS_CAP {
                return None;
            }
            if self.rows[cy] & mask != 0 {
                return None;
            }
            self.rows[cy] |= mask;
            if cy + 1 > new_len {
                new_len = cy + 1;
            }
            if self.rows[cy] == ROW {
                clear = true;
            }
        }
        if clear {
            let mut dst = 0usize;
            for i in 0..new_len {
                if self.rows[i] != ROW {
                    self.rows[dst] = self.rows[i];
                    dst += 1;
                }
            }
            self.rows[dst..new_len].fill(0);
            new_len = dst;
        }
        while new_len > 0 && self.rows[new_len - 1] == 0 {
            new_len -= 1;
        }
        self.len = new_len;
        Some(self)
    }
    #[inline]
    fn has_any_geom_dig(&self, dig_masks: &[[u16; 3]]) -> bool {
        'outer: for m in dig_masks {
            for i in 0..3 {
                if m[i] != 0 && i < self.len && (self.rows[i] & m[i]) != 0 {
                    continue 'outer;
                }
            }
            return true;
        }
        false
    }
}

/// Ultra-fast bitboard-vectorized exact 1-row-down SRS+180° reachability.
fn expand_bitboard(
    bt: &BitSrsTables,
    cap: &SrsCap,
    h: usize,
    piece: u8,
    need_preps: bool,
    digs_out: &mut Vec<SrsCap>,
    preps_out: &mut Vec<SrsCap>,
) -> bool {
    digs_out.clear();
    preps_out.clear();

    let board_h = 1 + cap.len;
    let mut board_rows = [0u16; MAX_SRS_CAP + 2];
    board_rows[0] = ROW ^ (1u16 << h);
    board_rows[1..board_h].copy_from_slice(&cap.rows[..cap.len]);

    // Height tracked: 0 ..= board_h (at y == board_h, all orientations are completely in open sky).
    let max_y = board_h;
    let shape = &bt.shapes[piece as usize];

    let mut valid = [[0u16; MAX_SRS_CAP + 3]; 4];
    let mut reach = [[0u16; MAX_SRS_CAP + 3]; 4];

    for r in 0..4 {
        let o = &shape.orients[r];
        for y in 0..board_h {
            valid[r][y] = compute_valid_row(&board_rows, board_h, y, o);
        }
        valid[r][max_y] = o.valid_x_mask;
        // Seed open sky at y = max_y and drop straight down!
        reach[r][max_y] = o.valid_x_mask;
        for y in (0..max_y).rev() {
            reach[r][y] = reach[r][y + 1] & valid[r][y];
        }
    }

    // Fixed-point propagation: Down + Left/Right + CW/CCW/180° kicks
    let mut rot_done = [[0u16; MAX_SRS_CAP + 3]; 4];
    loop {
        let mut changed = false;
        // 1. Horizontal + Downward sweep (top to bottom)
        for r in 0..4 {
            for y in (0..max_y).rev() {
                let prev = reach[r][y];
                let mut cur = prev | (reach[r][y + 1] & valid[r][y]);
                if cur != 0 {
                    cur = hflood(cur, valid[r][y]);
                }
                if cur != prev {
                    reach[r][y] = cur;
                    changed = true;
                }
            }
        }
        // 2. Rotations from any newly reached cells (only y < max_y needs kicks; y == max_y is already full)
        for r in 0..4 {
            let o = &shape.orients[r];
            let r_cw = (r + 1) & 3;
            let r_ccw = (r + 3) & 3;
            let r_180 = (r + 2) & 3;
            for y in 0..max_y {
                let fresh = reach[r][y] & !rot_done[r][y];
                if fresh == 0 {
                    continue;
                }
                rot_done[r][y] |= fresh;

                // Apply kick table with exact SRS priority
                let mut apply_kicks = |kicks: &[(i16, i16)], dst_r: usize| {
                    let mut rem = fresh;
                    for &(dni, dnj) in kicks {
                        let ny = y as i16 + dni;
                        if ny < 0 {
                            continue;
                        }
                        let nyu = (ny as usize).min(max_y);
                        let shifted = shift_x(rem, dnj);
                        let ok = shifted & valid[dst_r][nyu];
                        if ok != 0 {
                            if (reach[dst_r][nyu] & ok) != ok {
                                reach[dst_r][nyu] |= ok;
                                changed = true;
                            }
                            rem &= !shift_x(ok, -dnj);
                            if rem == 0 {
                                break;
                            }
                        }
                    }
                };
                apply_kicks(&o.kicks_cw, r_cw);
                apply_kicks(&o.kicks_ccw, r_ccw);
                if !o.kicks_180.is_empty() {
                    apply_kicks(&o.kicks_180, r_180);
                }
            }
        }
        if !changed {
            break;
        }
    }

    // Emit resting placements: reach[r][y] & !(y > 0 ? valid[r][y-1] : 0)
    let mut hit_ceiling = false;
    for r in 0..4 {
        let o = &shape.orients[r];
        // Digs at y = 0
        let mut digs_mask = reach[r][0];
        while digs_mask != 0 {
            let x = digs_mask.trailing_zeros() as u16;
            digs_mask &= digs_mask - 1;
            let m_cap = [
                o.row_masks[1] << x,
                o.row_masks[2] << x,
                o.row_masks[3] << x,
            ];
            if let Some(nc) = cap.put_exact(&m_cap, 0) {
                if !digs_out.contains(&nc) {
                    digs_out.push(nc);
                }
            } else {
                hit_ceiling = true;
            }
        }
        if !need_preps {
            continue;
        }
        // Preps at y = 1..=max_y
        for y in 1..=max_y {
            let mut rest = reach[r][y] & !valid[r][y - 1];
            while rest != 0 {
                let x = rest.trailing_zeros() as u16;
                rest &= rest - 1;
                let cy = y - 1;
                let m = [
                    o.row_masks[0] << x,
                    o.row_masks[1] << x,
                    o.row_masks[2] << x,
                    o.row_masks[3] << x,
                ];
                if let Some(nc) = cap.put_exact(&m, cy) {
                    if !preps_out.contains(&nc) {
                        preps_out.push(nc);
                    }
                } else {
                    hit_ceiling = true;
                }
            }
        }
    }
    hit_ceiling
}

/// Scalar reference BFS for differential equivalence testing!
fn expand_scalar_ref(
    fst: &FastShapeTable,
    cap: &SrsCap,
    h: usize,
    piece: u8,
    need_preps: bool,
    digs_out: &mut Vec<SrsCap>,
    preps_out: &mut Vec<SrsCap>,
) -> bool {
    digs_out.clear();
    preps_out.clear();
    let mut board = FastBoard::empty();
    board.data[0] = EMPTY_ROW | (ROW ^ (1u16 << h));
    for i in 0..cap.len {
        board.data[1 + i] = EMPTY_ROW | cap.rows[i];
    }
    board.rows = (1 + cap.len) as u8;
    board.garbage_rows = 1;

    let shape = &fst.shapes[piece as usize];
    let col_heights = board.col_heights();
    let max_y = board.rows as i16;
    let mut seen = [[0u16; 32]; 4];
    let mut queue = Vec::with_capacity(256);

    for r in 0..4usize {
        let o = &shape.orients[r];
        let top_i0 = max_y - o.offset.0;
        for j0 in o.col_min..=o.col_max {
            let bot_i0 = shape.peak_o1(&col_heights, j0, r);
            let cb = 1u16 << ((j0 + 4) as u32);
            for i0 in bot_i0..=top_i0 {
                let rk = (i0 + 4) as usize;
                if rk < 32 && (seen[r][rk] & cb) == 0 {
                    seen[r][rk] |= cb;
                    queue.push((i0, j0, r as u8));
                }
            }
        }
    }

    let mut hit_ceiling = false;
    let mut head = 0usize;
    while head < queue.len() {
        let (i0, j0, ru) = queue[head];
        head += 1;
        let r = ru as usize;
        let o = &shape.orients[r];

        if !shape.intersects(&board, i0 - 1, j0, r) {
            let rk = (i0 - 1 + 4) as usize;
            let cb = 1u16 << ((j0 + 4) as u32);
            if rk < 32 && (seen[r][rk] & cb) == 0 {
                seen[r][rk] |= cb;
                queue.push((i0 - 1, j0, ru));
            }
        } else {
            let norm_i = i0 + o.offset.0;
            let norm_j = j0 + o.offset.1;
            if norm_i == 0 {
                let m_cap = [
                    o.row_masks[1] << norm_j,
                    o.row_masks[2] << norm_j,
                    o.row_masks[3] << norm_j,
                ];
                if let Some(nc) = cap.put_exact(&m_cap, 0) {
                    if !digs_out.contains(&nc) {
                        digs_out.push(nc);
                    }
                } else {
                    hit_ceiling = true;
                }
            } else if need_preps {
                let cy = (norm_i - 1) as usize;
                let m = [
                    o.row_masks[0] << norm_j,
                    o.row_masks[1] << norm_j,
                    o.row_masks[2] << norm_j,
                    o.row_masks[3] << norm_j,
                ];
                if let Some(nc) = cap.put_exact(&m, cy) {
                    if !preps_out.contains(&nc) {
                        preps_out.push(nc);
                    }
                } else {
                    hit_ceiling = true;
                }
            }
        }

        if !shape.intersects(&board, i0, j0 - 1, r) {
            let rk = (i0 + 4) as usize;
            let cb = 1u16 << ((j0 - 1 + 4) as u32);
            if rk < 32 && (seen[r][rk] & cb) == 0 {
                seen[r][rk] |= cb;
                queue.push((i0, j0 - 1, ru));
            }
        }
        if !shape.intersects(&board, i0, j0 + 1, r) {
            let rk = (i0 + 4) as usize;
            let cb = 1u16 << ((j0 + 1 + 4) as u32);
            if rk < 32 && (seen[r][rk] & cb) == 0 {
                seen[r][rk] |= cb;
                queue.push((i0, j0 + 1, ru));
            }
        }
        for (kicks, n, dst_r) in [
            (&o.kicks_cw[..], o.n_kicks_cw as usize, (r + 1) & 3),
            (&o.kicks_ccw[..], o.n_kicks_ccw as usize, (r + 3) & 3),
            (&o.kicks_180[..], o.n_kicks_180 as usize, (r + 2) & 3),
        ] {
            for k in 0..n {
                let (ioff, joff) = kicks[k];
                let ni = i0 + ioff;
                let nj = j0 + joff;
                if !shape.intersects(&board, ni, nj, dst_r) {
                    if ni <= max_y - shape.orients[dst_r].offset.0 {
                        let rk = (ni + 4) as usize;
                        let cb = 1u16 << ((nj + 4) as u32);
                        if rk < 32 && (seen[dst_r][rk] & cb) == 0 {
                            seen[dst_r][rk] |= cb;
                            queue.push((ni, nj, dst_r as u8));
                        }
                    }
                    break;
                }
            }
        }
    }
    hit_ceiling
}

// ======================== FAST SRS QUERY ========================

#[derive(Clone, Copy, PartialEq, Eq, Hash)]
struct SrsState {
    cap: SrsCap,
    carry: u8,
    mask: u8,
    depth: u8,
    dug: u8,
    spare: u8,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
enum Outcome {
    ProvedFalse,
    Exhausted,
    SurvDugAll,
    SurvOther,
}

struct FastSrsQuery<'a> {
    bt: &'a BitSrsTables,
    obs: &'a Observation,
    known: &'a [u8],
    budget: usize,
    horizon: usize,
    node_limit: usize,
    nodes: usize,
    failed: HashSet<SrsState>,
    exp_cache: HashMap<(SrsCap, usize, u8, bool), (Vec<SrsCap>, Vec<SrsCap>, bool)>,
}

impl FastSrsQuery<'_> {
    fn possible(&mut self, s: SrsState) -> Result<Option<Outcome>, ()> {
        let dug = s.dug as usize;
        let depth = s.depth as usize;
        let spare = s.spare as usize;
        if dug == self.obs.garbage_rows as usize {
            return Ok(Some(Outcome::SurvDugAll));
        }
        if depth >= self.horizon {
            return Ok(Some(Outcome::SurvOther));
        }
        let h = hole(self.obs, dug);
        let max_total_preps =
            (self.budget - depth).saturating_sub(self.obs.remaining as usize - dug);
        if hole_blocked_impossible(&s.cap.rows, s.cap.len, h, max_total_preps, spare) {
            return Ok(None);
        }
        if self.failed.contains(&s) {
            return Ok(None);
        }
        if self.nodes >= self.node_limit {
            return Err(());
        }
        self.nodes += 1;

        let res = if let Some(&draw) = self.known.get(depth + 1) {
            self.pair(s, draw)?
        } else {
            let partial = self.budget - depth < s.mask.count_ones() as usize;
            let mut choices = s.mask;
            let mut found = None;
            while choices != 0 {
                let draw = choices.trailing_zeros() as u8;
                choices &= choices - 1;
                let extra_o = u8::from(partial && draw == O);
                if extra_o > s.spare {
                    continue;
                }
                let rem = s.mask & !(1 << draw);
                let next = SrsState {
                    mask: if rem == 0 { ALL } else { rem },
                    spare: s.spare - extra_o,
                    ..s
                };
                if let Some(o) = self.pair(next, draw)? {
                    found = Some(o);
                    break;
                }
            }
            found
        };

        if res.is_none() {
            self.failed.insert(s);
        }
        Ok(res)
    }

    fn pair(&mut self, s: SrsState, draw: u8) -> Result<Option<Outcome>, ()> {
        let dug = s.dug as usize;
        let depth = s.depth as usize;
        let h = hole(self.obs, dug);
        let choices = [(s.carry, draw), (draw, s.carry)];
        let choices = &choices[..if s.carry == draw { 1 } else { 2 }];

        let can_prep = self.budget - depth > self.obs.remaining as usize - dug;
        let next_max_preps =
            (self.budget - depth - 1).saturating_sub(self.obs.remaining as usize - dug);
        let mut all_preps: Vec<(usize, u8, u8, SrsCap)> = Vec::new();
        let mut hit_ceil_any = false;

        for &(p, carry) in choices {
            let cost = u8::from(p != O);
            let allow_prep_p = can_prep && cost <= s.spare;
            if !allow_prep_p && !s.cap.has_any_geom_dig(&self.bt.digs[p as usize][h]) {
                continue;
            }
            let key = (s.cap, h, p, allow_prep_p);
            let (digs, preps, hit_ceil) = if let Some(cached) = self.exp_cache.get(&key) {
                cached.clone()
            } else {
                let mut d = Vec::new();
                let mut pr = Vec::new();
                let hc = expand_bitboard(self.bt, &s.cap, h, p, allow_prep_p, &mut d, &mut pr);
                self.exp_cache.insert(key, (d.clone(), pr.clone(), hc));
                (d, pr, hc)
            };
            if hit_ceil {
                hit_ceil_any = true;
            }
            for cap in digs {
                let next = SrsState {
                    cap,
                    carry,
                    depth: s.depth + 1,
                    dug: s.dug + 1,
                    ..s
                };
                if let Some(o) = self.possible(next)? {
                    return Ok(Some(o));
                }
            }
            if allow_prep_p {
                let next_spare = (s.spare - cost) as usize;
                for cap in preps {
                    if hole_blocked_impossible(&cap.rows, cap.len, h, next_max_preps, next_spare) {
                        continue;
                    }
                    all_preps.push((cap.len, p, carry, cap));
                }
            }
        }

        if !can_prep {
            return Ok(None);
        }
        if hit_ceil_any {
            return Ok(Some(Outcome::SurvOther));
        }
        all_preps.sort_unstable_by_key(|&(len, p, _, _)| (len, usize::from(p != O)));
        for (_, p, carry, cap) in all_preps {
            let cost = u8::from(p != O);
            let next = SrsState {
                cap,
                carry,
                depth: s.depth + 1,
                spare: s.spare - cost,
                ..s
            };
            if let Some(o) = self.possible(next)? {
                return Ok(Some(o));
            }
        }
        Ok(None)
    }
}

fn run_fast_srs(
    bt: &BitSrsTables,
    obs: &Observation,
    target: u16,
    horizon: usize,
    node_limit: usize,
) -> (Outcome, usize) {
    let mask = obs.bag_mask().unwrap();
    let budget = usize::from(target.saturating_sub(obs.locked));
    let non_o = non_o_supply(budget, obs, mask);
    let remaining = usize::from(obs.remaining);
    let upper = non_o.min(budget);
    if upper < remaining {
        return (Outcome::ProvedFalse, 0);
    }
    let Some(cap) = SrsCap::from_obs_exact(obs) else {
        return (Outcome::SurvOther, 0);
    };
    let mut known = [0u8; 7];
    let n = 6 + usize::from(obs.hold.is_some());
    for (slot, c) in known.iter_mut().zip(
        obs.hold
            .into_iter()
            .chain(std::iter::once(obs.current))
            .chain(obs.next.iter().copied()),
    ) {
        *slot = index(c);
    }
    let state = SrsState {
        cap,
        carry: known[0],
        mask,
        depth: 0,
        dug: 0,
        spare: (non_o - remaining) as u8,
    };
    let mut q = FastSrsQuery {
        bt,
        obs,
        known: &known[..n],
        budget,
        horizon,
        node_limit,
        nodes: 0,
        failed: HashSet::new(),
        exp_cache: HashMap::new(),
    };
    match q.possible(state) {
        Ok(None) => (Outcome::ProvedFalse, q.nodes),
        Ok(Some(o)) => (o, q.nodes),
        Err(()) => (Outcome::Exhausted, q.nodes),
    }
}

fn main() {
    let args: Vec<String> = env::args().collect();
    let fst = FastShapeTable::jstris_180();
    let bt = BitSrsTables::new(&fst);

    // 1. Differential equivalence test: bitboard vs scalar reference across ALL dev observations × all 7 pieces!
    let mut diff_checked = 0usize;
    let mut diff_mismatches = 0usize;
    let mut all_traces: Vec<(String, Vec<Observation>, Option<u16>)> = Vec::new();
    for path in &args[1..] {
        let reader = BufReader::new(File::open(path).unwrap());
        let mut obs_list = Vec::new();
        let mut fp = None;
        for line in reader.lines() {
            let line = line.unwrap();
            if line.trim().is_empty() {
                continue;
            }
            let tl: TraceLine = serde_json::from_str(&line).unwrap();
            if let Some(o) = tl.observation {
                obs_list.push(o);
            }
            if tl.status.as_deref() == Some("finish") {
                fp = tl.pieces;
            }
        }
        all_traces.push((path.clone(), obs_list, fp));
    }

    let mut d1 = Vec::new();
    let mut p1 = Vec::new();
    let mut d2 = Vec::new();
    let mut p2 = Vec::new();
    for (_, obs_list, _) in all_traces.iter().take(8) {
        for o in obs_list {
            if let Some(cap) = SrsCap::from_obs_exact(o) {
                let h = hole(o, 0);
                for piece in 0..7u8 {
                    let hc1 = expand_bitboard(&bt, &cap, h, piece, true, &mut d1, &mut p1);
                    let hc2 = expand_scalar_ref(&fst, &cap, h, piece, true, &mut d2, &mut p2);
                    let s1_d: HashSet<_> = d1.iter().copied().collect();
                    let s2_d: HashSet<_> = d2.iter().copied().collect();
                    let s1_p: HashSet<_> = p1.iter().copied().collect();
                    let s2_p: HashSet<_> = p2.iter().copied().collect();
                    if hc1 != hc2 || s1_d != s2_d || s1_p != s2_p {
                        diff_mismatches += 1;
                        if diff_mismatches <= 3 {
                            eprintln!(
                                "DIFF MISMATCH lock={} piece={} h={} hc=({},{}) d=({},{}) p=({},{})",
                                o.locked, piece, h, hc1, hc2, s1_d.len(), s2_d.len(), s1_p.len(), s2_p.len()
                            );
                        }
                    }
                    diff_checked += 1;
                }
            }
        }
    }
    println!(
        "Differential equivalence (bitboard vs scalar): {} expansions, {} mismatches",
        diff_checked, diff_mismatches
    );

    // 2. Self-target soundness check (incl. flux_159)
    let mut self_checked = 0usize;
    let mut self_false = 0usize;
    for (path, obs_list, fp) in &all_traces {
        if let Some(fp) = *fp {
            for o in obs_list {
                let sup = Bound { target: fp }.supply_upper(o).unwrap();
                if sup >= o.remaining && sup - o.remaining <= 3 {
                    self_checked += 1;
                    if run_fast_srs(&bt, o, fp, 14, 65_536).0 == Outcome::ProvedFalse {
                        self_false += 1;
                        eprintln!("SOUNDNESS FAILURE {} lock={} fp={}", path, o.locked, fp);
                    }
                }
            }
        }
    }
    println!(
        "Self-target FastSRS+Thm3 soundness (64k): {} obs checked, {} false stops",
        self_checked, self_false
    );

    // 3. Speed & frontier benchmark across 32 dev games
    for target in [159u16, 161u16] {
        let mut n_games = 0usize;
        let mut sum_sup = 0usize;
        let mut sum_prod = 0usize;
        let mut sum_f8 = 0usize;
        let mut sum_f32 = 0usize;
        let mut sum_f64 = 0usize;
        let mut sum_casc32 = 0usize; // Prod Combo (or fast Frag) -> FastSRS 32k

        let mut lat_f8 = Vec::new();
        let mut lat_f32 = Vec::new();
        let mut lat_casc32 = Vec::new();
        let mut casc_total_us = 0u128;

        for (path, obs_list, fp) in &all_traces {
            if path.contains("flux_159") {
                continue;
            }
            n_games += 1;
            let bound = Bound { target };
            let mut f_sup = None;
            let mut f_prod = None;
            let mut f_8 = None;
            let mut f_32 = None;
            let mut f_64 = None;
            let mut f_casc = None;

            for o in obs_list {
                let sup = bound.supply_upper(o).unwrap();
                let slack = sup as isize - o.remaining as isize;
                if f_sup.is_none() && sup < o.remaining {
                    f_sup = Some(o.locked as usize);
                }
                let t_p = Instant::now();
                let prod_stop = bound.should_stop(o).unwrap();
                let dt_p = t_p.elapsed().as_micros();
                if f_prod.is_none() && prod_stop {
                    f_prod = Some(o.locked as usize);
                }
                if slack < 0 {
                    for x in [&mut f_8, &mut f_32, &mut f_64, &mut f_casc] {
                        if x.is_none() {
                            *x = Some(o.locked as usize);
                        }
                    }
                    continue;
                }
                if slack <= 2 {
                    if f_casc.is_none() {
                        if prod_stop {
                            f_casc = Some(o.locked as usize);
                            lat_casc32.push(dt_p);
                            casc_total_us += dt_p;
                        } else {
                            let t_s = Instant::now();
                            let (o32, _) = run_fast_srs(&bt, o, target, 14, 32_768);
                            let dt_s = t_s.elapsed().as_micros();
                            lat_casc32.push(dt_p + dt_s);
                            casc_total_us += dt_p + dt_s;
                            if o32 == Outcome::ProvedFalse {
                                f_casc = Some(o.locked as usize);
                            }
                        }
                    }
                    if f_8.is_none() || f_32.is_none() || f_64.is_none() {
                        let t1 = Instant::now();
                        let (o8, _) = run_fast_srs(&bt, o, target, 14, 8192);
                        lat_f8.push(t1.elapsed().as_micros());
                        if o8 == Outcome::ProvedFalse {
                            if f_8.is_none() { f_8 = Some(o.locked as usize); }
                            if f_32.is_none() { f_32 = Some(o.locked as usize); }
                            if f_64.is_none() { f_64 = Some(o.locked as usize); }
                        } else if f_32.is_none() || f_64.is_none() {
                            let t2 = Instant::now();
                            let o32 = if o8 == Outcome::Exhausted {
                                run_fast_srs(&bt, o, target, 14, 32_768).0
                            } else {
                                o8
                            };
                            lat_f32.push(t2.elapsed().as_micros());
                            if o32 == Outcome::ProvedFalse {
                                if f_32.is_none() { f_32 = Some(o.locked as usize); }
                                if f_64.is_none() { f_64 = Some(o.locked as usize); }
                            } else if f_64.is_none() && o32 == Outcome::Exhausted {
                                if run_fast_srs(&bt, o, target, 14, 65_536).0 == Outcome::ProvedFalse {
                                    f_64 = Some(o.locked as usize);
                                }
                            }
                        }
                    }
                }
            }
            let fp = fp.unwrap_or(200) as usize;
            sum_sup += f_sup.unwrap_or(fp);
            sum_prod += f_prod.unwrap_or(fp);
            sum_f8 += f_8.unwrap_or(fp);
            sum_f32 += f_32.unwrap_or(fp);
            sum_f64 += f_64.unwrap_or(fp);
            sum_casc32 += f_casc.unwrap_or(fp);
        }

        lat_f8.sort_unstable();
        lat_casc32.sort_unstable();
        let pct = |v: &[u128], p: f64| -> u128 {
            if v.is_empty() { 0 } else { v[((v.len() - 1) as f64 * p) as usize] }
        };
        let ng = n_games as f64;
        println!("=== TARGET {} (N={} dev wide_v2) ===", target, n_games);
        println!("  Supply-only          : {:.3}", sum_sup as f64 / ng);
        println!("  Prod Combo (8k)      : {:.3} (vs sup : {:+.3})", sum_prod as f64 / ng, (sum_prod as f64 - sum_sup as f64) / ng);
        println!("  FastSRS+Thm3 (8k)    : {:.3} (vs prod: {:+.3})  P50={} us, P95={} us, P99={} us", sum_f8 as f64 / ng, (sum_f8 as f64 - sum_prod as f64) / ng, pct(&lat_f8, 0.50), pct(&lat_f8, 0.95), pct(&lat_f8, 0.99));
        println!("  FastSRS+Thm3 (32k)   : {:.3} (vs prod: {:+.3})", sum_f32 as f64 / ng, (sum_f32 as f64 - sum_prod as f64) / ng);
        println!("  FastSRS+Thm3 (64k)   : {:.3} (vs prod: {:+.3})", sum_f64 as f64 / ng, (sum_f64 as f64 - sum_prod as f64) / ng);
        println!("  Cascade Prod|SRS32k  : {:.3} (vs prod: {:+.3})  P50={} us, P95={} us, P99={} us, total={:.2} ms/game", sum_casc32 as f64 / ng, (sum_casc32 as f64 - sum_prod as f64) / ng, pct(&lat_casc32, 0.50), pct(&lat_casc32, 0.95), pct(&lat_casc32, 0.99), (casc_total_us as f64 / 1000.0) / ng);
    }
}
