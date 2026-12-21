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
const MAX_SRS_CAP: usize = 20;

fn index(c: char) -> u8 {
    "IOTSZJL".find(c).expect("validated tetromino") as u8
}

#[derive(Deserialize)]
struct TraceLine {
    observation: Option<Observation>,
    pieces: Option<u16>,
    status: Option<String>,
}

#[derive(Clone, Copy, PartialEq, Eq, Hash)]
struct Cap {
    rows: [u16; MAX_SRS_CAP],
    len: usize,
}

impl Cap {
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

    /// Fast geometric check: can piece `p` fit ANY dig mask into hole `h` (ignoring reachability)?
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

fn min_preps_for_hole(cap: &Cap, h: usize) -> usize {
    let bit = 1u16 << h;
    let mut k = 0;
    while k < cap.len && (cap.rows[k] & bit) != 0 {
        k += 1;
    }
    if k == 0 {
        return 0;
    }
    let mut total_gap = 0usize;
    let mut max_row_rc = 0usize;
    for i in 0..k {
        let gap = ROW ^ cap.rows[i];
        total_gap += gap.count_ones() as usize;
        let rc = run_cover(gap);
        if rc > max_row_rc {
            max_row_rc = rc;
        }
    }
    max_row_rc.max((total_gap + 3) / 4)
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

struct DigTables {
    digs: [[Vec<[u16; 3]>; 10]; 7],
}
impl DigTables {
    fn new(fst: &FastShapeTable) -> Self {
        let mut digs: [[Vec<[u16; 3]>; 10]; 7] = Default::default();
        for (p, shape) in fst.shapes.iter().enumerate() {
            assert_eq!(color_to_idx(shape.color), p);
            for o in &shape.orients {
                for x in 0..=10 - o.mat_cols {
                    let m = o.row_masks.map(|r| r << x);
                    if m[0].count_ones() == 1 {
                        let h = m[0].trailing_zeros() as usize;
                        let tail = [m[1], m[2], m[3]];
                        if !digs[p][h].contains(&tail) {
                            digs[p][h].push(tail);
                        }
                    }
                }
            }
        }
        Self { digs }
    }
}

/// Full exact SRS+180° reachability BFS (including 1-row soft drop, mid-air tucks, spins, and 180° kicks).
/// Optimised: seeds every open-sky column at `y = peak_o1 ..= board.rows`, avoiding wasted BFS in open sky.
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
        cap: &Cap,
        h: usize,
        piece: u8,
        need_preps: bool,
        digs_out: &mut Vec<Cap>,
        preps_out: &mut Vec<Cap>,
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
        // Every cell at y >= board.rows is completely open sky.
        // For each (r, j0), all heights from peak_o1 up to board.rows are directly reachable by straight drop!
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

            // Left
            if !shape.intersects(&board, i0, j0 - 1, r) {
                let rk = (i0 + 4) as usize;
                let cb = 1u16 << ((j0 - 1 + 4) as u32);
                if rk < 32 && (self.seen[r][rk] & cb) == 0 {
                    self.seen[r][rk] |= cb;
                    self.queue.push((i0, j0 - 1, ru));
                }
            }
            // Right
            if !shape.intersects(&board, i0, j0 + 1, r) {
                let rk = (i0 + 4) as usize;
                let cb = 1u16 << ((j0 + 1 + 4) as u32);
                if rk < 32 && (self.seen[r][rk] & cb) == 0 {
                    self.seen[r][rk] |= cb;
                    self.queue.push((i0, j0 + 1, ru));
                }
            }
            // CW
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
            // CCW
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
            // 180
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
    cap: Cap,
    carry: u8,
    mask: u8,
    depth: usize,
    dug: usize,
    spare: usize,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
enum Outcome {
    ProvedFalse,
    Exhausted,
    SurvDugAll,
    SurvHorizon,
    SurvCeiling,
}

struct SrsQuery<'a> {
    fst: &'a FastShapeTable,
    dig_tables: &'a DigTables,
    obs: &'a Observation,
    known: &'a [u8],
    budget: usize,
    horizon: usize,
    node_limit: usize,
    nodes: usize,
    bfs: SrsBfs,
    failed: HashSet<SrsState>,
}

impl SrsQuery<'_> {
    fn possible(&mut self, s: SrsState) -> Result<Option<Outcome>, ()> {
        if s.dug == self.obs.garbage_rows as usize {
            return Ok(Some(Outcome::SurvDugAll));
        }
        if s.depth >= self.horizon {
            return Ok(Some(Outcome::SurvHorizon));
        }
        let h = hole(self.obs, s.dug);
        let max_total_preps =
            (self.budget - s.depth).saturating_sub(self.obs.remaining as usize - s.dug);
        if min_preps_for_hole(&s.cap, h) > max_total_preps {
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
        let mut all_preps: Vec<(u8, u8, Vec<Cap>)> = Vec::new();
        let mut hit_ceil_any = false;

        for &(p, carry) in choices {
            let allow_prep_p = can_prep && usize::from(p != O) <= s.spare;
            // Fast path: if no preps allowed for p and no geometric dig fits, skip BFS completely!
            if !allow_prep_p && !s.cap.has_any_geom_dig(&self.dig_tables.digs[p as usize][h]) {
                continue;
            }
            let mut digs = Vec::new();
            let mut preps = Vec::new();
            let hit_ceil = self.bfs.expand(
                self.fst,
                &s.cap,
                h,
                p,
                allow_prep_p,
                &mut digs,
                &mut preps,
            );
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
                all_preps.push((p, carry, preps));
            }
        }

        if !can_prep {
            return Ok(None);
        }
        if hit_ceil_any {
            return Ok(Some(Outcome::SurvCeiling));
        }
        for (p, carry, preps) in all_preps {
            let cost = usize::from(p != O);
            for cap in preps {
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
        }
        Ok(None)
    }
}

fn run_srs(
    fst: &FastShapeTable,
    dig_tables: &DigTables,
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
    let Some(cap) = Cap::from_obs_exact(obs) else {
        return (Outcome::SurvCeiling, 0);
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
        dig_tables,
        obs,
        known: &known[..n],
        budget,
        horizon,
        node_limit,
        nodes: 0,
        bfs: SrsBfs::new(),
        failed: HashSet::new(),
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
    let dig_tables = DigTables::new(&fst);
    let t0 = Instant::now();

    // Self-target soundness check across ALL traces (incl. flux_159)
    let mut false_stops = 0usize;
    let mut self_checked = 0usize;
    for path in &args[1..] {
        let reader = BufReader::new(File::open(path).unwrap());
        let mut obs_list = Vec::new();
        let mut finish_pieces = None;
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
                finish_pieces = tl.pieces;
            }
        }
        if let Some(fp) = finish_pieces {
            for o in &obs_list {
                let sup = Bound { target: fp }.supply_upper(o).unwrap();
                if sup >= o.remaining && sup - o.remaining <= 3 {
                    self_checked += 1;
                    let (out, _) = run_srs(&fst, &dig_tables, o, fp, 14, 4096);
                    if out == Outcome::ProvedFalse {
                        false_stops += 1;
                        eprintln!("SRS SOUNDNESS FAILURE on {} lock={} fp={}", path, o.locked, fp);
                    }
                }
            }
        }
    }
    println!(
        "Self-target SRS+180 soundness check: {} obs checked, {} false stops",
        self_checked, false_stops
    );

