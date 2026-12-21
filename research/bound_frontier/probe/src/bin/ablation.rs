use blockfish::ai::fast::{color_to_idx, FastBoard, FastShapeTable, EMPTY_ROW};
use blockfish::decision::{Bound, Observation};
use serde::Deserialize;
use std::collections::{BTreeMap, HashSet};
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

fn run_cover(mut gap: u16) -> usize {
    let mut preps = 0usize;
    while gap != 0 {
        let tz = gap.trailing_zeros();
        let shifted = gap >> tz;
        let run_len = (!shifted).trailing_zeros() as usize;
        preps += (run_len + 3) / 4;
        let hi_mask = if tz + run_len as u32 >= 16 {
            u16::MAX
        } else {
            (1u16 << (tz + run_len as u32)) - 1
        };
        gap &= !(u16::MAX.wrapping_shl(tz) & hi_mask);
    }
    preps
}

fn min_preps_for_hole_slice(rows: &[u16], len: usize, h: usize) -> usize {
    let bit = 1u16 << h;
    let mut k = 0;
    while k < len && (rows[k] & bit) != 0 {
        k += 1;
    }
    if k == 0 {
        return 0;
    }
    let mut total_gap = 0usize;
    let mut max_row_rc = 0usize;
    for i in 0..k {
        let gap = ROW ^ rows[i];
        total_gap += gap.count_ones() as usize;
        let rc = run_cover(gap);
        if rc > max_row_rc {
            max_row_rc = rc;
        }
    }
    max_row_rc.max((total_gap + 3) / 4)
}

// ======================== MEMOIZED FRAGMENTS ========================

#[derive(Clone, Copy, PartialEq, Eq, Hash)]
struct FragCap {
    rows: [u16; K],
    len: usize,
}
impl FragCap {
    fn new(obs: &Observation) -> Self {
        let g = obs.garbage_rows as usize;
        let mut rows = [0u16; K];
        rows.copy_from_slice(&obs.rows[g..g + K]);
        Self { rows, len: K }
    }
    fn put(mut self, m: &[u16], y: usize) -> Option<Self> {
        let mut clear = false;
        for (r, &mask) in self.rows[y..self.len].iter_mut().zip(m) {
            if *r & mask != 0 {
                return None;
            }
            *r |= mask;
            clear |= *r == ROW;
        }
        if clear {
            let mut dst = y;
            for i in y..self.len {
                if self.rows[i] != ROW {
                    self.rows[dst] = self.rows[i];
                    dst += 1;
                }
            }
            self.rows[dst..self.len].fill(0);
            self.len = dst;
        }
        Some(self)
    }
}

#[derive(Clone, Copy, Default, PartialEq, Eq, Hash)]
struct Stock {
    ids: [u16; SLOTS],
    cells: u8,
}
impl Stock {
    fn push(mut self, p: u8) -> Option<Self> {
        let slot = self.ids.iter_mut().find(|v| **v == 0)?;
        *slot = u16::from(p) + 1;
        self.cells += 4;
        self.canonicalize();
        Some(self)
    }
    #[inline]
    fn canonicalize(&mut self) {
        self.ids.sort_unstable();
    }
}

#[derive(Default)]
struct Cuts(Vec<[Vec<(u16, u16)>; 10]>);
impl Cuts {
    fn new(preps: &[Vec<[u16; 4]>; 7]) -> Self {
        let mut ids = BTreeMap::new();
        ids.insert(vec![], 0);
        let mut t = Cuts((0..8).map(|_| Default::default()).collect());
        for (p, shapes) in preps.iter().enumerate() {
            for m in shapes {
                t.register(
                    p + 1,
                    m.iter().copied().filter(|&r| r != 0).collect(),
                    &mut ids,
                );
            }
        }
        t
    }
    fn register(&mut self, id: usize, rows: Vec<u16>, ids: &mut BTreeMap<Vec<u16>, u16>) {
        for (i, &r) in rows.iter().enumerate() {
            let mut rest = rows.clone();
            rest.remove(i);
            rest.sort_unstable();
            let next = if let Some(&key) = ids.get(&rest) {
                key
            } else {
                let key = self.0.len();
                self.0.push(Default::default());
                ids.insert(rest.clone(), key as u16);
                self.register(key, rest, ids);
                key as u16
            };
            let options = &mut self.0[id][r.trailing_zeros() as usize];
            if !options.contains(&(r, next)) {
                options.push((r, next));
            }
        }
    }
}

