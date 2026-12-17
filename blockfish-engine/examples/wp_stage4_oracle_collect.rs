//! Stage 4A: Official 180° Oracle-Guided Training Data Collector (`A2_oracle_16`)
//! + Exact `seed = 430004` 161-Piece Existence Witness Recorder (`A4_oracle_24`).
//!
//! Emits `bc5_train`-compatible TSV lines:
//!   - `VAL\tseed\tpcs\tv_pred\tl_rem\trem_g\tg_rows\tin_hand\tavail_mask\ttag\tboard_hex`
//!   - `PAIR\tseed\tpcs\tmargin_cp\trem0\tg0\tih0\tav0\thex0\trem1\tg1\tih1\tav1\thex1`
//! All features (`in_hand`, `avail_mask`) are computed STRICTLY from legal Next-5 + Hold
//! (never leaking future oracle pieces into student features).
//!
//! When `[witness_seed]` is passed (e.g. `430004`), also runs `A4_oracle_24` (H=24, B=1024)
//! and dumps every single move as `WITNESS\tstep\tpiece\tdid_hold\tinputs\tlines\tds\trem_g\tg_rows\tcap_h`
//! plus `WITNESS_SUMMARY\tseed\tcompleted\tpieces\to_locks\tnon_o_z\tnds\trot180`.
//!
//! CLI: `wp_stage4_oracle_collect <seed_start> <n_games> <threads> [witness_seed]`

use block_stacker::{Config as BSConfig, Ruleset, Stacker};
use blockfish::{
    ai::{
        fast::{color_to_idx, FastBoard, FastPlace, FastPlaceGen, FastShapeTable},
        BagTracker, BeamConfig, FastAI, SpatialValueModel,
    },
    Input, StackerExt as _,
};
use std::collections::{HashMap, HashSet};
use std::io::Write;
use std::sync::{Arc, Mutex};
use std::time::Instant;

const BC4_PATH: &str = "models/spatial_bc4.txt";
const O_IDX: u8 = 1;

fn build_input_helper_cfg(sm: Arc<SpatialValueModel>) -> BeamConfig {
    let mut c = BeamConfig::default();
    c.spatial_model = Some(sm);
    c.jstris_official_rules = true;
    c
}

#[inline]
fn piece_char_to_idx(p: char) -> u8 {
    match p {
        'I' => 0,
        'O' => 1,
        'T' => 2,
        'S' => 3,
        'Z' => 4,
        'J' => 5,
        _ => 6,
    }
}

#[inline]
fn encode_board_hex(b: &FastBoard) -> String {
    if b.rows == 0 {
        return "-".to_string();
    }
    let mut out = String::with_capacity((b.rows as usize) * 4);
    for r in 0..(b.rows as usize) {
        if r > 0 {
            out.push(':');
        }
        let mask = b.data[r] & 0x3FF;
        use std::fmt::Write as _;
        let _ = write!(out, "{:x}", mask);
    }
    out
}

#[inline]
fn spawn_jstris_official_holes(
    b: &mut FastBoard,
    rem_g: u16,
    lines_cleared: u8,
    ds_cleared: u8,
    unspawned_0: usize,
    holes: &[u16],
) -> bool {
    let g = b.garbage_rows as usize;
    let unspawned = (rem_g as usize).saturating_sub(g);
    let num = if lines_cleared == 0 {
        9usize.saturating_sub(g).min(unspawned)
    } else if ds_cleared == 0 {
        0
    } else if g < 3 && unspawned > 0 {
        1
    } else {
        0
    };
    if num == 0 {
        return true;
    }
    let old_rows = b.rows as usize;
    if old_rows + num >= 20 {
        return false;
    }
    let spawned_offset = unspawned_0.saturating_sub(unspawned);
    if spawned_offset + num > holes.len() {
        return false;
    }
    for r in (0..old_rows).rev() {
        b.data[r + num] = b.data[r];
    }
    for k in 0..num {
        let hole = holes[spawned_offset + k];
        let dst_r = num - 1 - k;
        b.data[dst_r] = 0xFC00 | (0x3FF & !(1u16 << hole));
    }
    b.rows = (old_rows + num) as u8;
    b.garbage_rows = (g + num) as u8;
    true
}

#[derive(Clone, Copy)]
struct OracleNode {
    board: FastBoard,
    hold: Option<u8>,
    q_idx: u8,
    rem_g: u16,
    root_idx: u16,
    score: i64,
}