    for target in [159u16, 161u16] {
        let mut n_games = 0usize;
        let mut sum_supply = 0usize;
        let mut sum_prod = 0usize;
        let mut sum_srs_2k_s2 = 0usize;
        let mut sum_srs_8k_s2 = 0usize;
        let mut sum_srs_8k_s3 = 0usize;
        let mut sum_comb_s2 = 0usize;
        let mut sum_comb_s3 = 0usize;

        let mut srs_nonstop_s2: BTreeMap<String, usize> = BTreeMap::new();
        let mut srs_nonstop_s3: BTreeMap<String, usize> = BTreeMap::new();
        let mut total_srs_us = 0u128;
        let mut srs_calls = 0usize;

        for path in &args[1..] {
            if path.contains("flux_159") {
                continue;
            }
            let reader = BufReader::new(File::open(path).unwrap());
            let mut obs_list = Vec::new();
            let mut finish_pieces = None;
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
                    finish_pieces = tl.pieces;
                }
            }
            n_games += 1;
            let bound = Bound { target };
            let mut f_sup = None;
            let mut f_prod = None;
            let mut f_srs_2k_s2 = None;
            let mut f_srs_8k_s2 = None;
            let mut f_srs_8k_s3 = None;
            let mut f_comb_s2 = None;
            let mut f_comb_s3 = None;

