//! Gravity-bounded non-clairvoyant endgame deadline verifier.
//! Runs common-random-number (CRN) non-clairvoyant Jstris continuations
//! from strictly visible state (Next-5 + visible garbage + legal bag mask)
//! to maximize true P(finish <= target_locks) during target-chasing endgame.
use super::*;
use crate::ai::fast::idx_to_color;
use crate::BasicMatrix;
use std::sync::atomic::{AtomicUsize, Ordering};

#[derive(Debug, Clone, Copy)]
pub struct Config {
    pub top_k: usize,
    pub rollouts: usize,
    pub follower_w: usize,
    pub follower_width: usize,
    pub follower_worlds: usize,
}

impl Default for Config {
    fn default() -> Self {
        Self {
            top_k: 4,
            rollouts: 32,
            follower_w: 192,
            follower_width: 64,
            follower_worlds: 12,
        }
    }
}

struct Future {
    pieces: [u8; 16],
    holes: [u16; 16],
}

#[inline]
fn splitmix64(state: &mut u64) -> u64 {
    *state = state.wrapping_add(0x9e3779b97f4a7c15);
    let mut z = *state;
    z = (z ^ (z >> 30)).wrapping_mul(0xbf58476d1ce4e5b9);
    z = (z ^ (z >> 27)).wrapping_mul(0x94d049bb133111eb);
    z ^ (z >> 31)
}

#[inline]
fn non_o_supply_ids(left: usize, hold: u8, queue: &[u8; 6], bag_mask: u8) -> usize {
    let mut unknown = left + 1;
    let mut usable = 0usize;
    let source = [hold, queue[0], queue[1], queue[2], queue[3], queue[4], queue[5]];
    for &p in source.iter().take(left + 1) {
        // Piece index 1 is 'O' ("IOTSZJL")
        usable += usize::from(p != 1);
        unknown -= 1;
    }
    let residual = bag_mask.count_ones() as usize;
    let later = unknown.saturating_sub(residual);
    usable
        + unknown.min(residual - usize::from((bag_mask & 2) != 0))
        + (later / 7) * 6
        + (later % 7).min(6)
}

#[derive(Clone)]
struct SimState {
    board: FastBoard,
    hold: u8,
    queue: [u8; 6],
    bag_mask: u8,
    rem: usize,
    locks: usize,
    piece_cursor: usize,
    hole_cursor: usize,
}

impl SimState {
    fn to_snapshot(&self) -> Snapshot {
        let mut matrix = BasicMatrix::with_cols(10);
        for y in 0..self.board.rows as usize {
            let row = self.board.data[y];
            for x in 0..10 {
                if (row & (1u16 << x)) != 0 {
                    matrix.set((y as u16, x));
                }
            }
        }
        Snapshot {
            matrix,
            hold: Some(idx_to_color(self.hold as usize)),
            queue: self
                .queue
                .iter()
                .map(|&id| idx_to_color(id as usize))
                .collect(),
        }
    }