#[inline]
fn hash_oracle_state(b: &FastBoard, hold: Option<u8>, q_idx: u8, rem_g: u16) -> u64 {
    let mut h: u64 = 0xcbf29ce484222325;
    for r in 0..(b.rows as usize) {
        h ^= b.data[r] as u64;
        h = h.wrapping_mul(0x100000001b3);
    }
    h ^= ((b.rows as u64) << 40)
        | ((b.garbage_rows as u64) << 32)
        | ((hold.map(|x| x + 1).unwrap_or(0) as u64) << 24)
        | ((q_idx as u64) << 16)
        | (rem_g as u64);
    h = h.wrapping_mul(0x100000001b3);
    h
}

/// Returns `(best_place, best_score, optional (runner_up_place, runner_up_score))`.
fn clairvoyant_beam_top2(
    fst: &FastShapeTable,
    sm: &SpatialValueModel,
    root_board: &FastBoard,
    hold0: Option<u8>,
    future_q: &[u8],
    future_holes: &[u16],
    rem_g0: u16,
    horizon: usize,
    width: usize,
) -> Option<(FastPlace, i64, Option<(FastPlace, i64)>)> {
    let unspawned_0 = (rem_g0 as usize).saturating_sub(root_board.garbage_rows as usize);
    let mut pgen = FastPlaceGen::new();
    let mut root_places = Vec::with_capacity(96);
    let cur0 = future_q.first().copied()?;
    let eff_hold0 = hold0.or_else(|| future_q.get(1).copied());
    pgen.generate_for_state(fst, root_board, Some(cur0), eff_hold0, &mut root_places);
    if root_places.is_empty() {
        return None;
    }

    let mut beam: Vec<OracleNode> = Vec::with_capacity(root_places.len());
    let mut best_goal: Option<(usize, i64, usize)> = None;
    let mut seen: HashSet<u64> = HashSet::with_capacity(width * 8);

    for (ri, &fp) in root_places.iter().enumerate() {
        let mut b1 = *root_board;
        let o1 = &fst.shapes[fp.color_idx as usize].orients[fp.tf.2 as usize];
        let (l1, ds1, _) = b1.place_and_sift(o1, fp.norm_i, fp.norm_j);
        if b1.rows >= 20 {
            continue;
        }
        let rem1 = rem_g0.saturating_sub(ds1 as u16);
        if rem1 == 0 {
            let tie = (b1.rows as i64) * 5;
            if best_goal.map_or(true, |(d, t, _)| 1 < d || (1 == d && tie < t)) {
                best_goal = Some((1, tie, ri));
            }
            continue;
        }
        if !spawn_jstris_official_holes(&mut b1, rem1, l1, ds1, unspawned_0, future_holes) {
            continue;
        }
        let (nh, nq_idx) = if fp.did_hold {
            if hold0.is_none() { (Some(cur0), 2u8) } else { (Some(cur0), 1u8) }
        } else {
            (hold0, 1u8)
        };
        let next_cur = future_q.get(nq_idx as usize).copied();
        let mut avail = nh.map(|h| 1u8 << h).unwrap_or(0);
        for &p in future_q.iter().skip(nq_idx as usize).take(6) {
            avail |= 1u8 << p;
        }
        let sc = 100 + sm.evaluate_board_with_bag(&b1, rem1, next_cur, avail);
        beam.push(OracleNode {
            board: b1,
            hold: nh,
            q_idx: nq_idx,
            rem_g: rem1,
            root_idx: ri as u16,
            score: sc,
        });
    }

    if let Some((1, tie, ri)) = best_goal {
        return Some((root_places[ri], -100_000 + tie, None));
    }
    if beam.is_empty() {
        return Some((root_places[0], 0, None));
    }

    let mut next_beam: Vec<OracleNode> = Vec::with_capacity(width * 24);
    let mut places = Vec::with_capacity(96);

    for depth in 2..=horizon {
        if let Some((gd, tie, ri)) = best_goal {
            if gd < depth {
                return Some((root_places[ri], -100_000 + (gd as i64) * 100 + tie, None));
            }
        }
        next_beam.clear();
        seen.clear();

        for node in &beam {
            let qi = node.q_idx as usize;
            let cur = match future_q.get(qi).copied() {
                Some(c) => c,
                None => continue,
            };
            let eff_h = node.hold.or_else(|| future_q.get(qi + 1).copied());
            places.clear();
            pgen.generate_for_state(fst, &node.board, Some(cur), eff_h, &mut places);

            for &fp in &places {
                let mut nb = node.board;
                let o = &fst.shapes[fp.color_idx as usize].orients[fp.tf.2 as usize];
                let (l, ds, _) = nb.place_and_sift(o, fp.norm_i, fp.norm_j);
                if nb.rows >= 20 {
                    continue;
                }
                let nrem = node.rem_g.saturating_sub(ds as u16);
                if nrem == 0 {
                    let tie = (nb.rows as i64) * 5;
                    if best_goal.map_or(true, |(d, t, _)| depth < d || (depth == d && tie < t)) {
                        best_goal = Some((depth, tie, node.root_idx as usize));
                    }
                    continue;
                }
                if !spawn_jstris_official_holes(&mut nb, nrem, l, ds, unspawned_0, future_holes) {
                    continue;
                }
                let (nh, nq_idx) = if fp.did_hold {
                    if node.hold.is_none() { (Some(cur), node.q_idx + 2) } else { (Some(cur), node.q_idx + 1) }
                } else {
                    (node.hold, node.q_idx + 1)
                };
                let key = hash_oracle_state(&nb, nh, nq_idx, nrem);
                if !seen.insert(key) {
                    continue;
                }
                let next_cur = future_q.get(nq_idx as usize).copied();
                let mut avail = nh.map(|h| 1u8 << h).unwrap_or(0);
                for &p in future_q.iter().skip(nq_idx as usize).take(6) {
                    avail |= 1u8 << p;
                }
                let sc = (depth as i64) * 100 + sm.evaluate_board_with_bag(&nb, nrem, next_cur, avail);
                next_beam.push(OracleNode {
                    board: nb,
                    hold: nh,
                    q_idx: nq_idx,
                    rem_g: nrem,
                    root_idx: node.root_idx,
                    score: sc,
                });
            }
        }

        if let Some((gd, tie, ri)) = best_goal {
            return Some((root_places[ri], -100_000 + (gd as i64) * 100 + tie, None));
        }
        if next_beam.is_empty() {
            break;
        }
        if next_beam.len() > width {
            next_beam.select_nth_unstable_by_key(width, |n| n.score);
            next_beam.truncate(width);
        }
        std::mem::swap(&mut beam, &mut next_beam);
    }

    if let Some((gd, tie, ri)) = best_goal {
        return Some((root_places[ri], -100_000 + (gd as i64) * 100 + tie, None));
    }

    // Deterministic best_root matching Stage 3C (`beam.iter().min_by_key(|n| n.score)`),
    // plus deterministic runner-up sorted by `(score, root_idx)` (zero HashMap tie-break drift).
    let best_node = match beam.iter().min_by_key(|n| n.score) {
        Some(n) => *n,
        None => return Some((root_places[0], 0, None)),
    };
    let mut best_by_root: HashMap<u16, i64> = HashMap::new();
    for n in &beam {
        let e = best_by_root.entry(n.root_idx).or_insert(i64::MAX);
        if n.score < *e {
            *e = n.score;
        }
    }
    let mut ranked: Vec<(u16, i64)> = best_by_root
        .into_iter()
        .filter(|&(ri, _)| ri != best_node.root_idx)
        .collect();
    ranked.sort_unstable_by_key(|&(ri, sc)| (sc, ri));
    let runner = ranked
        .first()
        .map(|&(ri, sc)| (root_places[ri as usize], sc));
    Some((root_places[best_node.root_idx as usize], best_node.score, runner))
}

