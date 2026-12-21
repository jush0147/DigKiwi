//! Neon Next-Stage Study: 10-Column Official Jstris 100L Blind Evaluation
//! Comparing Exact Non-Anticipative Residual-Bag LogSumExp Branching (Zero Strategy Fusion)
//! vs Clairvoyant PIMC LogSumExp (H=10, worlds=8, width=48).
//!
//! Uses exact V2 zero-FP landings() ported verbatim from origin/main (295e1c0b),
//! strict Next-5, pure CPU, FinesseFinder-verified legal moves, and reads pre-registered
//! OS-random seeds from research/neon_risk_fusion/draw.json.

use block_stacker::{Config, Ruleset, Stacker};
use blockfish::ai::fast::{color_to_idx, FastBoard, FastPlace, FastPlaceGen, FastShapeTable};
use blockfish::ai::{BagTracker, BeamConfig, FastAI};
use blockfish::{Orientation, StackerExt};
use std::fs::File;
use std::io::Write;
use std::sync::atomic::{AtomicUsize, Ordering};
use std::sync::Arc;
use std::time::Instant;

const ROW: u64 = 1023;
const COL: u64 = 0x4010040100401;
const SIZE: usize = 4096;
const GOAL: i32 = -1_000_000;

#[derive(Clone, Copy, Default)]
struct Shape {
    mask: u64,
    range: u64,
    shifts: [u8; 4],
    dig: u16,
    rot: u8,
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

struct Piece {
    forms: Vec<Shape>,
    turns: [[Turn; 3]; 4],
    ind: [usize; 4],
}
impl Piece {
    fn new(piece: &blockfish::ai::fast::FastShape, forms: Vec<Shape>) -> Self {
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
        Self { forms, turns, ind }
    }

    /// Exact V2 zero-FP landings() ported verbatim from origin/main (295e1c0b),
    /// including horizontal-I y=5 truncation protection `& ((1u64 << 50) - 1)`.
    fn landings_v2(&self, a: u64, hole: u64) -> [u64; 4] {
        let mut valid = [0; 4];
        let mut rest = [0; 4];
        let mut drops = [0; 4];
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
            tucks |= rest[r] & roof;
        }
        if tucks == 0 {
            return drops;
        }
        let mut above = [0u128; 4];
        for (r, shape) in self.forms.iter().enumerate() {
            let [u, v, w, z] = shape.shifts;
            let collision = (a >> u) | (a >> v) | (a >> w) | (a >> z);
            let columns = (shape.range & ROW) as u128;
            let grid = ((1u128 << 100) - 1) / ROW as u128;
            above[r] = ((columns * grid)
                & !(((shape.range & ((1u64 << 50) - 1)) | collision) as u128))
                << 10;
        }
        let mut front = self.ind.map(|i| drops[i]);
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
                        let upper = above[self.ind[turn.to]];
                        let higher = if shift.offset >= 0 {
                            upper >> shift.offset
                        } else {
                            upper << -shift.offset
                        };
                        let suppressed = higher as u64 & shift.columns;
                        left &= !(hit.rotate_right(shift.delta) | suppressed);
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
                let add = moved & rest[i] & !seen[r];
                seen[r] |= add;
                front[r] = add;
                changed |= add;
                result[i] |= add;
            }
            if changed == 0 {
                break;
            }
        }
        result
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

struct Geom {
    shapes: [Piece; 7],
    weights: [i16; SIZE],
    fst: FastShapeTable,
}
impl Geom {
    fn new() -> Self {
        let fst = FastShapeTable::jstris_180();
        let shapes = std::array::from_fn(|p| {
            let mut forms = vec![];
            for (r, o) in fst.shapes[p].orients.iter().enumerate() {
                if (o.local_mat_idx as usize) < forms.len() {
                    continue;
                }
                let mask = o.row_masks.iter().rev().fold(0u64, |x, &v| (x << 10) | v as u64);
                let mut m = mask;
                let shifts = std::array::from_fn(|_| {
                    let s = m.trailing_zeros();
                    m &= m - 1;
                    s as u8
                });
                let range = ((1u64 << (11 - o.mat_cols)) - 1)
                    * (COL & ((1u64 << (10 * (7 - o.mat_rows))) - 1));
                let dig = if o.row_masks[0].count_ones() == 1 { o.row_masks[0] } else { 0 };
                forms.push(Shape { mask, range, shifts, dig, rot: r as u8 });
            }
            Piece::new(&fst.shapes[p], forms)
        });
        let mut weights = [0i16; SIZE];
        let txt = include_str!("../../../../../models/flux.txt");
        let mut it = txt.split_whitespace();
        for w in &mut weights {
            *w = it.next().unwrap().parse().unwrap();
        }
        assert!(it.next().is_none());
        Self { shapes, weights, fst }
    }
}

