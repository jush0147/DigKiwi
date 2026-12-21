use blockfish::ai::fast::{color_to_idx, FastBoard, FastShapeTable, EMPTY_ROW};
use blockfish::decision::{Bound, Observation};
use serde::Deserialize;
use std::collections::{HashMap, HashSet};
use std::env;
use std::fs::File;
use std::hash::{BuildHasherDefault, Hasher};
use std::io::{BufRead, BufReader};

const O: u8 = 1;
const ALL: u8 = 127;
const ROW: u16 = 1023;
const MAX_SRS_CAP: usize = 20;

fn index(c: char) -> u8 {
    "IOTSZJL".find(c).expect("validated tetromino") as u8
}

#[derive(Default)]
struct FxHasher(u64);
impl Hasher for FxHasher {
    #[inline(always)]
    fn finish(&self) -> u64 { self.0 }
    #[inline(always)]
    fn write(&mut self, bytes: &[u8]) {
        let mut h = self.0;
        let mut chunks = bytes.chunks_exact(8);
        for c in &mut chunks {
            let v = u64::from_ne_bytes(c.try_into().unwrap());
            h = (h.rotate_left(5) ^ v).wrapping_mul(0x517cc1b727220a95);
        }
        for &b in chunks.remainder() {
            h = (h.rotate_left(5) ^ (b as u64)).wrapping_mul(0x517cc1b727220a95);
        }
        self.0 = h;
    }
    #[inline(always)]
    fn write_u16(&mut self, i: u16) {
        self.0 = (self.0.rotate_left(5) ^ (i as u64)).wrapping_mul(0x517cc1b727220a95);
    }
    #[inline(always)]
    fn write_u8(&mut self, i: u8) {
        self.0 = (self.0.rotate_left(5) ^ (i as u64)).wrapping_mul(0x517cc1b727220a95);
    }
}
type FxHashSet<T> = HashSet<T, BuildHasherDefault<FxHasher>>;
type FxHashMap<K, V> = HashMap<K, V, BuildHasherDefault<FxHasher>>;

#[inline(always)]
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

#[inline(always)]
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

struct BitSrsTables {
    shapes: [BitShape; 7],
    digs: [[Vec<[u16; 3]>; 10]; 7],
}
struct BitShape { orients: [BitOrient; 4] }
struct BitOrient {
    mat_rows: usize,
    row_masks: [u16; 4],
    valid_x_mask: u16,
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
                        let dni = ioff + dst_o.offset.0 - o.offset.0;
                        let dnj = joff + dst_o.offset.1 - o.offset.1;
                        out.push((dni, dnj));
                    }
                    out
                };
                orients_vec.push(BitOrient {
                    mat_rows: o.mat_rows as usize,
                    row_masks: o.row_masks,
                    valid_x_mask,
                    kicks_cw: convert_kicks(&o.kicks_cw, o.n_kicks_cw as usize, (r + 1) & 3),
                    kicks_ccw: convert_kicks(&o.kicks_ccw, o.n_kicks_ccw as usize, (r + 3) & 3),
                    kicks_180: convert_kicks(&o.kicks_180, o.n_kicks_180 as usize, (r + 2) & 3),
                });
            }
            shapes_vec.push(BitShape { orients: orients_vec.try_into().ok().unwrap() });
        }
        Self { shapes: shapes_vec.try_into().ok().unwrap(), digs }
    }
}

#[inline(always)]
fn shift_x(mask: u16, dj: i16) -> u16 {
    if dj >= 0 { (mask << (dj as u32)) & ROW } else { mask >> ((-dj) as u32) }
}