fn input_str(inp: Input) -> &'static str {
    match inp {
        Input::Left => "L",
        Input::Right => "R",
        Input::CW => "CW",
        Input::CCW => "CCW",
        Input::Rot180 => "180",
        Input::Hold => "H",
        Input::SD => "SD",
        Input::HD => "HD",
    }
}

fn dump_witness_game(seed: u64, sm: Arc<SpatialValueModel>, fst: &FastShapeTable) -> Vec<String> {
    let mut st = Stacker::new(Ruleset::jstris_180().into(), BSConfig::jstris_100l(Some(seed)));
    let mut ai = FastAI::new(build_input_helper_cfg(sm.clone()));
    let mut out = Vec::new();
    let mut ds_tot = 0usize;
    let mut pcs = 0usize;
    let mut o_locks = 0usize;
    let mut non_o_z = 0usize;
    let mut nds = 0usize;
    let mut rot180 = 0usize;

    while ds_tot < 100 && st.current_piece_type().is_some() && pcs < 260 {
        let snap = match st.snapshot() { Some(s) => s, None => break };
        let g_rows = st.garbage_rows() as u16;
        let rem_g = 100usize.saturating_sub(ds_tot) as u16;
        let fb = FastBoard::from_basic_matrix(&snap.matrix, g_rows);
        let fut_p: Vec<u8> = st.peek_future_pieces(28).into_iter().map(piece_char_to_idx).collect();
        let fut_h = st.peek_future_holes(64);
        let h_i = snap.hold.map(|c| color_to_idx(c) as u8);
        let (fp, _, _) = match clairvoyant_beam_top2(fst, &sm, &fb, h_i, &fut_p, &fut_h, rem_g, 24, 1024) {
            Some(x) => x,
            None => break,
        };
        let mv_full = match ai.inputs_for_place(&snap.matrix, fp) {
            Some(v) => v,
            None => break,
        };
        let mv_str: Vec<&str> = mv_full.iter().copied().map(input_str).collect();
        let mut mv = mv_full;
        if mv.pop() != Some(Input::HD) { break; }
        let did_hold = mv.first() == Some(&Input::Hold);
        let locked_color = if did_hold {
            snap.hold.unwrap_or_else(|| snap.queue[1])
        } else {
            snap.queue[0]
        };
        let is_o = color_to_idx(locked_color) as u8 == O_IDX;
        let used_180 = mv.iter().any(|&x| x == Input::Rot180);
        st.run(mv);
        let (lines, ds) = st.hard_drop();
        pcs += 1;
        ds_tot += ds;
        if is_o { o_locks += 1; } else if ds == 0 { non_o_z += 1; }
        if lines > ds { nds += lines - ds; }
        if used_180 { rot180 += 1; }
        let rem_after = 100usize.saturating_sub(ds_tot);
        let g_after = st.garbage_rows();
        let h_after = st.matrix().map(|((r, _), _)| (r as usize) + 1).max().unwrap_or(0);
        let cap_h = h_after.saturating_sub(g_after);
        out.push(format!(
            "WITNESS\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}",
            pcs, locked_color.as_char(), u8::from(did_hold), mv_str.join(" "),
            lines, ds, rem_after, g_after, cap_h
        ));
    }
    out.push(format!(
        "WITNESS_SUMMARY\t{}\t{}\t{}\t{}\t{}\t{}\t{}",
        seed, usize::from(ds_tot >= 100), pcs, o_locks, non_o_z, nds, rot180
    ));
    out
}

