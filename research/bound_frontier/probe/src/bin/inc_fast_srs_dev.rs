use blockfish::ai::fast::{color_to_idx, FastShapeTable};
use blockfish::decision::{Bound, Observation};
use serde::Deserialize;
use std::collections::{HashMap, HashSet};
use std::env;
use std::fs::File;
use std::hash::{BuildHasherDefault, Hasher};
use std::io::{BufRead, BufReader};
use std::time::Instant;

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

#[derive(Deserialize)]
struct TraceLine {
    observation: Option<Observation>,
    pieces: Option<u16>,
    status: Option<String>,
    wall_us: Option<u64>,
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
        if left == 0 { return total; }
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
        let hi_mask = if tz + run_len as u32 >= 16 { u16::MAX } else { (1u16 << (tz + run_len as u32)) - 1 };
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
    while k < len && (rows[k] & bit) != 0 { k += 1; }
    if k == 0 { return false; }
    let n_non_o = max_non_o_preps.min(max_total_preps);
    let n_o = max_total_preps - n_non_o;
    let max_row_cells = 4 * n_non_o + 2 * n_o;
    let mut total_gap = 0usize;
    for i in 0..k {
        let gap = ROW ^ rows[i];
        let cnt = gap.count_ones() as usize;
        if cnt > max_row_cells { return true; }
        let (rc, odd) = gap_stats(gap);
        if rc > max_total_preps || odd > max_non_o_preps { return true; }
        total_gap += cnt;
    }
    (total_gap + 3) / 4 > max_total_preps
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
                        if !digs[p][h].contains(&tail) { digs[p][h].push(tail); }
                    }
                }
                let convert_kicks = |kicks: &[(i16, i16)], n: usize, dst_r: usize| -> Vec<(i16, i16)> {
                    let dst_o = &shape.orients[dst_r];
                    let mut out = Vec::with_capacity(n);
                    for k in 0..n {
                        let (ioff, joff) = kicks[k];
                        out.push((ioff + dst_o.offset.0 - o.offset.0, joff + dst_o.offset.1 - o.offset.1));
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

#[derive(Clone, Copy, PartialEq, Eq)]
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
    #[inline]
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
    #[inline]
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
            for y in 0..max_y { rot_done[r][y] |= reach[r][y]; }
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

/// Theorem 4 Canonical Cross-Lock Negative-Proof Key:
/// Within a single game (immutable piece & hole streams, monotonically non-decreasing revealed prefixes)
/// and fixed target T, any state proved Ok(None) (impossible without hitting NODE_LIMIT or HORIZON)
/// remains 100% provably impossible at every subsequent lock t' > t!
#[derive(Clone, Copy, PartialEq, Eq, Hash)]
struct GlobalFailKey {
    cap: SrsCap,
    carry: u8,
    mask: u8,
    abs_lock: u16,
    abs_hole: u8,
    spare: u8,
    abs_draw_next: u16,
}

#[derive(Clone, Copy)]
struct SrsState {
    cap: SrsCap,
    carry: u8,
    mask: u8,
    depth: u8,
    dug: u8,
    spare: u8,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
enum Outcome { ProvedFalse, Exhausted, SurvDugAll, SurvOther }

/// Persistent per-game cross-lock cache (reset between games).
struct GameCache {
    failed: FxHashSet<GlobalFailKey>,
    exp_cache: FxHashMap<(SrsCap, u8, u8, bool), (u32, u32, u32, u32, bool)>,
    arena: Vec<SrsCap>,
    fail_hits: u64,
    exp_hits: u64,
    exp_misses: u64,
}
impl GameCache {
    fn new() -> Self {
        Self {
            failed: FxHashSet::default(),
            exp_cache: FxHashMap::default(),
            arena: Vec::with_capacity(8192),
            fail_hits: 0,
            exp_hits: 0,
            exp_misses: 0,
        }
    }
    fn clear(&mut self) {
        self.failed.clear();
        self.exp_cache.clear();
        self.arena.clear();
    }
}

struct IncSrsQuery<'a> {
    bt: &'a BitSrsTables,
    obs: &'a Observation,
    known: &'a [u8],
    base_abs_hole: u8,
    base_abs_draw: u16,
    budget: usize,
    horizon: usize,
    node_limit: usize,
    nodes: usize,
    cache: &'a mut GameCache,
}

impl IncSrsQuery<'_> {
    #[inline(always)]
    fn fail_key(&self, s: SrsState) -> GlobalFailKey {
        GlobalFailKey {
            cap: s.cap,
            carry: s.carry,
            mask: s.mask,
            abs_lock: self.obs.locked + u16::from(s.depth),
            abs_hole: self.base_abs_hole + s.dug,
            spare: s.spare,
            abs_draw_next: self.base_abs_draw + u16::from(s.depth) + 1,
        }
    }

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
        let fk = self.fail_key(s);
        if self.cache.failed.contains(&fk) {
            self.cache.fail_hits += 1;
            return Ok(None);
        }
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
        if res.is_none() {
            self.cache.failed.insert(fk);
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
        let next_max_preps = (self.budget - depth - 1).saturating_sub(self.obs.remaining as usize - dug);
        let mut all_preps: Vec<(u8, u8, u8, SrsCap)> = Vec::new();
        let mut hit_ceil_any = false;

        for &(p, carry) in choices {
            let cost = u8::from(p != O);
            let allow_prep_p = can_prep && cost <= s.spare;
            if !allow_prep_p && !s.cap.has_any_geom_dig(&self.bt.digs[p as usize][h]) { continue; }
            let key = (s.cap, h as u8, p, allow_prep_p);
            let (ds, de, ps, pe, hit_ceil) = if let Some(&entry) = self.cache.exp_cache.get(&key) {
                self.cache.exp_hits += 1;
                entry
            } else {
                self.cache.exp_misses += 1;
                let entry = expand_bitboard_into_arena(self.bt, &s.cap, h, p, allow_prep_p, &mut self.cache.arena);
                self.cache.exp_cache.insert(key, entry);
                entry
            };
            if hit_ceil { hit_ceil_any = true; }
            for idx in ds..de {
                let cap = self.cache.arena[idx as usize];
                let next = SrsState { cap, carry, depth: s.depth + 1, dug: s.dug + 1, ..s };
                if let Some(o) = self.possible(next)? { return Ok(Some(o)); }
            }
            if allow_prep_p {
                let next_spare = (s.spare - cost) as usize;
                for idx in ps..pe {
                    let cap = self.cache.arena[idx as usize];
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

fn run_inc_srs(
    bt: &BitSrsTables,
    obs: &Observation,
    target: u16,
    node_limit: usize,
    cache: &mut GameCache,
) -> (Outcome, usize) {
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
    let mut q = IncSrsQuery {
        bt,
        obs,
        known: &known[..n],
        base_abs_hole: (100 - obs.remaining) as u8,
        base_abs_draw: obs.locked + u16::from(obs.hold.is_some()),
        budget,
        horizon: 14,
        node_limit,
        nodes: 0,
        cache,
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

    let mut traces: Vec<(String, Vec<(Observation, u64)>, Option<u16>)> = Vec::new();
    for path in &args[1..] {
        let reader = BufReader::new(File::open(path).unwrap());
        let mut obs_list = Vec::new();
        let mut fp = None;
        for line in reader.lines() {
            let line = line.unwrap();
            if line.trim().is_empty() { continue; }
            let tl: TraceLine = serde_json::from_str(&line).unwrap();
            if let Some(o) = tl.observation { obs_list.push((o, tl.wall_us.unwrap_or(0))); }
            if tl.status.as_deref() == Some("finish") { fp = tl.pieces; }
        }
        traces.push((path.clone(), obs_list, fp));
    }

    // Self-target soundness test across ALL games (incl. flux_159) WITH cross-lock cache enabled!
    let mut self_checked = 0usize;
    let mut self_false = 0usize;
    for (path, obs_list, fp) in &traces {
        if let Some(fp) = *fp {
            let mut cache = GameCache::new();
            for (o, _) in obs_list {
                let sup = Bound { target: fp }.supply_upper(o).unwrap();
                if sup >= o.remaining && sup - o.remaining <= 2 {
                    self_checked += 1;
                    if run_inc_srs(&bt, o, fp, 16_384, &mut cache).0 == Outcome::ProvedFalse {
                        self_false += 1;
                        eprintln!("INC SOUNDNESS FAILURE {} lock={} fp={}", path, o.locked, fp);
                    }
                }
            }
        }
    }
    println!("Self-target IncFastSRS soundness (16k): {} obs checked, {} false stops", self_checked, self_false);

    let configs = [
        ("Stateless 8k ", 8192usize, false),
        ("Inc 2k       ", 2048usize, true),
        ("Inc 4k       ", 4096usize, true),
        ("Inc 8k       ", 8192usize, true),
        ("Inc 16k      ", 16384usize, true),
        ("Stateless 32k", 32768usize, false),
    ];

    for target in [159u16, 161u16] {
        println!("=== TARGET {} (N=32 dev wide_v2) ===", target);
        let bound = Bound { target };
        for (name, limit, incremental) in configs {
            let mut n_games = 0usize;
            let mut sum_prod = 0usize;
            let mut sum_arm = 0usize;
            let mut cert_us = 0u128;
            let mut saved_us = 0u64;
            let mut lats = Vec::new();
            let mut total_fail_hits = 0u64;
            let mut total_exp_hits = 0u64;
            let mut total_exp_tot = 0u64;

            for (path, obs_list, fp) in &traces {
                if path.contains("flux_159") { continue; }
                n_games += 1;
                let mut cache = GameCache::new();
                let mut f_prod = None;
                let mut f_arm = None;
                for (o, _) in obs_list {
                    let sup = bound.supply_upper(o).unwrap();
                    let slack = sup as isize - o.remaining as isize;
                    let prod_stop = bound.should_stop(o).unwrap();
                    if f_prod.is_none() && prod_stop { f_prod = Some(o.locked as usize); }
                    if slack < 0 || prod_stop {
                        if f_arm.is_none() { f_arm = Some(o.locked as usize); }
                        continue;
                    }
                    if slack <= 2 && f_arm.is_none() {
                        if !incremental { cache.clear(); }
                        let t = Instant::now();
                        let (out, _) = run_inc_srs(&bt, o, target, limit, &mut cache);
                        let dt = t.elapsed().as_micros();
                        cert_us += dt;
                        lats.push(dt);
                        if out == Outcome::ProvedFalse { f_arm = Some(o.locked as usize); }
                    }
                }
                total_fail_hits += cache.fail_hits;
                total_exp_hits += cache.exp_hits;
                total_exp_tot += cache.exp_hits + cache.exp_misses;
                let fp_u = fp.unwrap_or(200) as usize;
                let pl = f_prod.unwrap_or(fp_u);
                let al = f_arm.unwrap_or(fp_u);
                sum_prod += pl;
                sum_arm += al;
                for (o, wus) in obs_list {
                    let l = o.locked as usize;
                    if l >= al && l < pl { saved_us += *wus; }
                }
            }
            lats.sort_unstable();
            let pct = |p: f64| if lats.is_empty() { 0 } else { lats[((lats.len() - 1) as f64 * p) as usize] };
            let ng = n_games as f64;
            let c_ms = (cert_us as f64 / 1000.0) / ng;
            let s_ms = (saved_us as f64 / 1000.0) / ng;
            println!(
                "  {} | stop={:.3} (Δ={:+.3}) | cert={:6.2}ms saved={:5.2}ms net={:+6.2}ms | P50={:5}us P99={:6}us | fail_hits={} exp_hit={:.1}%",
                name, sum_arm as f64 / ng, (sum_arm as f64 - sum_prod as f64) / ng,
                c_ms, s_ms, s_ms - c_ms, pct(0.50), pct(0.99),
                total_fail_hits, 100.0 * total_exp_hits as f64 / total_exp_tot.max(1) as f64
            );
        }
    }
}
