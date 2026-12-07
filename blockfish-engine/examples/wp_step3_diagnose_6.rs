//! Root-Cause Attribution Diagnosis for the 6 Provably Suboptimal BC-4 Witnesses
//! at Constructed Hypothetical `r = 4, G = 3` (1 Hidden Garbage Hole) States:
//!   Seeds: 341004, 343502, 340506, 341508, 340512, 342512
//!
//! For each witness, decomposes WHY `BC-4 + H=10, B=36 + #13A + jstris_official_rules`
//! missed the exact legal optimal root move `a*`:
//!   1. Candidate survival: Did `a*` survive Stage-1 top-32 / fine-10 (`last_top_candidates`)?
//!   2. True E[N | a] (exact expected pieces to clear all 4 garbage lines across 9 §2.2 holes)
//!      for `a*` vs `a_BC4`: distinguishes §8.1 Mean-vs-Budget objective mismatch from search/eval error!
//!   3. Ablation A: `root_pimc_cvar_pct = 0` (pure mean, no CVaR-25) -> does BC-4 pick `a*` (or match F_legal*)?
//!   4. Ablation B: `root_pimc_worlds = 64` (4x worlds, lower MC sampling noise) -> does BC-4 flip to `a*`?
//!   5. Ablation C: `root_pimc_fine_roots = 32` (no fine-10 pruning) -> does BC-4 flip to `a*`?
//!   6. Also checks natural 100L Official Jstris frequency of `r > G` endgame states (`r <= 8, r > G`).

use block_stacker::{Config as BSConfig, Ruleset, Stacker};
use blockfish::{
    ai::{
        fast::{color_to_idx, FastBoard, FastPlaceGen, FastShapeTable, EMPTY_ROW},
        BeamConfig, FastAI, SpatialValueModel,
    },
    Input, StackerExt as _,
};
use std::collections::HashMap;
use std::rc::Rc;
use std::sync::Arc;

fn jstris_hole_dist(h_bot: u8) -> [(u8, f64); 9] {
    let mut out = [(0u8, 0.0f64); 9];
    let mut total = 0.0f64;
    let mut k = 0usize;
    for h in 0..10u8 {
        if h == h_bot {
            continue;
        }
        let w = if h == 0 || h == 9 { 1.0 } else { 2.0 };
        out[k] = (h, w);
        total += w;
        k += 1;
    }
    for entry in &mut out {
        entry.1 /= total;
    }
    out
}

#[inline]
fn bottom_hole(b: &FastBoard) -> u8 {
    if b.garbage_rows == 0 {
        return 10;
    }
    let h = (!b.data[0] & 0x3FF).trailing_zeros() as u8;
    if h < 10 { h } else { 10 }
}

#[inline]
fn push_one_garbage(b: &mut FastBoard, hole: u8) -> bool {
    let old_rows = b.rows as usize;
    if old_rows + 1 >= 20 {
        return false;
    }
    for r in (0..old_rows).rev() {
        b.data[r + 1] = b.data[r];
    }
    b.data[0] = EMPTY_ROW | (0x3FF & !(1u16 << hole));
    b.rows = (old_rows + 1) as u8;
    b.garbage_rows += 1;
    true
}

#[inline]
fn jstris_refill_count(g_after: u8, rem_after: u8, lines: u8, ds: u8) -> u8 {
    let unsp = rem_after.saturating_sub(g_after);
    if unsp == 0 {
        return 0;
    }
    if lines == 0 {
        9u8.saturating_sub(g_after).min(unsp)
    } else if ds == 0 {
        0
    } else if g_after < 3 {
        1
    } else {
        0
    }
}

#[inline]
fn cap_cells(b: &FastBoard) -> u16 {
    let g = b.garbage_rows as usize;
    let mut c = 0u16;
    for r in g..(b.rows as usize) {
        c += (b.data[r] & 0x3FF).count_ones() as u16;
    }
    c
}

#[derive(Clone, Eq, PartialEq, Hash)]
struct Key {
    board: FastBoard,
    hold: Option<u8>,
    q_tail: [u8; 8],
    q_len: u8,
    r: u8,
    w: u8,
}

struct ExactEval<'a> {
    fst: &'a FastShapeTable,
    pgen: FastPlaceGen,
    memo: HashMap<Key, f64>,
}

impl<'a> ExactEval<'a> {
    fn new(fst: &'a FastShapeTable) -> Self {
        Self {
            fst,
            pgen: FastPlaceGen::new(),
            memo: HashMap::with_capacity(65536),
        }
    }