/// Exact match to `beam.rs::hand_piece` and `beam.rs::avail_mask_from_q` (lines 3146–3169):
/// - `hand_piece(held, q_cursor, q)` = `held` if `held.is_some()` else `q[q_cursor]`
/// - `avail_mask_from_q(held, q_cursor, q, bag_mask)` = bits of `q[start..min(len, start+3)]`
///   where `start = if held.is_some() { q_cursor } else { q_cursor + 1 }`, OR `bag_mask` if `< 2` left.
#[inline]
fn beam_hand_and_avail(
    held: Option<u8>,
    q_cursor: usize,
    q: &[u8],
    bag_mask: u8,
) -> (i8, u8) {
    let ih = if let Some(h) = held {
        h as i8
    } else {
        q.get(q_cursor).map(|&x| x as i8).unwrap_or(-1)
    };
    let start = if held.is_some() { q_cursor } else { q_cursor + 1 };
    let av = if start >= q.len() {
        bag_mask
    } else {
        let end = q.len().min(start + 3);
        let mut m = 0u8;
        for &p in &q[start..end] {
            m |= 1u8 << p;
        }
        if q.len() - start < 2 {
            m |= bag_mask;
        }
        m
    };
    (ih, av)
}

#[inline]
fn post_move_hand_and_avail(
    hold0: Option<u8>,
    legal_q: &[u8],
    did_hold: bool,
    bag_mask: u8,
) -> (i8, u8) {
    let cur0 = legal_q[0];
    let (nh, nq_idx) = if did_hold {
        if hold0.is_none() { (Some(cur0), 2usize) } else { (Some(cur0), 1usize) }
    } else {
        (hold0, 1usize)
    };
    beam_hand_and_avail(nh, nq_idx, legal_q, bag_mask)
}