#[inline(always)]
fn compute_valid_row(board_rows: &[u16], board_h: usize, y: usize, o: &BitOrient) -> u16 {
    let mut blocked = 0u16;
    for r in 0..o.mat_rows {
        let by = y + r;
        if by >= board_h { break; }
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
        if next == cur { return cur; }
        cur = next;
    }
}

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
struct SrsCap { rows: [u16; MAX_SRS_CAP], len: u8 }
impl std::hash::Hash for SrsCap {
    #[inline(always)]
    fn hash<H: Hasher>(&self, state: &mut H) {
        state.write_u8(self.len);
        for i in 0..self.len as usize { state.write_u16(self.rows[i]); }
    }
}
impl SrsCap {
    fn from_obs_exact(obs: &Observation) -> Option<Self> {
        if obs.rows[19] != 0 { return None; }
        let g = obs.garbage_rows as usize;
        let mut rows = [0u16; MAX_SRS_CAP];
        let mut top = 0usize;
        for y in g..20 {
            if obs.rows[y] != 0 {
                let cy = y - g;
                if cy >= MAX_SRS_CAP { return None; }
                rows[cy] = obs.rows[y];
                top = cy + 1;
            }
        }
        Some(Self { rows, len: top as u8 })
    }
    fn put_exact(mut self, m: &[u16], y: usize) -> Option<Self> {
        let mut clear = false;
        let mut new_len = self.len as usize;
        for (i, &mask) in m.iter().enumerate() {
            if mask == 0 { continue; }
            let cy = y + i;
            if cy >= MAX_SRS_CAP { return None; }
            if self.rows[cy] & mask != 0 { return None; }
            self.rows[cy] |= mask;
            if cy + 1 > new_len { new_len = cy + 1; }
            if self.rows[cy] == ROW { clear = true; }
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
        while new_len > 0 && self.rows[new_len - 1] == 0 { new_len -= 1; }
        self.len = new_len as u8;
        Some(self)
    }
    fn has_any_geom_dig(&self, dig_masks: &[[u16; 3]]) -> bool {
        let len = self.len as usize;
        'outer: for m in dig_masks {
            for i in 0..3 {
                if m[i] != 0 && i < len && (self.rows[i] & m[i]) != 0 { continue 'outer; }
            }
            return true;
        }
        false
    }
}

fn expand_bitboard_into_arena(
    bt: &BitSrsTables,
    cap: &SrsCap,
    h: usize,
    piece: u8,
    need_preps: bool,
    arena: &mut Vec<SrsCap>,
) -> (u32, u32, u32, u32, bool) {
    let cap_len = cap.len as usize;
    let board_h = 1 + cap_len;
    let mut board_rows = [0u16; MAX_SRS_CAP + 2];
    board_rows[0] = ROW ^ (1u16 << h);
    board_rows[1..board_h].copy_from_slice(&cap.rows[..cap_len]);

    let max_y = board_h;
    let shape = &bt.shapes[piece as usize];
    let mut valid = [[0u16; MAX_SRS_CAP + 3]; 4];
    let mut reach = [[0u16; MAX_SRS_CAP + 3]; 4];

    for r in 0..4 {
        let o = &shape.orients[r];
        for y in 0..board_h { valid[r][y] = compute_valid_row(&board_rows, board_h, y, o); }
        valid[r][max_y] = o.valid_x_mask;
        reach[r][max_y] = o.valid_x_mask;
        for y in (0..max_y).rev() { reach[r][y] = reach[r][y + 1] & valid[r][y]; }
    }

    let mut rot_done = [[0u16; MAX_SRS_CAP + 3]; 4];
    loop {
        let mut changed = false;
        for r in 0..4 {
            for y in (0..max_y).rev() {
                let prev = reach[r][y];
                let mut cur = prev | (reach[r][y + 1] & valid[r][y]);
                if cur != 0 { cur = hflood(cur, valid[r][y]); }
                if cur != prev { reach[r][y] = cur; changed = true; }
            }
        }
        for r in 0..4 {
            let o = &shape.orients[r];
            for (kicks, dst_r) in [
                (&o.kicks_cw[..], (r + 1) & 3),
                (&o.kicks_ccw[..], (r + 3) & 3),
                (&o.kicks_180[..], (r + 2) & 3),
            ] {
                if kicks.is_empty() { continue; }
                for y in 0..max_y {
                    let fresh = reach[r][y] & !rot_done[r][y];
                    if fresh == 0 { continue; }
                    let mut rem = fresh;
                    for &(dni, dnj) in kicks {
                        let ny = y as i16 + dni;
                        if ny < 0 { continue; }
                        let nyu = (ny as usize).min(max_y);
                        let shifted = shift_x(rem, dnj);
                        let ok = shifted & valid[dst_r][nyu];
                        if ok != 0 {
                            if (reach[dst_r][nyu] & ok) != ok {
                                reach[dst_r][nyu] |= ok;
                                changed = true;
                            }
                            rem &= !shift_x(ok, -dnj);
                            if rem == 0 { break; }
                        }
                    }
                }
            }
            for y in 0..max_y {
                rot_done[r][y] |= reach[r][y];
            }
        }
        if !changed { break; }
    }

    let mut hit_ceiling = false;
    let dig_start = arena.len() as u32;
    for r in 0..4 {
        let o = &shape.orients[r];
        let mut digs_mask = reach[r][0];
        while digs_mask != 0 {
            let x = digs_mask.trailing_zeros() as u16;
            digs_mask &= digs_mask - 1;
            let m_cap = [o.row_masks[1] << x, o.row_masks[2] << x, o.row_masks[3] << x];
            if let Some(nc) = cap.put_exact(&m_cap, 0) {
                if !arena[dig_start as usize..].contains(&nc) { arena.push(nc); }
            } else { hit_ceiling = true; }
        }
    }
    let dig_end = arena.len() as u32;
    let prep_start = dig_end;
    if need_preps {
        for r in 0..4 {
            let o = &shape.orients[r];
            for y in 1..=max_y {
                let mut rest = reach[r][y] & !valid[r][y - 1];
                while rest != 0 {
                    let x = rest.trailing_zeros() as u16;
                    rest &= rest - 1;
                    let cy = y - 1;
                    let m = [o.row_masks[0] << x, o.row_masks[1] << x, o.row_masks[2] << x, o.row_masks[3] << x];
                    if let Some(nc) = cap.put_exact(&m, cy) {
                        if !arena[prep_start as usize..].contains(&nc) { arena.push(nc); }
                    } else { hit_ceiling = true; }
                }
            }
        }
    }
    let prep_end = arena.len() as u32;
    (dig_start, dig_end, prep_start, prep_end, hit_ceiling)
}

#[derive(Clone, Copy, PartialEq, Eq, Hash)]
struct SrsState { cap: SrsCap, carry: u8, mask: u8, depth: u8, dug: u8, spare: u8 }
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
enum Outcome { ProvedFalse, Exhausted, SurvDugAll, SurvOther }

struct FastSrsQuery<'a> {
    bt: &'a BitSrsTables,
    obs: &'a Observation,
    known: &'a [u8],
    budget: usize,
    horizon: usize,
    node_limit: usize,
    nodes: usize,
    failed: FxHashSet<SrsState>,
    exp_cache: FxHashMap<(SrsCap, u8, u8, bool), (u32, u32, u32, u32, bool)>,
    arena: Vec<SrsCap>,
}