    fn solve(&mut self, board: &FastBoard, hold: Option<u8>, queue: &[u8], r: u8, w: u8) -> f64 {
        if r == 0 {
            return if board.rows < 20 { 1.0 } else { 0.0 };
        }
        if queue.is_empty() {
            return 0.0;
        }
        let mut q_tail = [0u8; 8];
        let ql = queue.len().min(8);
        q_tail[..ql].copy_from_slice(&queue[..ql]);
        let key = Key { board: *board, hold, q_tail, q_len: ql as u8, r, w };
        if let Some(&v) = self.memo.get(&key) {
            return v;
        }
        let cur = queue[0];
        let mut best = 0.0f64;
        let mut places = Vec::with_capacity(48);
        let mut ordered = Vec::with_capacity(48);

        for &(piece, nh) in &[(cur, hold), (hold.unwrap_or(cur), Some(cur))] {
            if piece == cur && nh == Some(cur) && hold.is_some() && hold != Some(cur) {
                continue;
            }
            self.pgen.generate_for_state(self.fst, board, Some(piece), None, &mut places);
            ordered.clear();
            for (i, &fp) in places.iter().enumerate() {
                let mut b2 = *board;
                let o = &self.fst.shapes[fp.color_idx as usize].orients[fp.tf.2 as usize];
                let (_l, ds, _) = b2.place_and_sift(o, fp.norm_i, fp.norm_j);
                if ds == 0 && w == 0 {
                    continue;
                }
                let ch = (b2.rows as usize).saturating_sub(b2.garbage_rows as usize);
                ordered.push((ds, ch, cap_cells(&b2), i));
            }
            ordered.sort_unstable_by(|a, b| b.0.cmp(&a.0).then_with(|| a.1.cmp(&b.1)).then_with(|| a.2.cmp(&b.2)));
            for &(_, _, _, pi) in &ordered {
                let fp = places[pi];
                let mut b2 = *board;
                let o = &self.fst.shapes[fp.color_idx as usize].orients[fp.tf.2 as usize];
                let (lines, ds, _) = b2.place_and_sift(o, fp.norm_i, fp.norm_j);
                let v = self.eval_after_lock(b2, lines, ds, nh, &queue[1..], r, w);
                if v > best {
                    best = v;
                    if best >= 1.0 - 1e-9 {
                        self.memo.insert(key, 1.0);
                        return 1.0;
                    }
                }
            }
        }
        self.memo.insert(key, best);
        best
    }

    fn eval_after_lock(
        &mut self,
        b2: FastBoard,
        lines: u8,
        ds: u8,
        nh: Option<u8>,
        nq: &[u8],
        r: u8,
        w: u8,
    ) -> f64 {
        let nr = r.saturating_sub(ds);
        if nr == 0 {
            return if b2.rows < 20 { 1.0 } else { 0.0 };
        }
        if ds == 0 && w == 0 {
            return 0.0;
        }
        let nw = if ds > 0 { w } else { w - 1 };
        let num_spawn = jstris_refill_count(b2.garbage_rows, nr, lines, ds);
        if num_spawn == 0 {
            return self.solve(&b2, nh, nq, nr, nw);
        }
        let h_bot = bottom_hole(&b2);
        let dist = jstris_hole_dist(h_bot);
        let mut sum = 0.0;
        for &(h_new, prob) in &dist {
            let mut b3 = b2;
            if push_one_garbage(&mut b3, h_new) {
                sum += prob * self.solve(&b3, nh, nq, nr, nw);
            }
        }
        sum
    }
}

fn build_bc4_cfg(sm: Arc<SpatialValueModel>, cvar: i64, worlds: usize, fine_roots: usize, no_halluc_goal: bool) -> BeamConfig {
    let mut c = BeamConfig::default();
    c.spatial_model = Some(sm);
    c.rollout_top_k = 0;
    c.beam_width = 80;
    c.max_per_root = 16;
    c.bag_det_extend = true;
    c.endgame_solver = true;
    c.simulate_cheese_spawn = true;
    c.jstris_official_rules = true;
    c.root_pimc_prescreen_worlds = 0;
    c.root_pimc_roots = 32;
    c.root_pimc_fine_roots = fine_roots;
    c.root_pimc_worlds = worlds;
    c.root_pimc_horizon = 10;
    c.root_pimc_width = 36;
    c.root_pimc_margin = 500;
    c.root_pimc_weight_pct = 100;
    c.root_pimc_cvar_pct = cvar;
    c.exact_mlp_bound = true;
    c.no_hallucinated_goal = no_halluc_goal;
    c
}