#[derive(Clone, Copy, Default)]
struct Move {
    pos: i8,
    rot: u8,
    piece: u8,
    swap: bool,
}

#[derive(Clone, Copy, Default)]
struct Item {
    roots: u128,
    cap: u64,
    cost: i32,
    hand: u8,
    d: u8,
}

#[derive(Clone, Copy)]
enum Mode {
    BagBranch(f64),   // Exact non-anticipative depth=n residual-bag branching with LogSumExp beta
    Pimc(f64),        // Clairvoyant PIMC H=10, worlds=8, width=48 with LogSumExp beta
}

struct RfSearcher {
    buf: Vec<Item>,
    table: Vec<usize>,
}
impl RfSearcher {
    fn new() -> Self {
        Self { buf: Vec::with_capacity(1024), table: vec![usize::MAX; 16384] }
    }

    #[allow(clippy::too_many_arguments)]
    fn layer(
        &mut self,
        geom: &Geom,
        layer: &[Item],
        dst: &mut Vec<Item>,
        holes: &[u64; 24],
        c: u8,
        rem: usize,
        depth: usize,
        w: usize,
        first: &mut Vec<Move>,
        held: bool,
        final_layer: bool,
    ) {
        self.buf.clear();
        let mut bound = i32::MAX;
        for parent in layer {
            let a = parent.cap;
            let d = parent.d as usize;
            let old = parent.hand;
            for (piece, hand, swap) in [(old, c, true), (c, old, false)] {
                if !swap && c == old {
                    continue;
                }
                let p = &geom.shapes[piece as usize];
                let land = p.landings_v2(a, holes[d]);
                for (shape, &bits) in p.forms.iter().zip(land.iter()) {
                    let mut spots = bits;
                    while spots != 0 {
                        let i = spots.trailing_zeros();
                        spots &= spots - 1;
                        let (placed, dd) = if i < 10 {
                            (a | ((shape.mask >> 10) << i), d + 1)
                        } else {
                            (a | (shape.mask << (i - 10)), d)
                        };
                        let cap = sift(placed);
                        let cost = if dd == rem {
                            GOAL
                        } else {
                            let penalty = predict(cap, hand, &holes[dd..], &geom.weights)
                                + 50 * (cap >> 30).count_ones() as i32
                                + 5 * cap.count_ones() as i32;
                            let factor = if final_layer { 1000 } else { 920 };
                            let tail = match rem - dd {
                                1 => 24,
                                2 => 16,
                                3 => 8,
                                _ => 0,
                            };
                            penalty - factor * dd as i32 - tail * cap.count_ones() as i32
                        };
                        if cost > bound {
                            continue;
                        }
                        let roots = if depth == 1 {
                            if first.len() == 128 {
                                continue;
                            }
                            let bit = 1 << first.len();
                            first.push(Move {
                                pos: i as i8 - 10,
                                piece,
                                rot: shape.rot,
                                swap: swap == held,
                            });
                            bit
                        } else {
                            parent.roots
                        };
                        self.buf.push(Item { cap, d: dd as u8, hand, cost, roots });
                        if self.buf.len() >= w * 4 && depth != 1 {
                            self.buf.select_nth_unstable_by_key(w * 2, |x| x.cost);
                            bound = self.buf[w * 2].cost;
                            self.buf.truncate(w * 2);
                        }
                    }
                }
            }
        }
        self.buf.sort_unstable_by_key(|x| x.cost);
        dst.clear();
        let mut cutoff = i32::MAX;
        for x in &self.buf {
            if x.cost > cutoff {
                break;
            }
            let hash = (x.cap | ((1 + x.hand as u64) << 60)).wrapping_mul(0x9e3779b97f4a7c15);
            let slot = &mut self.table[(hash >> 50) as usize];
            if let Some(y) = dst.get_mut(*slot) {
                if y.cap == x.cap && y.hand == x.hand && y.d == x.d {
                    y.roots |= x.roots;
                    continue;
                }
            }
            if dst.len() < w {
                *slot = dst.len();
                dst.push(*x);
                if dst.len() == w || x.cost == GOAL {
                    cutoff = x.cost;
                }
            }
        }
        for x in dst.iter() {
            let hash = (x.cap | ((1 + x.hand as u64) << 60)).wrapping_mul(0x9e3779b97f4a7c15);
            self.table[(hash >> 50) as usize] = usize::MAX;
        }
    }