struct Tables {
    digs: [[Vec<[u16; 3]>; 10]; 7],
    cuts: Cuts,
}
impl Tables {
    fn new(fst: &FastShapeTable) -> Self {
        let mut digs: [[Vec<[u16; 3]>; 10]; 7] = Default::default();
        let mut preps: [Vec<[u16; 4]>; 7] = Default::default();
        for (p, shape) in fst.shapes.iter().enumerate() {
            assert_eq!(color_to_idx(shape.color), p);
            for o in &shape.orients {
                for x in 0..=10 - o.mat_cols {
                    let m = o.row_masks.map(|r| r << x);
                    if preps[p].contains(&m) {
                        continue;
                    }
                    preps[p].push(m);
                    if m[0].count_ones() == 1 {
                        let h = m[0].trailing_zeros() as usize;
                        digs[p][h].push([m[1], m[2], m[3]]);
                    }
                }
            }
        }
        let cuts = Cuts::new(&preps);
        Self { digs, cuts }
    }
}

#[derive(Clone, Copy, PartialEq, Eq, Hash)]
struct FragState {
    cap: FragCap,
    carry: u8,
    mask: u8,
    depth: usize,
    dug: usize,
    spare: usize,
    stock: Stock,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
enum Outcome {
    ProvedFalse,
    Exhausted,
    SurvDugAll,
    SurvOther,
}

struct FragQuery<'a> {
    tables: &'a Tables,
    obs: &'a Observation,
    known: &'a [u8],
    budget: usize,
    horizon: usize,
    node_limit: usize,
    nodes: usize,
    failed: HashSet<FragState>,
}