            for o in &obs_list {
                let sup = bound.supply_upper(o).unwrap();
                let slack = sup as isize - o.remaining as isize;
                if f_sup.is_none() && sup < o.remaining {
                    f_sup = Some(o.locked as usize);
                }
                let prod_stop = bound.should_stop(o).unwrap();
                if f_prod.is_none() && prod_stop {
                    f_prod = Some(o.locked as usize);
                }
                if slack < 0 {
                    if f_srs_2k_s2.is_none() { f_srs_2k_s2 = Some(o.locked as usize); }
                    if f_srs_8k_s2.is_none() { f_srs_8k_s2 = Some(o.locked as usize); }
                    if f_srs_8k_s3.is_none() { f_srs_8k_s3 = Some(o.locked as usize); }
                    if f_comb_s2.is_none() { f_comb_s2 = Some(o.locked as usize); }
                    if f_comb_s3.is_none() { f_comb_s3 = Some(o.locked as usize); }
                    continue;
                }
                if slack <= 3 && (f_srs_8k_s3.is_none() || f_srs_8k_s2.is_none() || f_srs_2k_s2.is_none() || f_comb_s3.is_none() || f_comb_s2.is_none()) {
                    let ts = Instant::now();
                    let (o8, nodes) = run_srs(&fst, &dig_tables, o, target, 14, 8192);
                    total_srs_us += ts.elapsed().as_micros();
                    srs_calls += 1;

                    if o8 == Outcome::ProvedFalse {
                        if f_srs_8k_s3.is_none() { f_srs_8k_s3 = Some(o.locked as usize); }
                        if slack <= 2 && f_srs_8k_s2.is_none() { f_srs_8k_s2 = Some(o.locked as usize); }
                        if slack <= 2 && nodes <= 2048 && f_srs_2k_s2.is_none() { f_srs_2k_s2 = Some(o.locked as usize); }
                    } else {
                        if f_srs_8k_s3.is_none() {
                            *srs_nonstop_s3.entry(format!("{:?}", o8)).or_insert(0) += 1;
                        }
                        if slack <= 2 && f_srs_8k_s2.is_none() {
                            *srs_nonstop_s2.entry(format!("{:?}", o8)).or_insert(0) += 1;
                        }
                    }
                    if f_comb_s3.is_none() && (prod_stop || o8 == Outcome::ProvedFalse) {
                        f_comb_s3 = Some(o.locked as usize);
                    }
                    if slack <= 2 && f_comb_s2.is_none() && (prod_stop || o8 == Outcome::ProvedFalse) {
                        f_comb_s2 = Some(o.locked as usize);
                    }
                }
            }
            let fp = finish_pieces.unwrap_or(200) as usize;
            sum_supply += f_sup.unwrap_or(fp);
            sum_prod += f_prod.unwrap_or(fp);
            sum_srs_2k_s2 += f_srs_2k_s2.unwrap_or(fp);
            sum_srs_8k_s2 += f_srs_8k_s2.unwrap_or(fp);
            sum_srs_8k_s3 += f_srs_8k_s3.unwrap_or(fp);
            sum_comb_s2 += f_comb_s2.unwrap_or(fp);
            sum_comb_s3 += f_comb_s3.unwrap_or(fp);
        }

        println!("=== TARGET {} (N={} wide_v2 dev games) ===", target, n_games);
        println!("  Supply-only            : {:.3}", sum_supply as f64 / n_games as f64);
        println!("  Prod Combo (s<=2, 8k)  : {:.3} (vs sup : {:+.3})", sum_prod as f64 / n_games as f64, (sum_prod as f64 - sum_supply as f64) / n_games as f64);
        println!("  SRS+180 (s<=2, 2k)     : {:.3} (vs prod: {:+.3})", sum_srs_2k_s2 as f64 / n_games as f64, (sum_srs_2k_s2 as f64 - sum_prod as f64) / n_games as f64);
        println!("  SRS+180 (s<=2, 8k)     : {:.3} (vs prod: {:+.3})", sum_srs_8k_s2 as f64 / n_games as f64, (sum_srs_8k_s2 as f64 - sum_prod as f64) / n_games as f64);
        println!("  SRS+180 (s<=3, 8k)     : {:.3} (vs prod: {:+.3})", sum_srs_8k_s3 as f64 / n_games as f64, (sum_srs_8k_s3 as f64 - sum_prod as f64) / n_games as f64);
        println!("  Prod | SRS(s<=2,8k)    : {:.3} (vs prod: {:+.3})", sum_comb_s2 as f64 / n_games as f64, (sum_comb_s2 as f64 - sum_prod as f64) / n_games as f64);
        println!("  Prod | SRS(s<=3,8k)    : {:.3} (vs prod: {:+.3})", sum_comb_s3 as f64 / n_games as f64, (sum_comb_s3 as f64 - sum_prod as f64) / n_games as f64);
        println!("  SRS 8k non-stop (s<=2) : {:?}", srs_nonstop_s2);
        println!("  SRS 8k non-stop (s<=3) : {:?}", srs_nonstop_s3);
        println!("  SRS 8k mean latency    : {:.1} us/call ({} calls)", total_srs_us as f64 / srs_calls.max(1) as f64, srs_calls);
    }
    println!("Total elapsed: {:.2?}", t0.elapsed());
}