    fn choose_move(
        &mut self,
        geom: &Geom,
        ai: &mut FastAI,
        snap: &blockfish::ai::Snapshot,
        g: usize,
        rem: usize,
        mask0: u8,
        mode: Mode,
    ) -> Vec<blockfish::Input> {
        let b = FastBoard::from_basic_matrix(&snap.matrix, g as u16);
        let fallback = |ai: &mut FastAI| {
            let mut legal = vec![];
            FastPlaceGen::new().generate_for_state(
                &geom.fst,
                &b,
                Some(color_to_idx(snap.queue[0]) as u8),
                Some(color_to_idx(snap.hold.unwrap_or(snap.queue[1])) as u8),
                &mut legal,
            );
            legal.sort_by_key(|m| {
                let mut board = b;
                let (_, dug, _) = board.place_and_sift(
                    &geom.fst.shapes[m.color_idx as usize].orients[m.tf.2 as usize],
                    m.norm_i,
                    m.norm_j,
                );
                let vol: i32 = board.col_heights().iter().map(|h| *h as i32).sum();
                vol + board.rows as i32 * 6 - dug as i32 * 12
            });
            legal.into_iter().find_map(|m| ai.inputs_for_place(&snap.matrix, m)).unwrap()
        };
        if b.rows as usize > g + 6 {
            return fallback(ai);
        }
        let mut cap = 0u64;
        for y in (g..b.rows as usize).rev() {
            cap = (cap << 10) | (b.data[y] as u64 & ROW);
        }
        let mut holes = [0u64; 24];
        for d in 0..g {
            holes[d] = (!b.data[g - 1 - d]) as u64 & ROW;
        }
        let mut q = [0u8; 24];
        let mut n = 0usize;
        for &c in snap.hold.iter().chain(snap.queue.iter()) {
            q[n] = color_to_idx(c) as u8;
            n += 1;
        }
        let mut mask = mask0;
        if mask.count_ones() == 1 {
            q[n] = mask.trailing_zeros() as u8;
            n += 1;
            mask = 127;
        }
        let horizon = match mode {
            Mode::BagBranch(_) => n,
            Mode::Pimc(_) => 10,
        };
        let shared = (n - 1).min(if g == rem { n } else { g }).min(horizon);
        let mut first = Vec::new();
        let mut prefix = vec![Item { cap, hand: q[0], ..Default::default() }];
        let mut tmp = Vec::new();
        for depth in 1..=shared {
            self.layer(geom, &prefix, &mut tmp, &holes, q[depth], rem, depth, 192, &mut first, snap.hold.is_some(), depth == shared);
            std::mem::swap(&mut prefix, &mut tmp);
            if prefix.is_empty() {
                return fallback(ai);
            }
            if prefix[0].cost == GOAL {
                break;
            }
        }

        let mut available = 0u128;
        for x in &prefix { available |= x.roots; }

        let (beta, is_pimc) = match mode {
            Mode::BagBranch(bt) => (bt, false),
            Mode::Pimc(bt) => (bt, true),
        };

        // PRNG seeded STRICTLY from public board state (cap, rem, g) — zero hidden info!
        let mut rng = 0x519633d25dcd4e1u64 ^ cap.wrapping_mul(0x9e3779b97f4a7c15) ^ ((rem as u64) << 8) ^ (g as u64);
        let mut roll = || {
            rng ^= rng << 13;
            rng ^= rng >> 7;
            rng ^= rng << 17;
            (rng >> 32) as u32
        };

        let mut branch_best_costs: Vec<[i32; 128]> = Vec::new();
        let mut branch_globals: Vec<i32> = Vec::new();

        if available.count_ones() > 1 && prefix[0].cost != GOAL && horizon > shared {
            let mut layer = Vec::new();
            if !is_pimc {
                // Exact non-anticipative residual-bag branching at depth = n (ZERO Strategy Fusion!)
                for j in g..24 {
                    loop {
                        let x = (roll() % 18 + 1) / 2;
                        let col = 1u64 << x;
                        if holes[j - 1] != col { holes[j] = col; break; }
                    }
                }
                let mut m = mask;
                while m != 0 {
                    let p_branch = m.trailing_zeros() as u8;
                    m &= m - 1;
                    let mut q_loc = q;
                    q_loc[n] = p_branch;
                    layer.clear();
                    layer.extend_from_slice(&prefix[..prefix.len().min(64)]);
                    let mut ok = true;
                    for depth in (shared + 1)..=n {
                        self.layer(geom, &layer, &mut tmp, &holes, q_loc[depth], rem, depth, 64, &mut first, true, depth == n);
                        if tmp.is_empty() { ok = false; break; }
                        std::mem::swap(&mut layer, &mut tmp);
                        if layer[0].cost == GOAL { break; }
                    }
                    if !ok || layer.is_empty() { continue; }
                    let gbest = layer[0].cost;
                    let mut rc = [i32::MAX; 128];
                    for x in &layer {
                        let mut bits = x.roots;
                        while bits != 0 {
                            let idx = bits.trailing_zeros() as usize;
                            bits &= bits - 1;
                            if x.cost < rc[idx] { rc[idx] = x.cost; }
                        }
                    }
                    branch_best_costs.push(rc);
                    branch_globals.push(gbest);
                }
            } else {
                // Clairvoyant PIMC (H=10, worlds=8, width=48)
                let worlds = 8usize;
                for w_idx in 0..worlds {
                    let mut m = mask;
                    for j in n..=horizon {
                        if m == 0 { m = 127; }
                        let mut p = m;
                        let idx = if j == n {
                            w_idx as u32 % m.count_ones()
                        } else {
                            roll() % m.count_ones()
                        };
                        for _ in 0..idx { p &= p - 1; }
                        q[j] = p.trailing_zeros() as u8;
                        m ^= 1 << q[j];
                    }
                    for j in g..24 {
                        loop {
                            let x = (roll() % 18 + 1) / 2;
                            let col = 1u64 << x;
                            if holes[j - 1] != col { holes[j] = col; break; }
                        }
                    }
                    layer.clear();
                    layer.extend_from_slice(&prefix[..prefix.len().min(48)]);
                    let mut ok = true;
                    for depth in (shared + 1)..=horizon {
                        self.layer(geom, &layer, &mut tmp, &holes, q[depth], rem, depth, 48, &mut first, true, depth == horizon);
                        if tmp.is_empty() { ok = false; break; }
                        std::mem::swap(&mut layer, &mut tmp);
                        if layer[0].cost == GOAL { break; }
                    }
                    if !ok || layer.is_empty() { continue; }
                    let gbest = layer[0].cost;
                    let mut rc = [i32::MAX; 128];
                    for x in &layer {
                        let mut bits = x.roots;
                        while bits != 0 {
                            let idx = bits.trailing_zeros() as usize;
                            bits &= bits - 1;
                            if x.cost < rc[idx] { rc[idx] = x.cost; }
                        }
                    }
                    branch_best_costs.push(rc);
                    branch_globals.push(gbest);
                }
            }
        }

        // Exact LogSumExp Certainty Equivalent CE_beta(root) over branches:
        //   reward r(root, k) = -(best_cost(root, k) - anchor_k) / 1000.0  (in lines, higher is BETTER!)
        //   CE_0(root) = mean_k r(root, k)
        //   CE_beta(root) = (1/beta) * log( mean_k exp(beta * r(root, k)) )
        // If root fell out of beam in branch k, assign floor reward = -2.5 lines (clamped relative to anchor_k).
        let mut order: Vec<(f64, usize)> = Vec::new();
        let mut prefix_best = [i32::MAX; 128];
        for x in &prefix {
            let mut bits = x.roots;
            while bits != 0 {
                let idx = bits.trailing_zeros() as usize;
                bits &= bits - 1;
                if x.cost < prefix_best[idx] { prefix_best[idx] = x.cost; }
            }
        }

        if branch_best_costs.is_empty() || prefix[0].cost == GOAL {
            let mut bits = available;
            while bits != 0 {
                let idx = bits.trailing_zeros() as usize;
                bits &= bits - 1;
                order.push((-(prefix_best[idx] as f64), idx));
            }
        } else {
            let nb = branch_best_costs.len();
            let ln_nb = (nb as f64).ln();
            let mut bits = available;
            while bits != 0 {
                let idx = bits.trailing_zeros() as usize;
                bits &= bits - 1;
                let mut rs = [0.0f64; 16];
                let mut any_goal = false;
                for k in 0..nb {
                    let c_rk = branch_best_costs[k][idx];
                    if c_rk == GOAL {
                        any_goal = true;
                        rs[k] = 10.0;
                    } else if c_rk == i32::MAX {
                        rs[k] = -2.5;
                    } else {
                        let r_val = -((c_rk - branch_globals[k]) as f64) / 1000.0;
                        rs[k] = r_val.clamp(-2.5, 2.5);
                    }
                }
                let ce = if any_goal {
                    100.0 + rs[..nb].iter().sum::<f64>() / nb as f64
                } else if beta.abs() < 1e-9 {
                    rs[..nb].iter().sum::<f64>() / nb as f64
                } else {
                    let mut m = f64::NEG_INFINITY;
                    for &rv in &rs[..nb] {
                        let z = beta * rv;
                        if z > m { m = z; }
                    }
                    let s: f64 = rs[..nb].iter().map(|&rv| (beta * rv - m).exp()).sum();
                    (m + s.ln() - ln_nb) / beta
                };
                // Tiny tie-breaker from prefix score
                let tie = -((prefix_best[idx] - prefix[0].cost) as f64) * 1e-6;
                order.push((ce + tie, idx));
            }
        }

        order.sort_by(|a, b| b.0.partial_cmp(&a.0).unwrap());
        for (_, idx) in order {
            let m = first[idx];
            let o = &geom.fst.shapes[m.piece as usize].orients[m.rot as usize];
            let y = (m.pos + 10) as i16 / 10 + g as i16 - 1;
            let x = (m.pos + 10) as i16 % 10;
            let fp = FastPlace {
                norm_i: y,
                norm_j: x,
                color_idx: m.piece,
                did_hold: m.swap,
                tf: (y - o.offset.0, x - o.offset.1, Orientation::from_u8(m.rot).unwrap()),
            };
            if let Some(keys) = ai.inputs_for_place(&snap.matrix, fp) {
                return keys;
            }
        }
        fallback(ai)
    }
}