struct PendingVal {
    pcs_after: usize,
    rem_g: u16,
    g_rows: u8,
    in_hand: i8,
    avail: u8,
    hex: String,
}

fn collect_oracle_game(seed: u64, sm: Arc<SpatialValueModel>, fst: &FastShapeTable) -> (Vec<String>, usize, bool, u128) {
    let t0 = Instant::now();
    let mut st = Stacker::new(Ruleset::jstris_180().into(), BSConfig::jstris_100l(Some(seed)));
    let mut ai = FastAI::new(build_input_helper_cfg(sm.clone()));
    let mut tracker = BagTracker::new();

    let mut ds_tot = 0usize;
    let mut pcs = 0usize;
    let mut vals: Vec<PendingVal> = Vec::with_capacity(190);
    let mut pair_lines: Vec<String> = Vec::with_capacity(120);

    while ds_tot < 100 && st.current_piece_type().is_some() && pcs < 240 {
        let snap = match st.snapshot() { Some(s) => s, None => break };
        let bag_mask = tracker.observe(snap.hold, &snap.queue);
        let g_rows = st.garbage_rows() as u16;
        let rem_g = 100usize.saturating_sub(ds_tot) as u16;
        let fb = FastBoard::from_basic_matrix(&snap.matrix, g_rows);
        let legal_q: Vec<u8> = snap.queue.iter().take(6).map(|&c| color_to_idx(c) as u8).collect();
        let h_i = snap.hold.map(|c| color_to_idx(c) as u8);
        let fut_p: Vec<u8> = st.peek_future_pieces(20).into_iter().map(piece_char_to_idx).collect();
        let fut_h = st.peek_future_holes(48);
        let unspawned_0 = (rem_g as usize).saturating_sub(fb.garbage_rows as usize);

        let (fp0, sc0, runner_opt) = match clairvoyant_beam_top2(fst, &sm, &fb, h_i, &fut_p, &fut_h, rem_g, 16, 256) {
            Some(x) => x,
            None => break,
        };

        // Emit PAIR if runner-up exists and margin >= 100 cp (1.0 piece) and both are non-terminal
        if let Some((fp1, sc1)) = runner_opt {
            let margin_cp = sc1 - sc0;
            if margin_cp >= 100 && margin_cp <= 10_000 && rem_g >= 5 {
                let mut b0 = fb;
                let o0 = &fst.shapes[fp0.color_idx as usize].orients[fp0.tf.2 as usize];
                let (l0, ds0, _) = b0.place_and_sift(o0, fp0.norm_i, fp0.norm_j);
                let rem0 = rem_g.saturating_sub(ds0 as u16);
                let ok0 = rem0 > 0
                    && b0.rows < 20
                    && spawn_jstris_official_holes(&mut b0, rem0, l0, ds0, unspawned_0, &fut_h);

                let mut b1 = fb;
                let o1 = &fst.shapes[fp1.color_idx as usize].orients[fp1.tf.2 as usize];
                let (l1, ds1, _) = b1.place_and_sift(o1, fp1.norm_i, fp1.norm_j);
                let rem1 = rem_g.saturating_sub(ds1 as u16);
                let ok1 = rem1 > 0
                    && b1.rows < 20
                    && spawn_jstris_official_holes(&mut b1, rem1, l1, ds1, unspawned_0, &fut_h);

                if ok0 && ok1 {
                    let (ih0, av0) = post_move_hand_and_avail(h_i, &legal_q, fp0.did_hold, bag_mask);
                    let (ih1, av1) = post_move_hand_and_avail(h_i, &legal_q, fp1.did_hold, bag_mask);
                    pair_lines.push(format!(
                        "PAIR\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}",
                        seed, pcs, margin_cp,
                        rem0, b0.garbage_rows, ih0, av0, encode_board_hex(&b0),
                        rem1, b1.garbage_rows, ih1, av1, encode_board_hex(&b1),
                    ));
                }
            }
        }

        let mut mv = match ai.inputs_for_place(&snap.matrix, fp0) {
            Some(v) => v,
            None => break,
        };
        if mv.pop() != Some(Input::HD) { break; }
        st.run(mv);
        let (_, ds) = st.hard_drop();
        pcs += 1;
        ds_tot += ds;

        if ds_tot < 100 && st.current_piece_type().is_some() {
            if let Some(snap_after) = st.snapshot() {
                let mut t_peek = tracker.clone();
                let mask_after = t_peek.observe(snap_after.hold, &snap_after.queue);
                let g_after = st.garbage_rows() as u16;
                let rem_after = 100usize.saturating_sub(ds_tot) as u16;
                let fb_after = FastBoard::from_basic_matrix(&snap_after.matrix, g_after);
                let q_after: Vec<u8> = snap_after.queue.iter().take(6).map(|&c| color_to_idx(c) as u8).collect();
                let h_after = snap_after.hold.map(|c| color_to_idx(c) as u8);
                let (ih_after, av_after) = beam_hand_and_avail(h_after, 0, &q_after, mask_after);
                vals.push(PendingVal {
                    pcs_after: pcs,
                    rem_g: rem_after,
                    g_rows: fb_after.garbage_rows,
                    in_hand: ih_after,
                    avail: av_after,
                    hex: encode_board_hex(&fb_after),
                });
            }
        }
    }

    let ok = ds_tot >= 100;
    let ms = t0.elapsed().as_millis();
    if !ok {
        return (Vec::new(), pcs, false, ms);
    }

    let mut lines = Vec::with_capacity(vals.len() + pair_lines.len() + 1);
    for v in vals {
        let l_rem = (pcs - v.pcs_after) as f32;
        lines.push(format!(
            "VAL\t{}\t{}\t0.0\t{:.2}\t{}\t{}\t{}\t{}\to180\t{}",
            seed, v.pcs_after, l_rem, v.rem_g, v.g_rows, v.in_hand, v.avail, v.hex
        ));
    }
    lines.extend(pair_lines);
    lines.push(format!("SUMMARY\t{}\t{}\t{}", seed, pcs, ms));
    (lines, pcs, true, ms)
}