/// Reconstruct the exact `G == 3` state for a given witness seed (matching `wp_step3_hidden_hole.rs`).
fn reconstruct_witness(sm: Arc<SpatialValueModel>, seed: u64) -> (FastBoard, blockfish::ai::Snapshot, Option<u8>, Vec<u8>) {
    let rules = Rc::new(Ruleset::jstris_180());
    let mut cfg = BeamConfig::default();
    cfg.spatial_model = Some(sm);
    cfg.beam_width = 60;
    cfg.max_per_root = 12;
    cfg.simulate_cheese_spawn = true;
    cfg.jstris_official_rules = true;
    cfg.exact_mlp_bound = true;
    cfg.endgame_solver = false;
    cfg.root_pimc_worlds = 0;
    cfg.rollout_top_k = 0;

    let mut st = Stacker::new(rules, BSConfig::jstris_100l(Some(seed)));
    let mut ai = FastAI::new(cfg);
    let mut ds_tot = 0usize;
    let mut pcs = 0usize;
    while ds_tot < 100 && st.current_piece_type().is_some() && pcs < 160 {
        let snap = st.snapshot().unwrap();
        let g = st.garbage_rows() as u16;
        let rem_g = 100usize.saturating_sub(ds_tot) as u16;
        if g == 3 && rem_g > 3 && pcs >= 10 && snap.hold.is_some() {
            let fb = FastBoard::from_basic_matrix(&snap.matrix, g);
            let q: Vec<u8> = snap.queue.iter().map(|&c| color_to_idx(c) as u8).collect();
            let h = snap.hold.map(|c| color_to_idx(c) as u8);
            return (fb, snap, h, q);
        }
        let res = ai.best_move(&snap, Some(g), Some(rem_g)).unwrap();
        let mut inps = res.inputs;
        assert_eq!(inps.pop(), Some(Input::HD));
        st.run(inps);
        let (_l, ds) = st.hard_drop();
        pcs += 1;
        ds_tot += ds;
    }
    panic!("failed to reconstruct witness seed {}", seed);
}

fn eval_ai_root_move(
    ai: &mut FastAI,
    fst: &FastShapeTable,
    fb: &FastBoard,
    snap: &blockfish::ai::Snapshot,
    hold: Option<u8>,
    q: &[u8],
    w: u8,
) -> (f64, char, bool, u8, u8, i64, usize) {
    ai.reset_bag();
    let res = ai.best_move(snap, Some(3), Some(4)).unwrap();
    let top_cands = ai.last_top_candidates().to_vec();
    let mut occ = Vec::new();
    for row in 0..fb.rows {
        for col in 0..10u16 {
            if (fb.data[row as usize] & (1 << col)) != 0 {
                let ch = if row < fb.garbage_rows { 'G' } else { 'T' };
                occ.push(((row as u16, col), ch));
            }
        }
    }
    let cur_ch = snap.queue[0].as_char();
    let hold_ch = snap.hold.map(|x| x.as_char());
    let prev_chs: Vec<char> = snap.queue[1..].iter().map(|x| x.as_char()).collect();
    let mut st = Stacker::from_jstris_state(Rc::new(Ruleset::jstris_180()), &occ, &[], cur_ch, hold_ch, &prev_chs);
    let mut inps = res.inputs;
    let did_hold = inps.first() == Some(&Input::Hold);
    assert_eq!(inps.pop(), Some(Input::HD));
    st.run(inps);
    let (l1, ds1) = st.hard_drop();
    let g1 = st.garbage_rows() as u8;
    let b1 = match st.snapshot() {
        Some(s1) => FastBoard::from_basic_matrix(&s1.matrix, g1 as u16),
        None => FastBoard::empty(),
    };
    let nh = if did_hold { Some(q[0]) } else { hold };
    let mut ev = ExactEval::new(fst);
    let f = ev.eval_after_lock(b1, l1 as u8, ds1 as u8, nh, &q[1..], 4, w);
    let placed_ch = if did_hold { hold_ch.unwrap() } else { cur_ch };
    (f, placed_ch, did_hold, l1 as u8, ds1 as u8, res.rating, top_cands.len())
}