impl FastSrsQuery<'_> {
    fn possible(&mut self, s: SrsState) -> Result<Option<Outcome>, ()> {
        let dug = s.dug as usize;
        let depth = s.depth as usize;
        let spare = s.spare as usize;
        if dug == self.obs.garbage_rows as usize { return Ok(Some(Outcome::SurvDugAll)); }
        if depth >= self.horizon { return Ok(Some(Outcome::SurvOther)); }
        let h = hole(self.obs, dug);
        let max_total_preps = (self.budget - depth).saturating_sub(self.obs.remaining as usize - dug);
        if hole_blocked_impossible(&s.cap.rows, s.cap.len as usize, h, max_total_preps, spare) {
            return Ok(None);
        }
        if self.failed.contains(&s) { return Ok(None); }
        if self.nodes >= self.node_limit { return Err(()); }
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
                if extra_o > s.spare { continue; }
                let rem = s.mask & !(1 << draw);
                let next = SrsState { mask: if rem == 0 { ALL } else { rem }, spare: s.spare - extra_o, ..s };
                if let Some(o) = self.pair(next, draw)? { found = Some(o); break; }
            }
            found
        };
        if res.is_none() { self.failed.insert(s); }
        Ok(res)
    }

    fn pair(&mut self, s: SrsState, draw: u8) -> Result<Option<Outcome>, ()> {
        let dug = s.dug as usize;
        let depth = s.depth as usize;
        let h = hole(self.obs, dug);
        let choices = [(s.carry, draw), (draw, s.carry)];
        let choices = &choices[..if s.carry == draw { 1 } else { 2 }];

        let can_prep = self.budget - depth > self.obs.remaining as usize - dug;
        let next_max_preps = (self.budget - depth - 1).saturating_sub(self.obs.remaining as usize - dug);
        let mut all_preps: Vec<(u8, u8, u8, SrsCap)> = Vec::new();
        let mut hit_ceil_any = false;

        for &(p, carry) in choices {
            let cost = u8::from(p != O);
            let allow_prep_p = can_prep && cost <= s.spare;
            if !allow_prep_p && !s.cap.has_any_geom_dig(&self.bt.digs[p as usize][h]) { continue; }
            let key = (s.cap, h as u8, p, allow_prep_p);
            let (ds, de, ps, pe, hit_ceil) = if let Some(&entry) = self.exp_cache.get(&key) {
                entry
            } else {
                let entry = expand_bitboard_into_arena(self.bt, &s.cap, h, p, allow_prep_p, &mut self.arena);
                self.exp_cache.insert(key, entry);
                entry
            };
            if hit_ceil { hit_ceil_any = true; }
            for idx in ds..de {
                let cap = self.arena[idx as usize];
                let next = SrsState { cap, carry, depth: s.depth + 1, dug: s.dug + 1, ..s };
                if let Some(o) = self.possible(next)? { return Ok(Some(o)); }
            }
            if allow_prep_p {
                let next_spare = (s.spare - cost) as usize;
                for idx in ps..pe {
                    let cap = self.arena[idx as usize];
                    if hole_blocked_impossible(&cap.rows, cap.len as usize, h, next_max_preps, next_spare) {
                        continue;
                    }
                    all_preps.push((cap.len, p, carry, cap));
                }
            }
        }
        if !can_prep { return Ok(None); }
        if hit_ceil_any { return Ok(Some(Outcome::SurvOther)); }
        all_preps.sort_unstable_by_key(|&(len, p, _, _)| (len, u8::from(p != O)));
        for (_, p, carry, cap) in all_preps {
            let cost = u8::from(p != O);
            let next = SrsState { cap, carry, depth: s.depth + 1, spare: s.spare - cost, ..s };
            if let Some(o) = self.possible(next)? { return Ok(Some(o)); }
        }
        Ok(None)
    }
}