fn play_100l(geom: &Geom, seed: u64, mode: Mode) -> (usize, bool, bool, usize, usize, usize, u64) {
    let t0 = Instant::now();
    let mut ai = FastAI::new(BeamConfig { jstris_official_rules: true, ..Default::default() });
    let mut sr = RfSearcher::new();
    let mut bag = BagTracker::new();
    let mut st = Stacker::new(Ruleset::jstris_180().into(), Config::jstris_100l(Some(seed)));
    let mut rem = 100usize;
    let mut locks = 0usize;
    let mut o_locks = 0usize;
    let mut non_o_z = 0usize;
    let mut max_cap_h = 0usize;

    while rem > 0 && locks < 260 && !st.is_top_out() {
        let Some(snap) = st.snapshot() else { break };
        let g = st.garbage_rows();
        let cap_h = (snap.matrix.rows() as usize).saturating_sub(g);
        if cap_h > max_cap_h { max_cap_h = cap_h; }
        let mask = bag.observe(snap.hold, &snap.queue);
        let keys = sr.choose_move(geom, &mut ai, &snap, g, rem, mask, mode);
        let did_hold = keys.first() == Some(&blockfish::Input::Hold);
        let used = if did_hold { snap.hold.unwrap_or(snap.queue[1]) } else { snap.queue[0] };
        let is_o = used.as_char() == 'O';
        if is_o { o_locks += 1; }
        for k in keys {
            match k {
                blockfish::Input::Hold => { st.hold(); }
                blockfish::Input::Left => { st.move_horizontal(-1); }
                blockfish::Input::Right => { st.move_horizontal(1); }
                blockfish::Input::CW => { st.rotate(1); }
                blockfish::Input::CCW => { st.rotate(-1); }
                blockfish::Input::Rot180 => { st.rotate(2); }
                blockfish::Input::SD => { st.sonic_drop(); }
                blockfish::Input::HD => {}
            }
        }
        let (_, ds) = st.hard_drop();
        if ds == 0 && !is_o { non_o_z += 1; }
        rem = rem.saturating_sub(ds);
        locks += 1;
    }
    let fin = rem == 0 && !st.is_top_out();
    (locks, fin, st.is_top_out(), o_locks, non_o_z, max_cap_h, t0.elapsed().as_millis() as u64)
}