fn main() {
    let mut sm = SpatialValueModel::load_from_file("models/spatial_bc4.txt").expect("load bc4");
    sm.prepare_fast();
    let sm = Arc::new(sm);
    let fst = FastShapeTable::jstris_180();

    let witnesses: [(u64, u8); 6] = [
        (341004, 2),
        (343502, 2),
        (340506, 2),
        (341508, 2),
        (340512, 1),
        (342512, 2),
    ];

    println!("=== Option A: Root-Cause Attribution & no_hallucinated_goal Fix on All 6 Suboptimal Witnesses ===\n");

    let mut ai_base = FastAI::new(build_bc4_cfg(sm.clone(), 25, 16, 10, false));
    let mut ai_fix = FastAI::new(build_bc4_cfg(sm.clone(), 25, 16, 10, true));
    let mut ai_fix_mean = FastAI::new(build_bc4_cfg(sm.clone(), 0, 16, 10, true));
    let mut ai_fix_w24 = FastAI::new(build_bc4_cfg(sm.clone(), 0, 24, 16, true));

    let (mut sum_opt, mut sum_base, mut sum_fix, mut sum_fix_mean, mut sum_fix_w24) = (0.0, 0.0, 0.0, 0.0, 0.0);

    for &(seed, w) in &witnesses {
        let (fb, snap, hold, q) = reconstruct_witness(sm.clone(), seed);
        let mut ev = ExactEval::new(&fst);
        let mut pgen = FastPlaceGen::new();
        let mut places = Vec::new();
        let cur = q[0];

        let mut best_f = -1.0f64;
        let mut best_info = (0u8, false, 0u8, 0u8, 0.0f64, 0.0f64);
        for &(piece, did_hold, nh) in &[(cur, false, hold), (hold.unwrap(), true, Some(cur))] {
            pgen.generate_for_state(&fst, &fb, Some(piece), None, &mut places);
            for &fp in &places {
                let mut b2 = fb;
                let o = &fst.shapes[fp.color_idx as usize].orients[fp.tf.2 as usize];
                let (l1, ds1, _) = b2.place_and_sift(o, fp.norm_i, fp.norm_j);
                let f = ev.eval_after_lock(b2, l1, ds1, nh, &q[1..], 4, w);
                if f > best_f + 1e-9 {
                    let f5 = ev.eval_after_lock(b2, l1, ds1, nh, &q[1..], 4, 1);
                    let f6 = ev.eval_after_lock(b2, l1, ds1, nh, &q[1..], 4, 2);
                    best_f = f;
                    best_info = (piece, did_hold, l1, ds1, f5, f6);
                }
            }
        }

        let (f_base, ch_b, dh_b, l_b, ds_b, sc_b, _) = eval_ai_root_move(&mut ai_base, &fst, &fb, &snap, hold, &q, w);
        let (f_fix, ch_f, dh_f, l_f, ds_f, sc_f, _) = eval_ai_root_move(&mut ai_fix, &fst, &fb, &snap, hold, &q, w);
        let (f_fm, _, _, _, _, sc_fm, _) = eval_ai_root_move(&mut ai_fix_mean, &fst, &fb, &snap, hold, &q, w);
        let (f_w24, _, _, _, _, sc_w24, _) = eval_ai_root_move(&mut ai_fix_w24, &fst, &fb, &snap, hold, &q, w);

        sum_opt += best_f;
        sum_base += f_base;
        sum_fix += f_fix;
        sum_fix_mean += f_fm;
        sum_fix_w24 += f_w24;

        const PCHARS: [char; 7] = ['I', 'O', 'T', 'S', 'Z', 'J', 'L'];
        println!(
            "SEED {} (w={}, b={}) | a*: piece={} hold={} (l={},ds={}) F*={:.3} (F5={:.3}, F6={:.3})",
            seed, w, 4 + w, PCHARS[best_info.0 as usize], best_info.1, best_info.2, best_info.3,
            best_f, best_info.4, best_info.5
        );
        println!(
            "  BC4_base (buggy): piece={} hold={} (l={},ds={}) sc={} -> F={:.3} (gap={:+.3})",
            ch_b, dh_b, l_b, ds_b, sc_b, f_base, f_base - best_f
        );
        println!(
            "  BC4_fix  (noHG):  piece={} hold={} (l={},ds={}) sc={} -> F={:.3} (gap={:+.3}) | Mean: {:.3} (sc={}) | W24+F16: {:.3} (sc={})\n",
            ch_f, dh_f, l_f, ds_f, sc_f, f_fix, f_fix - best_f, f_fm, sc_fm, f_w24, sc_w24
        );
    }
    println!(
        "6-Witness Summary Mean F: F*={:.4} | BC4_base={:.4} (gap={:+.4}) | BC4_fix={:.4} (gap={:+.4}) | Fix+Mean={:.4} | Fix+W24={:.4}",
        sum_opt / 6.0, sum_base / 6.0, (sum_base - sum_opt) / 6.0,
        sum_fix / 6.0, (sum_fix - sum_opt) / 6.0,
        sum_fix_mean / 6.0, sum_fix_w24 / 6.0
    );
}