fn run_fast_srs(bt: &BitSrsTables, obs: &Observation, target: u16, node_limit: usize) -> (Outcome, usize) {
    let mask = obs.bag_mask().unwrap();
    let budget = usize::from(target.saturating_sub(obs.locked));
    let non_o = non_o_supply(budget, obs, mask);
    let remaining = usize::from(obs.remaining);
    let upper = non_o.min(budget);
    if upper < remaining { return (Outcome::ProvedFalse, 0); }
    let Some(cap) = SrsCap::from_obs_exact(obs) else { return (Outcome::SurvOther, 0); };
    let mut known = [0u8; 7];
    let n = 6 + usize::from(obs.hold.is_some());
    for (slot, c) in known.iter_mut().zip(
        obs.hold.into_iter().chain(std::iter::once(obs.current)).chain(obs.next.iter().copied()),
    ) {
        *slot = index(c);
    }
    let state = SrsState { cap, carry: known[0], mask, depth: 0, dug: 0, spare: (non_o - remaining) as u8 };
    let mut q = FastSrsQuery {
        bt, obs, known: &known[..n], budget, horizon: 14, node_limit, nodes: 0,
        failed: FxHashSet::default(), exp_cache: FxHashMap::default(), arena: Vec::with_capacity(4096),
    };
    match q.possible(state) {
        Ok(None) => (Outcome::ProvedFalse, q.nodes),
        Ok(Some(o)) => (o, q.nodes),
        Err(()) => (Outcome::Exhausted, q.nodes),
    }
}