fn main() {
    let t0 = Instant::now();
    let draw_text = std::fs::read_to_string("research/neon_risk_fusion/draw.json")
        .expect("draw.json must exist before running rf_10col_eval");
    let draw_json: serde_json::Value = serde_json::from_str(&draw_text).unwrap();
    let seeds: Vec<u64> = draw_json["seeds"]
        .as_array()
        .unwrap()
        .iter()
        .map(|v| v.as_str().unwrap().parse::<u64>().unwrap())
        .collect();
    let n_seeds = seeds.len();
    println!("=== 10-Col Risk-Fusion Blind Eval (N={n_seeds} fresh OS-random seeds x 6 modes) ===");

    let geom = Arc::new(Geom::new());
    let modes: Vec<(&'static str, Mode)> = vec![
        ("bag_averse_m08", Mode::BagBranch(-0.8)),
        ("bag_neutral_00", Mode::BagBranch(0.0)),
        ("bag_seek_p08", Mode::BagBranch(0.8)),
        ("bag_seek_p20", Mode::BagBranch(2.0)),
        ("pimc_neutral_00", Mode::Pimc(0.0)),
        ("pimc_seek_p20", Mode::Pimc(2.0)),
    ];
    let jobs: Vec<(usize, u64, &'static str, Mode)> = seeds
        .iter()
        .enumerate()
        .flat_map(|(i, &s)| modes.iter().map(move |&(nm, m)| (i, s, nm, m)))
        .collect();
    let total_jobs = jobs.len();
    let jobs_arc = Arc::new(jobs);
    let next = Arc::new(AtomicUsize::new(0));
    let done = Arc::new(AtomicUsize::new(0));
    let out = Arc::new(std::sync::Mutex::new(Vec::with_capacity(total_jobs)));

    let mut handles = Vec::new();
    for _ in 0..4 {
        let g = Arc::clone(&geom);
        let j = Arc::clone(&jobs_arc);
        let n = Arc::clone(&next);
        let d = Arc::clone(&done);
        let o = Arc::clone(&out);
        handles.push(std::thread::spawn(move || loop {
            let idx = n.fetch_add(1, Ordering::Relaxed);
            if idx >= j.len() { break; }
            let (si, sd, nm, m) = j[idx];
            let (pcs, fin, top, ol, nz, mch, ms) = play_100l(&g, sd, m);
            o.lock().unwrap().push((si, sd, nm, pcs, fin, top, ol, nz, mch, ms));
            let c = d.fetch_add(1, Ordering::Relaxed) + 1;
            if c % 64 == 0 || c == total_jobs {
                eprintln!("  rf_10col progress: {c}/{total_jobs}");
            }
        }));
    }
    for h in handles { h.join().unwrap(); }

    let mut rows = out.lock().unwrap().clone();
    rows.sort_by_key(|r| (r.2, r.0));
    let out_path = format!("research/neon_risk_fusion/results/rf_10col_{n_seeds}g.csv");
    let mut csv = File::create(&out_path).unwrap();
    writeln!(csv, "seed_idx,seed,mode,pieces,finished,top_out,o_locks,non_o_z,max_cap_h,cpu_ms").unwrap();
    for r in &rows {
        writeln!(csv, "{},{},{},{},{},{},{},{},{},{}",
            r.0, r.1, r.2, r.3, r.4 as u8, r.5 as u8, r.6, r.7, r.8, r.9).unwrap();
    }
    for &(nm, _) in &modes {
        let sub: Vec<_> = rows.iter().filter(|r| r.2 == nm && r.4).collect();
        let top = rows.iter().filter(|r| r.2 == nm && r.5).count();
        let mean = sub.iter().map(|r| r.3 as f64).sum::<f64>() / sub.len().max(1) as f64;
        let ms = rows.iter().filter(|r| r.2 == nm).map(|r| r.9 as f64).sum::<f64>() / n_seeds as f64;
        println!("  {nm:16}: {}/{n_seeds} fin | topout={top} | mean={mean:.2} | {ms:.1} ms/g", sub.len());
    }
    println!("Saved {out_path} in {:.2}s", t0.elapsed().as_secs_f64());
}

#[cfg(test)]
mod tests {
    use super::*;

    /// Verify exact V2 landings() has ZERO false positives against full FastPlaceGen
    /// on 2,000 random 6-row boards x 7 pieces (14,000 differential checks).
    #[test]
    fn test_v2_landings_zero_fp_sample() {
        let geom = Geom::new();
        let mut gen = FastPlaceGen::new();
        let mut rng = 0x2026_1221_CAFE_BABEu64;
        let mut next = || {
            rng ^= rng << 13;
            rng ^= rng >> 7;
            rng ^= rng << 17;
            rng
        };
        let mut checked = 0usize;
        for _ in 0..2_000 {
            let hole_col = (next() % 10) as usize;
            let hole = 1u64 << hole_col;
            let density_pct = 15 + (next() % 65);
            let mut cap = 0u64;
            for y in 0..6 {
                let mut r = 0u64;
                for x in 0..10 {
                    if (next() % 100) < density_pct {
                        r |= 1 << x;
                    }
                }
                if r == ROW { r &= !(1 << (next() % 10)); }
                cap |= r << (y * 10);
            }
            // Build matching FastBoard with 1 garbage row + 6 cap rows
            let mut mat = blockfish::BasicMatrix::with_cols(10);
            for x in 0..10 {
                if x != hole_col { mat.set((0, x as u16)); }
            }
            for y in 0..6 {
                let rm = (cap >> (y * 10)) & ROW;
                for x in 0..10 {
                    if (rm & (1 << x)) != 0 {
                        mat.set(((y + 1) as u16, x as u16));
                    }
                }
            }
            let fb = FastBoard::from_basic_matrix(&mat, 1);
            for p in 0..7usize {
                let v2 = geom.shapes[p].landings_v2(cap, hole);
                let mut legal = Vec::new();
                gen.generate_for_state(&geom.fst, &fb, Some(p as u8), None, &mut legal);
                let mut truth = [0u64; 4];
                for m in &legal {
                    let y = m.norm_i; // relative to garbage row 0: y=0 is dig, y=1..6 is cap row 0..5
                    let x = m.norm_j;
                    if y >= 0 && y < 6 && x >= 0 && x < 10 {
                        let bit = (y as u32) * 10 + (x as u32);
                        let li = geom.shapes[p].ind[m.tf.2 as usize];
                        truth[li] |= 1u64 << bit;
                    }
                }
                for li in 0..geom.shapes[p].forms.len() {
                    let fp = v2[li] & !truth[li];
                    assert_eq!(
                        fp, 0,
                        "FALSE POSITIVE in landings_v2! piece={p} form={li} hole={hole_col} cap={cap:#x} fp={fp:#x}"
                    );
                }
                checked += 1;
            }
        }
        assert_eq!(checked, 14_000);
    }
}