fn main() {
    let args: Vec<String> = std::env::args().collect();
    let seed_start: u64 = args.get(1).and_then(|s| s.parse().ok()).unwrap_or(500_001);
    let n_games: usize = args.get(2).and_then(|s| s.parse().ok()).unwrap_or(64);
    let threads: usize = args.get(3).and_then(|s| s.parse().ok()).unwrap_or(4);
    let witness_seed: Option<u64> = args.get(4).and_then(|s| s.parse().ok());

    let mut sm = SpatialValueModel::load_from_file(BC4_PATH).expect("load BC-4");
    sm.prepare_fast();
    let sm = Arc::new(sm);

    // Task queue: witness_seed (if any) + n_games collection seeds
    enum Task {
        Witness(u64),
        Collect(u64),
    }
    let mut tasks = Vec::with_capacity(n_games + 1);
    if let Some(ws) = witness_seed {
        tasks.push(Task::Witness(ws));
    }
    for gi in 0..n_games {
        tasks.push(Task::Collect(seed_start + gi as u64));
    }
    let tasks = Arc::new(tasks);
    let next_t = Arc::new(Mutex::new(0usize));
    let out_lock = Arc::new(Mutex::new(()));

    let mut handles = Vec::new();
    for _ in 0..threads.min(tasks.len()).max(1) {
        let sm_c = sm.clone();
        let tasks_c = tasks.clone();
        let next_c = next_t.clone();
        let out_c = out_lock.clone();
        handles.push(std::thread::spawn(move || {
            let fst = FastShapeTable::jstris_180();
            loop {
                let idx = {
                    let mut k = next_c.lock().unwrap();
                    let cur = *k;
                    if cur >= tasks_c.len() { break; }
                    *k += 1;
                    cur
                };
                match tasks_c[idx] {
                    Task::Witness(ws) => {
                        let lines = dump_witness_game(ws, sm_c.clone(), &fst);
                        let _g = out_c.lock().unwrap();
                        let mut stdout = std::io::stdout().lock();
                        for l in lines {
                            let _ = writeln!(stdout, "{}", l);
                        }
                        let _ = stdout.flush();
                    }
                    Task::Collect(seed) => {
                        let (lines, _, _, _) = collect_oracle_game(seed, sm_c.clone(), &fst);
                        let _g = out_c.lock().unwrap();
                        let mut stdout = std::io::stdout().lock();
                        for l in lines {
                            let _ = writeln!(stdout, "{}", l);
                        }
                        let _ = stdout.flush();
                    }
                }
            }
        }));
    }
    for h in handles {
        h.join().unwrap();
    }
}