    fn apply_move(&mut self, fst: &FastShapeTable, mv: Move, future: &Future) -> Result<bool, ()> {
        let g = self.board.garbage_rows as usize;
        let o = &fst.shapes[mv.piece as usize].orients[mv.rot as usize];
        let y = (mv.pos + 10) as i16 / 10 + g as i16 - 1;
        let x = (mv.pos + 10) as i16 % 10;
        if mv.swap {
            self.hold = self.queue[0];
        }
        let (lines_cleared, ds_cleared, _) = self.board.place_and_sift(o, y, x);
        if ds_cleared as usize >= self.rem {
            self.rem = 0;
            self.locks += 1;
            return Ok(true);
        }
        self.rem -= ds_cleared as usize;
        self.locks += 1;

        let g_after = self.board.garbage_rows as usize;
        let unspawned = self.rem.saturating_sub(g_after);
        let mut refill_n = if lines_cleared == 0 {
            9usize.saturating_sub(g_after)
        } else if ds_cleared == 0 {
            0
        } else if g_after < 3 {
            1
        } else {
            0
        };
        refill_n = refill_n.min(unspawned);

        if refill_n > 0 {
            let old_rows = self.board.rows as usize;
            let new_rows = old_rows + refill_n;
            if new_rows > 20 || self.hole_cursor + refill_n > future.holes.len() {
                return Err(());
            }
            for row_i in (0..old_rows).rev() {
                self.board.data[row_i + refill_n] = self.board.data[row_i];
            }
            for k in 0..refill_n {
                let hole_col = future.holes[self.hole_cursor + k];
                // Newest garbage enters at row 0; push sequentially from top of refill down to 0.
                self.board.data[refill_n - 1 - k] = 1023u16 ^ (1u16 << hole_col);
            }
            self.hole_cursor += refill_n;
            self.board.rows = new_rows as u8;
            self.board.garbage_rows = (g_after + refill_n) as u8;
        }

        // Advance queue with legal next piece from future stream
        for i in 0..5 {
            self.queue[i] = self.queue[i + 1];
        }
        let next_p = future.pieces[self.piece_cursor];
        self.piece_cursor += 1;
        self.queue[5] = next_p;
        if self.bag_mask == (1u8 << next_p) {
            self.bag_mask = 127;
        } else {
            self.bag_mask ^= 1u8 << next_p;
        }

        if self.board.rows as usize > (self.board.garbage_rows as usize) + 6 {
            return Err(());
        }
        Ok(false)
    }
}

impl Pilot {
    fn make_deadline_follower(&self, target_locks: usize, cfg: Config) -> Pilot {
        #[cfg(feature = "convert-study")]
        let mut follower = Self::study(Strategy::WideV2);
        #[cfg(not(feature = "convert-study"))]
        let mut follower = Self::new(false);
        follower.flux.leaf = self.flux.leaf.clone();
        // Omit heavy FINAL=64 net inside fast endgame rollout follower (Leaf tables + exact GOAL suffice).
        follower.flux.net = None;
        follower.target_locks = Some(target_locks);
        follower.deadline_all_roots = true;
        follower.narrow_endgame = Some((cfg.follower_w, cfg.follower_width, cfg.follower_worlds));
        follower
    }