impl FragQuery<'_> {
    fn possible(&mut self, mut s: FragState) -> Result<Option<Outcome>, ()> {
        if s.dug == self.obs.garbage_rows as usize {
            return Ok(Some(Outcome::SurvDugAll));
        }
        if s.depth >= self.horizon || s.cap.len < 3 {
            return Ok(Some(Outcome::SurvOther));
        }
        s.stock.canonicalize();
        // Sound admissible lower bound for Fragments:
        // Total pieces available to clear blocking rows above hole h <= stock_active_pieces + max_future_preps.
        let h = hole(self.obs, s.dug);
        let max_future_preps =
            (self.budget - s.depth).saturating_sub(self.obs.remaining as usize - s.dug);
        let stock_pieces = s.stock.ids.iter().filter(|&&id| id != 0).count();
        if min_preps_for_hole_slice(&s.cap.rows, s.cap.len, h) > max_future_preps + stock_pieces {
            return Ok(None);
        }
        if self.failed.contains(&s) {
            return Ok(None);
        }
        if self.nodes >= self.node_limit {
            return Err(());
        }
        self.nodes += 1;

        let res = if let Some(&draw) = self.known.get(s.depth + 1) {
            self.pair(s, draw)?
        } else {
            let partial = self.budget - s.depth < s.mask.count_ones() as usize;
            let mut choices = s.mask;
            let mut found = None;
            while choices != 0 {
                let draw = choices.trailing_zeros() as u8;
                choices &= choices - 1;
                let extra_o = usize::from(partial && draw == O);
                if extra_o > s.spare {
                    continue;
                }
                let rem = s.mask & !(1 << draw);
                let next = FragState {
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

    fn pair(&mut self, s: FragState, draw: u8) -> Result<Option<Outcome>, ()> {
        let h = hole(self.obs, s.dug);
        let choices = [(s.carry, draw), (draw, s.carry)];
        let choices = &choices[..if s.carry == draw { 1 } else { 2 }];
        for &(p, carry) in choices {
            for m in &self.tables.digs[p as usize][h] {
                let dig = FragState {
                    depth: s.depth + 1,
                    dug: s.dug + 1,
                    carry,
                    ..s
                };
                if let Some(o) = self.fit(dig, m, 0)? {
                    return Ok(Some(o));
                }
            }
        }
        if self.budget - s.depth == self.obs.remaining as usize - s.dug {
            return Ok(None);
        }
        for &(p, carry) in choices {
            let cost = usize::from(p != O);
            if cost > s.spare {
                continue;
            }
            let Some(stock) = s.stock.push(p) else {
                return Ok(Some(Outcome::SurvOther));
            };
            let base = FragState {
                depth: s.depth + 1,
                carry,
                spare: s.spare - cost,
                stock,
                ..s
            };
            if let Some(o) = self.possible(base)? {
                return Ok(Some(o));
            }
        }
        Ok(None)
    }

    fn fit(&mut self, s: FragState, m: &[u16; 3], i: usize) -> Result<Option<Outcome>, ()> {
        if i == 3 || m[i] == 0 {
            let cap = s.cap.put(m, 0).unwrap();
            return self.possible(FragState { cap, ..s });
        }
        if i >= s.cap.len {
            return Ok(Some(Outcome::SurvOther));
        }
        let r = s.cap.rows[i];
        if r & m[i] == 0 {
            if let Some(o) = self.fit(s, m, i + 1)? {
                return Ok(Some(o));
            }
        }
        let gap = ROW ^ r;
        if gap.count_ones() > u32::from(s.stock.cells) {
            return Ok(None);
        }
        self.cover(s, m, i, gap, 0)
    }

    fn cover(&mut self, s: FragState, m: &[u16; 3], i: usize, gap: u16, used: u8) -> Result<Option<Outcome>, ()> {
        if gap == 0 {
            let mut cap = s.cap;
            cap.rows.copy_within(i + 1..cap.len, i);
            cap.len -= 1;
            cap.rows[cap.len] = 0;
            return self.fit(FragState { cap, ..s }, m, i);
        }
        if self.nodes >= self.node_limit {
            return Err(());
        }
        self.nodes += 1;
        let col = gap.trailing_zeros() as usize;
        for (j, &id) in s.stock.ids.iter().enumerate() {
            if id == 0 || used & (1 << j) != 0 {
                continue;
            }
            if (0..j).any(|k| used & (1 << k) == 0 && s.stock.ids[k] == id) {
                continue;
            }
            for &(slice, next) in &self.tables.cuts.0[id as usize][col] {
                if slice & gap != slice {
                    continue;
                }
                let mut stock = s.stock;
                stock.ids[j] = next;
                stock.cells -= slice.count_ones() as u8;
                if let Some(o) = self.cover(FragState { stock, ..s }, m, i, gap ^ slice, used | (1 << j))? {
                    return Ok(Some(o));
                }
            }
        }
        Ok(None)
    }
}

fn run_frag(
    tables: &Tables,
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
    let state = FragState {
        cap: FragCap::new(obs),
        carry: known[0],
        mask,
        depth: 0,
        dug: 0,
        spare: non_o - remaining,
        stock: Default::default(),
    };
    let mut q = FragQuery {
        tables,
        obs,
        known: &known[..n],
        budget,
        horizon,
        node_limit,
        nodes: 0,
        failed: HashSet::new(),
    };
    match q.possible(state) {
        Ok(None) => (Outcome::ProvedFalse, q.nodes),
        Ok(Some(o)) => (o, q.nodes),
        Err(()) => (Outcome::Exhausted, q.nodes),
    }
}

// ======================== ORDERED SRS+180 ========================

#[derive(Clone, Copy, PartialEq, Eq, Hash)]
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

struct SrsBfs {
    queue: Vec<(i16, i16, u8)>,
    seen: [[u16; 32]; 4],
}
impl SrsBfs {
    fn new() -> Self {
        Self {
            queue: Vec::with_capacity(256),
            seen: [[0; 32]; 4],
        }
    }
    fn expand(
        &mut self,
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
        let clear_rows = ((max_y + 7) as usize).min(32);
        for r in 0..4 {
            self.seen[r][..clear_rows].fill(0);
        }
        self.queue.clear();

        for r in 0..4usize {
            let o = &shape.orients[r];
            let top_i0 = max_y - o.offset.0;
            for j0 in o.col_min..=o.col_max {
                let bot_i0 = shape.peak_o1(&col_heights, j0, r);
                let cb = 1u16 << ((j0 + 4) as u32);
                for i0 in bot_i0..=top_i0 {
                    let rk = (i0 + 4) as usize;
                    if rk < 32 && (self.seen[r][rk] & cb) == 0 {
                        self.seen[r][rk] |= cb;
                        self.queue.push((i0, j0, r as u8));
                    }
                }
            }
        }

        let mut hit_ceiling = false;
        let mut head = 0usize;
        while head < self.queue.len() {
            let (i0, j0, ru) = self.queue[head];
            head += 1;
            let r = ru as usize;
            let o = &shape.orients[r];

            let can_down = !shape.intersects(&board, i0 - 1, j0, r);
            if can_down {
                let rk = (i0 - 1 + 4) as usize;
                let cb = 1u16 << ((j0 + 4) as u32);
                if rk < 32 && (self.seen[r][rk] & cb) == 0 {
                    self.seen[r][rk] |= cb;
                    self.queue.push((i0 - 1, j0, ru));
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
                if rk < 32 && (self.seen[r][rk] & cb) == 0 {
                    self.seen[r][rk] |= cb;
                    self.queue.push((i0, j0 - 1, ru));
                }
            }
            if !shape.intersects(&board, i0, j0 + 1, r) {
                let rk = (i0 + 4) as usize;
                let cb = 1u16 << ((j0 + 1 + 4) as u32);
                if rk < 32 && (self.seen[r][rk] & cb) == 0 {
                    self.seen[r][rk] |= cb;
                    self.queue.push((i0, j0 + 1, ru));
                }
            }
            let r_cw = (r + 1) & 3;
            for k in 0..(o.n_kicks_cw as usize) {
                let (ioff, joff) = o.kicks_cw[k];
                let ni = i0 + ioff;
                let nj = j0 + joff;
                if !shape.intersects(&board, ni, nj, r_cw) {
                    if ni <= max_y - shape.orients[r_cw].offset.0 {
                        let rk = (ni + 4) as usize;
                        let cb = 1u16 << ((nj + 4) as u32);
                        if rk < 32 && (self.seen[r_cw][rk] & cb) == 0 {
                            self.seen[r_cw][rk] |= cb;
                            self.queue.push((ni, nj, r_cw as u8));
                        }
                    }
                    break;
                }
            }
            let r_ccw = (r + 3) & 3;
            for k in 0..(o.n_kicks_ccw as usize) {
                let (ioff, joff) = o.kicks_ccw[k];
                let ni = i0 + ioff;
                let nj = j0 + joff;
                if !shape.intersects(&board, ni, nj, r_ccw) {
                    if ni <= max_y - shape.orients[r_ccw].offset.0 {
                        let rk = (ni + 4) as usize;
                        let cb = 1u16 << ((nj + 4) as u32);
                        if rk < 32 && (self.seen[r_ccw][rk] & cb) == 0 {
                            self.seen[r_ccw][rk] |= cb;
                            self.queue.push((ni, nj, r_ccw as u8));
                        }
                    }
                    break;
                }
            }
            if o.n_kicks_180 > 0 {
                let r_180 = (r + 2) & 3;
                for k in 0..(o.n_kicks_180 as usize) {
                    let (ioff, joff) = o.kicks_180[k];
                    let ni = i0 + ioff;
                    let nj = j0 + joff;
                    if !shape.intersects(&board, ni, nj, r_180) {
                        if ni <= max_y - shape.orients[r_180].offset.0 {
                            let rk = (ni + 4) as usize;
                            let cb = 1u16 << ((nj + 4) as u32);
                            if rk < 32 && (self.seen[r_180][rk] & cb) == 0 {
                                self.seen[r_180][rk] |= cb;
                                self.queue.push((ni, nj, r_180 as u8));
                            }
                        }
                        break;
                    }
                }
            }
        }
        hit_ceiling
    }
}

#[derive(Clone, Copy, PartialEq, Eq, Hash)]
struct SrsState {
    cap: SrsCap,
    carry: u8,
    mask: u8,
    depth: usize,
    dug: usize,
    spare: usize,
}

use std::collections::HashMap;

struct SrsQuery<'a> {
    fst: &'a FastShapeTable,
    tables: &'a Tables,
    obs: &'a Observation,
    known: &'a [u8],
    budget: usize,
    horizon: usize,
    node_limit: usize,
    nodes: usize,
    bfs: SrsBfs,
    failed: HashSet<SrsState>,
    exp_cache: HashMap<(SrsCap, usize, u8, bool), (Vec<SrsCap>, Vec<SrsCap>, bool)>,
}

impl SrsQuery<'_> {
    fn possible(&mut self, s: SrsState) -> Result<Option<Outcome>, ()> {
        if s.dug == self.obs.garbage_rows as usize {
            return Ok(Some(Outcome::SurvDugAll));
        }
        if s.depth >= self.horizon {
            return Ok(Some(Outcome::SurvOther));
        }
        let h = hole(self.obs, s.dug);
        let max_total_preps =
            (self.budget - s.depth).saturating_sub(self.obs.remaining as usize - s.dug);
        if min_preps_for_hole_slice(&s.cap.rows, s.cap.len, h) > max_total_preps {
            return Ok(None);
        }
        if self.failed.contains(&s) {
            return Ok(None);
        }
        if self.nodes >= self.node_limit {
            return Err(());
        }
        self.nodes += 1;

        let res = if let Some(&draw) = self.known.get(s.depth + 1) {
            self.pair(s, draw)?
        } else {
            let partial = self.budget - s.depth < s.mask.count_ones() as usize;
            let mut choices = s.mask;
            let mut found = None;
            while choices != 0 {
                let draw = choices.trailing_zeros() as u8;
                choices &= choices - 1;
                let extra_o = usize::from(partial && draw == O);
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
        let h = hole(self.obs, s.dug);
        let choices = [(s.carry, draw), (draw, s.carry)];
        let choices = &choices[..if s.carry == draw { 1 } else { 2 }];

        let can_prep = self.budget - s.depth > self.obs.remaining as usize - s.dug;
        let next_max_preps =
            (self.budget - s.depth - 1).saturating_sub(self.obs.remaining as usize - s.dug);
        let mut all_preps: Vec<(usize, usize, u8, u8, SrsCap)> = Vec::new();
        let mut hit_ceil_any = false;

        for &(p, carry) in choices {
            let allow_prep_p = can_prep && usize::from(p != O) <= s.spare;
            if !allow_prep_p && !s.cap.has_any_geom_dig(&self.tables.digs[p as usize][h]) {
                continue;
            }
            let key = (s.cap, h, p, allow_prep_p);
            let (digs, preps, hit_ceil) = if let Some(cached) = self.exp_cache.get(&key) {
                cached.clone()
            } else {
                let mut d = Vec::new();
                let mut pr = Vec::new();
                let hc = self.bfs.expand(self.fst, &s.cap, h, p, allow_prep_p, &mut d, &mut pr);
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
                for cap in preps {
                    let mp = min_preps_for_hole_slice(&cap.rows, cap.len, h);
                    if mp > next_max_preps {
                        continue;
                    }
                    all_preps.push((mp, cap.len, p, carry, cap));
                }
            }
        }

        if !can_prep {
            return Ok(None);
        }
        if hit_ceil_any {
            return Ok(Some(Outcome::SurvOther));
        }
        all_preps.sort_unstable_by_key(|&(mp, len, p, _, _)| (mp, len, usize::from(p != O)));
        for (_, _, p, carry, cap) in all_preps {
            let cost = usize::from(p != O);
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

fn run_srs(
    fst: &FastShapeTable,
    tables: &Tables,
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
        spare: non_o - remaining,
    };
    let mut q = SrsQuery {
        fst,
        tables,
        obs,
        known: &known[..n],
        budget,
        horizon,
        node_limit,
        nodes: 0,
        bfs: SrsBfs::new(),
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
    let tables = Tables::new(&fst);
    let t0 = Instant::now();

    for target in [159u16, 161u16] {
        let mut n_games = 0usize;
        let mut sum_sup = 0usize;
        let mut sum_prod = 0usize;
        let mut sum_srs_8k = 0usize;
        let mut sum_srs_64k = 0usize;
        let mut sum_hyb_8k = 0usize;
        let mut sum_hyb_64k = 0usize;

        let mut srs8_us = 0u128;
        let mut srs8_calls = 0usize;
        let mut srs64_ns: BTreeMap<String, usize> = BTreeMap::new();

        for path in &args[1..] {
            if path.contains("flux_159") {
                continue;
            }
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
            n_games += 1;
            let bound = Bound { target };
            let mut f_sup = None;
            let mut f_prod = None;
            let mut f_srs8 = None;
            let mut f_srs64 = None;
            let mut f_hyb8 = None;
            let mut f_hyb64 = None;

            for o in &obs_list {
                let sup = bound.supply_upper(o).unwrap();
                let slack = sup as isize - o.remaining as isize;
                if f_sup.is_none() && sup < o.remaining {
                    f_sup = Some(o.locked as usize);
                }
                if f_prod.is_none() && bound.should_stop(o).unwrap() {
                    f_prod = Some(o.locked as usize);
                }
                if slack < 0 {
                    for x in [&mut f_srs8, &mut f_srs64, &mut f_hyb8, &mut f_hyb64] {
                        if x.is_none() {
                            *x = Some(o.locked as usize);
                        }
                    }
                    continue;
                }
                if slack <= 2 && (f_srs64.is_none() || f_srs8.is_none() || f_hyb8.is_none() || f_hyb64.is_none()) {
                    let (mf8, _) = run_frag(&tables, o, target, 14, 8192);
                    if mf8 == Outcome::ProvedFalse {
                        if f_hyb8.is_none() { f_hyb8 = Some(o.locked as usize); }
                        if f_hyb64.is_none() { f_hyb64 = Some(o.locked as usize); }
                    }
                    if f_srs8.is_none() || f_srs64.is_none() || (mf8 != Outcome::ProvedFalse && (f_hyb8.is_none() || f_hyb64.is_none())) {
                        let t2 = Instant::now();
                        let (s8, _) = run_srs(&fst, &tables, o, target, 14, 8192);
                        srs8_us += t2.elapsed().as_micros();
                        srs8_calls += 1;
                        if s8 == Outcome::ProvedFalse {
                            if f_srs8.is_none() { f_srs8 = Some(o.locked as usize); }
                            if f_srs64.is_none() { f_srs64 = Some(o.locked as usize); }
                            if f_hyb8.is_none() { f_hyb8 = Some(o.locked as usize); }
                            if f_hyb64.is_none() { f_hyb64 = Some(o.locked as usize); }
                        } else if f_srs64.is_none() || (mf8 != Outcome::ProvedFalse && f_hyb64.is_none()) {
                            let s64 = if s8 == Outcome::Exhausted {
                                run_srs(&fst, &tables, o, target, 14, 65_536).0
                            } else {
                                s8
                            };
                            if s64 == Outcome::ProvedFalse {
                                if f_srs64.is_none() { f_srs64 = Some(o.locked as usize); }
                                if f_hyb64.is_none() { f_hyb64 = Some(o.locked as usize); }
                            } else if f_srs64.is_none() {
                                *srs64_ns.entry(format!("{:?}", s64)).or_insert(0) += 1;
                            }
                        }
                    }
                }
            }
            let fp = fp.unwrap_or(200) as usize;
            sum_sup += f_sup.unwrap_or(fp);
            sum_prod += f_prod.unwrap_or(fp);
            sum_srs_8k += f_srs8.unwrap_or(fp);
            sum_srs_64k += f_srs64.unwrap_or(fp);
            sum_hyb_8k += f_hyb8.unwrap_or(fp);
            sum_hyb_64k += f_hyb64.unwrap_or(fp);
        }

        let ng = n_games as f64;
        println!("=== TARGET {} (N={} dev wide_v2) ===", target, n_games);
        println!("  Supply-only              : {:.3}", sum_sup as f64 / ng);
        println!("  Prod Combo (s<=2, 8k)    : {:.3} (vs sup : {:+.3})", sum_prod as f64 / ng, (sum_prod as f64 - sum_sup as f64) / ng);
        println!("  CachedSRS (s<=2, 8k)     : {:.3} (vs prod: {:+.3})  mean {:.1} us/call", sum_srs_8k as f64 / ng, (sum_srs_8k as f64 - sum_prod as f64) / ng, srs8_us as f64 / srs8_calls.max(1) as f64);
        println!("  CachedSRS (s<=2, 64k)    : {:.3} (vs prod: {:+.3})  non-stop={:?}", sum_srs_64k as f64 / ng, (sum_srs_64k as f64 - sum_prod as f64) / ng, srs64_ns);
        println!("  Hybrid MemoFrag|SRS 8k   : {:.3} (vs prod: {:+.3})", sum_hyb_8k as f64 / ng, (sum_hyb_8k as f64 - sum_prod as f64) / ng);
        println!("  Hybrid MemoFrag|SRS 64k  : {:.3} (vs prod: {:+.3})", sum_hyb_64k as f64 / ng, (sum_hyb_64k as f64 - sum_prod as f64) / ng);
    }
    println!("Elapsed: {:.2?}", t0.elapsed());
}