fn main() {
    let fst = FastShapeTable::jstris_180();
    let bt = BitSrsTables::new(&fst);
    let mut passed = 0usize;

    // Adversarial Case 1: Mid-air 1-row soft-drop tuck under an overhang into hole 0!
    // Garbage row 0 has hole at col 0 (mask = 1022).
    // Cap row 0 has empty at cols 0,1,2,3 (mask = 0b1111110000 = 1008).
    // Cap row 1 has overhang blocking col 0 and col 1 (mask = 0b0000000011 = 3).
    // Cap row 2 is empty.
    // An L piece (rot 2 or 3) or I piece? Wait: with a T piece (or J/L):
    // Actually L in flat-down orientation (m[0]=1<<0, m[1]=0b111<<0 = 7) has height 2,
    // so it fits in row -1 (col 0) and row 0 (cols 0,1,2), UNDER the overhang at row 1 (cols 0,1)!
    // It CANNOT sonic-drop straight from above col 0 because row 1 blocks cols 0,1!
    // It MUST soft-drop at cols 2..4 to row 0, then slide LEFT twice into cols 0..2, then drop 1 row into hole 0!
    {
        let mut rows = [0u16; 20];
        rows[0] = ROW ^ (1 << 0); // garbage hole at col 0
        rows[1] = 0b11_1111_0000; // cap row 0: cols 0,1,2,3 open
        rows[2] = 0b00_0000_0011; // cap row 1: overhang at cols 0,1!
        let obs = Observation {
            rows,
            current: 'L',
            hold: None,
            next: ['I', 'O', 'T', 'S', 'Z'],
            garbage_rows: 1,
            remaining: 1,
            locked: 99,
        };
        let (out, _) = run_fast_srs(&bt, &obs, 100, 8192);
        assert_ne!(out, Outcome::ProvedFalse, "FAIL Case 1: mid-air tuck under overhang falsely rejected!");
        println!("PASS Case 1 (Mid-air soft-drop tuck under overhang): {:?}", out);
        passed += 1;
    }

    // Adversarial Case 2: O-piece-only even-gap clear (spare == 0, budget - remaining == 1)
    // Garbage row 0 has hole at col 4. Cap row 0 has bit 4 set, and ONLY cols 0,1 empty (even run of 2!).
    // Cap row 1 is empty. Current = O, Next = [I, T, S, Z, J], locked = 98, remaining = 1, target = 100 (budget=2, non_o=1 -> spare=0, max_total_preps=1).
    // O places at cols 0,1 in cap row 0 (clearing cap row 0!), then I digs hole 4!
    {
        let mut rows = [0u16; 20];
        rows[0] = ROW ^ (1 << 4);
        rows[1] = ROW ^ 0b00_0000_0011; // cols 0,1 empty (run_len=2, even!), col 4 BLOCKED
        let obs = Observation {
            rows,
            current: 'O',
            hold: None,
            next: ['I', 'T', 'S', 'Z', 'J'],
            garbage_rows: 1,
            remaining: 1,
            locked: 98,
        };
        let (out, _) = run_fast_srs(&bt, &obs, 100, 8192);
        assert_ne!(out, Outcome::ProvedFalse, "FAIL Case 2: O-only even-gap clear falsely rejected!");
        println!("PASS Case 2 (O-only even-gap clear with spare=0): {:?}", out);
        passed += 1;
    }

    // Adversarial Case 3: O-piece-only ODD-gap (Theorem 3 instant prune!)
    // Bag boundary: locked=98, hold=Some('O'), current='I', next=['O','T','S','Z','J'].
    // Offset = (98 + 1) % 7 = 1 -> current='I' is piece 1 of bag? Wait: (98+1)%7 = 1, so current='I' is index 1,
    // wait: if offset = 6 (e.g. locked=96, hold=Some('O') -> offset=(96+1)%7 = 6):
    // current='I' (end of bag), next[0]='O' (start of next bag)!
    // For target=98 (budget=2, remaining=1): 3 source pieces = [O, I, O] -> non_o=1 -> spare=0!
    {
        let mut rows = [0u16; 20];
        rows[0] = ROW ^ (1 << 4);
        rows[1] = ROW ^ 0b00_0000_0111; // cols 0,1,2 empty (run_len=3, odd!), col 4 BLOCKED
        let obs = Observation {
            rows,
            current: 'I',
            hold: Some('O'),
            next: ['O', 'T', 'S', 'Z', 'J'],
            garbage_rows: 1,
            remaining: 1,
            locked: 96,
        };
        let (out, nodes) = run_fast_srs(&bt, &obs, 98, 8192);
        assert_eq!(out, Outcome::ProvedFalse, "FAIL Case 3: O-only odd-gap should be proved impossible!");
        assert_eq!(nodes, 0, "FAIL Case 3: Theorem 3 should prune in 0 nodes!");
        println!("PASS Case 3 (Theorem 3 O-only odd-gap pruned in {} nodes): {:?}", nodes, out);
        passed += 1;
    }

    // Adversarial Case 4: High board (obs.rows[19] != 0) MUST conservatively bail out (never false-stop)
    {
        let mut rows = [0u16; 20];
        rows[0] = ROW ^ (1 << 4);
        for y in 1..20 {
            rows[y] = ROW ^ 0b00_0000_0111; // blocked all the way to row 19
        }
        let obs = Observation {
            rows,
            current: 'O',
            hold: None,
            next: ['I', 'T', 'S', 'Z', 'J'],
            garbage_rows: 1,
            remaining: 1,
            locked: 98,
        };
        let (out, _) = run_fast_srs(&bt, &obs, 100, 8192);
        assert_eq!(out, Outcome::SurvOther, "FAIL Case 4: obs.rows[19] != 0 must conservatively bail out!");
        println!("PASS Case 4 (obs.rows[19] != 0 conservative bailout): {:?}", out);
        passed += 1;
    }

    // Adversarial Case 5: Classic T-spin overhang (straight drop of T-down is impossible; ONLY SRS spin works!)
    // Garbage row 0 has hole at col 4. Cap row 0 has cols 3,4,5 open. Cap row 1 has overhang at col 3.
    {
        let mut rows = [0u16; 20];
        rows[0] = ROW ^ (1 << 4);
        rows[1] = ROW ^ 0b00_0011_1000; // cols 3,4,5 open
        rows[2] = 0b00_0000_1000;       // overhang at col 3 (blocks straight drop of T-down!)
        let obs = Observation {
            rows,
            current: 'T',
            hold: None,
            next: ['I', 'O', 'S', 'Z', 'J'],
            garbage_rows: 1,
            remaining: 1,
            locked: 99,
        };
        let (out, _) = run_fast_srs(&bt, &obs, 100, 8192);
        assert_ne!(out, Outcome::ProvedFalse, "FAIL Case 5: T overhang spin falsely rejected!");
        println!("PASS Case 5 (Classic T-spin overhang into hole): {:?}", out);
        passed += 1;
    }

    // Adversarial Case 6: Verify bitboard rot_done fix!
    // Check that rot_done is updated AFTER all 3 rotations (CW, CCW, 180) and matches scalar on random overhang boards!
    let mut rng: u64 = 0x123456789abcdef0;
    let mut next_u64 = || {
        rng ^= rng << 13;
        rng ^= rng >> 7;
        rng ^= rng << 17;
        rng
    };
    let mut synth_checked = 0usize;
    let mut arena = Vec::new();
    for _ in 0..500 {
        let h = (next_u64() % 10) as usize;
        let len = (next_u64() % 7) as usize;
        let mut rows = [0u16; MAX_SRS_CAP];
        for i in 0..len {
            let r = (next_u64() as u16) & ROW;
            rows[i] = if r == ROW { ROW ^ (1 << (next_u64() % 10)) } else { r };
        }
        let mut cap = SrsCap { rows, len: len as u8 };
        while cap.len > 0 && cap.rows[cap.len as usize - 1] == 0 { cap.len -= 1; }
        for piece in 0..7u8 {
            arena.clear();
            let (ds, de, ps, pe, hc1) = expand_bitboard_into_arena(&bt, &cap, h, piece, true, &mut arena);
            let s1_d: HashSet<_> = arena[ds as usize..de as usize].iter().copied().collect();
            let s1_p: HashSet<_> = arena[ps as usize..pe as usize].iter().copied().collect();

            // Scalar ref
            let mut board = FastBoard::empty();
            board.data[0] = EMPTY_ROW | (ROW ^ (1u16 << h));
            for i in 0..cap.len as usize { board.data[1 + i] = EMPTY_ROW | cap.rows[i]; }
            board.rows = 1 + cap.len;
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
            let mut s2_d = HashSet::new();
            let mut s2_p = HashSet::new();
            let mut hc2 = false;
            let mut head = 0usize;
            while head < queue.len() {
                let (i0, j0, ru) = queue[head];
                head += 1;
                let r = ru as usize;
                let o = &shape.orients[r];
                if !shape.intersects(&board, i0 - 1, j0, r) {
                    let rk = (i0 - 1 + 4) as usize;
                    let cb = 1u16 << ((j0 + 4) as u32);
                    if rk < 32 && (seen[r][rk] & cb) == 0 { seen[r][rk] |= cb; queue.push((i0 - 1, j0, ru)); }
                } else {
                    let norm_i = i0 + o.offset.0;
                    let norm_j = j0 + o.offset.1;
                    if norm_i == 0 {
                        let m_cap = [o.row_masks[1] << norm_j, o.row_masks[2] << norm_j, o.row_masks[3] << norm_j];
                        if let Some(nc) = cap.put_exact(&m_cap, 0) { s2_d.insert(nc); } else { hc2 = true; }
                    } else {
                        let cy = (norm_i - 1) as usize;
                        let m = [o.row_masks[0] << norm_j, o.row_masks[1] << norm_j, o.row_masks[2] << norm_j, o.row_masks[3] << norm_j];
                        if let Some(nc) = cap.put_exact(&m, cy) { s2_p.insert(nc); } else { hc2 = true; }
                    }
                }
                for dj in [-1i16, 1i16] {
                    if !shape.intersects(&board, i0, j0 + dj, r) {
                        let rk = (i0 + 4) as usize;
                        let cb = 1u16 << ((j0 + dj + 4) as u32);
                        if rk < 32 && (seen[r][rk] & cb) == 0 { seen[r][rk] |= cb; queue.push((i0, j0 + dj, ru)); }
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
            assert_eq!(hc1, hc2, "hc mismatch on random board");
            assert_eq!(s1_d, s2_d, "digs mismatch on random board");
            assert_eq!(s1_p, s2_p, "preps mismatch on random board");
            synth_checked += 1;
        }
    }
    println!("PASS Case 6 (Random overhang differential fuzz: {} board×piece expansions, 0 mismatches)", synth_checked);
    passed += 1;

    // Optional: self-target soundness check on passed trace files
    let args: Vec<String> = env::args().collect();
    if args.len() > 1 {
        #[derive(Deserialize)]
        struct TL { observation: Option<Observation>, pieces: Option<u16>, status: Option<String> }
        let mut checked = 0usize;
        for path in &args[1..] {
            let reader = BufReader::new(File::open(path).unwrap());
            let mut obs_list = Vec::new();
            let mut fp = None;
            for line in reader.lines() {
                let line = line.unwrap();
                if line.trim().is_empty() { continue; }
                let tl: TL = serde_json::from_str(&line).unwrap();
                if let Some(o) = tl.observation { obs_list.push(o); }
                if tl.status.as_deref() == Some("finish") { fp = tl.pieces; }
            }
            if let Some(fp) = fp {
                for o in &obs_list {
                    let sup = Bound { target: fp }.supply_upper(o).unwrap();
                    if sup >= o.remaining && sup - o.remaining <= 3 {
                        checked += 1;
                        let (out, _) = run_fast_srs(&bt, o, fp, 32_768);
                        assert_ne!(out, Outcome::ProvedFalse, "FALSE STOP on {} lock={} fp={}", path, o.locked, fp);
                    }
                }
            }
        }
        println!("PASS Case 7 (Self-target traces soundness at 32k: {} obs checked, 0 false stops)", checked);
        passed += 1;
    }
    println!("ALL {} ADVERSARIAL SOUNDNESS SUITES PASSED!", passed);
}