    pub(super) fn eval_deadline_nc(
        &self,
        s: &Snapshot,
        ctx: GameContext,
        locks: usize,
        target_locks: usize,
        first: &[Move],
        order: &[((i64, i64), usize)],
        cfg: Config,
    ) -> Option<usize> {
        let g = ctx.garbage_rows? as usize;
        let rem = ctx.remaining_garbage? as usize;
        let raw_mask = ctx.next_bag_mask?;
        let hold_id = color_to_idx(s.hold?) as u8;
        let mut q_ids = [0u8; 6];
        for i in 0..6 {
            q_ids[i] = color_to_idx(s.queue[i]) as u8;
        }
        let base_board = FastBoard::from_basic_matrix(&s.matrix, g as u16);

        // Build up to top_k distinct candidate moves from order.
        let mut cands: Vec<(usize, Move)> = Vec::with_capacity(cfg.top_k);
        for (pos, &(_, idx)) in order.iter().enumerate() {
            if cands.len() >= cfg.top_k {
                break;
            }
            let mv = first[idx];
            // Deduplicate identical moves
            if cands.iter().any(|&(_, m)| m.pos == mv.pos && m.piece == mv.piece && m.rot == mv.rot && m.swap == mv.swap) {
                continue;
            }
            cands.push((pos, mv));
        }
        if cands.len() < 2 {
            return None;
        }

        // Deterministic seed strictly from visible state.
        let mut seed = 0x7a3b9c5d1e2f4081u64
            ^ ((locks as u64).wrapping_mul(0x9e3779b97f4a7c15))
            ^ ((rem as u64) << 16)
            ^ ((g as u64) << 24)
            ^ ((raw_mask as u64) << 32)
            ^ ((hold_id as u64) << 40);
        for y in 0..base_board.rows as usize {
            seed = seed.rotate_left(7) ^ (base_board.data[y] as u64).wrapping_mul(0xbf58476d1ce4e5b9);
        }
        for &p in &q_ids {
            seed = seed.rotate_left(5) ^ (p as u64).wrapping_mul(0x94d049bb133111eb);
        }

        let bottom_hole = if g > 0 {
            ((!base_board.data[0]) & 1023).trailing_zeros() as u16
        } else {
            0
        };

        // Pre-deal CRN futures (piece stream + hole stream).
        let mut futures = Vec::with_capacity(cfg.rollouts);
        for _ in 0..cfg.rollouts {
            let mut pieces = [0u8; 16];
            let mut m = raw_mask;
            for p_slot in &mut pieces {
                if m == 0 {
                    m = 127;
                }
                let cnt = m.count_ones();
                let pick = (splitmix64(&mut seed) as u32) % cnt;
                let mut bits = m;
                for _ in 0..pick {
                    bits &= bits - 1;
                }
                let id = bits.trailing_zeros() as u8;
                *p_slot = id;
                m ^= 1u8 << id;
            }
            let mut holes = [0u16; 16];
            let mut prev_h = bottom_hole;
            for h_slot in &mut holes {
                loop {
                    let col = (((splitmix64(&mut seed) as u32) % 18 + 1) / 2) as u16;
                    if col != prev_h {
                        *h_slot = col;
                        prev_h = col;
                        break;
                    }
                }
            }
            futures.push(Future { pieces, holes });
        }

        let base_state = SimState {
            board: base_board,
            hold: hold_id,
            queue: q_ids,
            bag_mask: raw_mask,
            rem,
            locks,
            piece_cursor: 0,
            hole_cursor: 0,
        };

        let threads = (1 + self.crew.len()).min(cfg.rollouts).max(1);
        let next_idx = AtomicUsize::new(0);
        let n_cands = cands.len();

        let partial_wins: Vec<Vec<usize>> = std::thread::scope(|scope| {
            let mut handles = Vec::with_capacity(threads);
            for _ in 0..threads {
                let mut follower = self.make_deadline_follower(target_locks, cfg);
                let futures_ref = &futures;
                let cands_ref = &cands;
                let base_ref = &base_state;
                let next_ref = &next_idx;
                let fst_ref = &self.fst;
                handles.push(scope.spawn(move || {
                    let mut wins = vec![0usize; n_cands];
                    loop {
                        let fi = next_ref.fetch_add(1, Ordering::Relaxed);
                        if fi >= futures_ref.len() {
                            break;
                        }
                        let fut = &futures_ref[fi];
                        for (ci, &(_, first_mv)) in cands_ref.iter().enumerate() {
                            let mut st = base_ref.clone();
                            let won = match st.apply_move(fst_ref, first_mv, fut) {
                                Ok(true) => true,
                                Err(()) => false,
                                Ok(false) => {
                                    let mut ok = false;
                                    loop {
                                        let left_now = target_locks.saturating_sub(st.locks);
                                        if st.rem > left_now {
                                            break;
                                        }
                                        if non_o_supply_ids(left_now, st.hold, &st.queue, st.bag_mask) < st.rem {
                                            break;
                                        }
                                        let snap = st.to_snapshot();
                                        let gctx = GameContext {
                                            garbage_rows: Some(st.board.garbage_rows as u16),
                                            remaining_garbage: Some(st.rem as u16),
                                            next_bag_mask: Some(st.bag_mask),
                                        };
                                        follower.plan(None, &snap, gctx, st.locks);
                                        let Some(&(mv, _)) = follower.ranked.first() else {
                                            break;
                                        };
                                        match st.apply_move(fst_ref, mv, fut) {
                                            Ok(true) => {
                                                ok = true;
                                                break;
                                            }
                                            Ok(false) => continue,
                                            Err(()) => break,
                                        }
                                    }
                                    ok
                                }
                            };
                            if won {
                                wins[ci] += 1;
                            }
                        }
                    }
                    wins
                }));
            }
            handles.into_iter().map(|h| h.join().unwrap()).collect()
        });

        let mut total_wins = vec![0usize; n_cands];
        for pw in partial_wins {
            for i in 0..n_cands {
                total_wins[i] += pw[i];
            }
        }

        // Pick argmax wins; break ties by original fix_all_48w order (smallest ci).
        let mut best_ci = 0usize;
        for ci in 1..n_cands {
            if total_wins[ci] > total_wins[best_ci] {
                best_ci = ci;
            }
        }
        Some(cands[best_ci].0)
    }
}
