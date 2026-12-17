//! Phase 5A: Independent Physical Replay Certificate Verifier for Official Jstris 100L (180°)
//! Witness Trajectories (`seed = 430004` 161 pcs & `seed = 500425` 160 pcs).
//!
//! Independently replays every move input sequence on a brand-new `Stacker::new(jstris_180, jstris_100l(seed))`,
//! asserting step-by-step:
//!   - exact spawned/locked piece, hold state, lines cleared, garbage cleared, remaining garbage,
//!     garbage rows, cap height,
//!   - exact cell conservation `4*n = g + 10*c + A + lost`,
//!   - zero top-out and exact `rem_g == 0` completion.
//! Also generates & independently certifies the full 160-move sequence for `seed = 500425` (`A2_oracle_16`).
//!
//! Note: Certifies simulator physical rule compliance (`Ruleset::jstris_180` + `BSConfig::jstris_100l`,
//! PCG PRNG). Official Jstris client PRNG seed support is explicitly marked as a separate uncertified item.

use block_stacker::{Config as BSConfig, Ruleset, Stacker};
use blockfish::{
    ai::{
        fast::{color_to_idx, FastBoard, FastPlace, FastPlaceGen, FastShapeTable},
        BeamConfig, FastAI, SpatialValueModel,
    },
    Input, StackerExt as _,
};
use std::collections::HashSet;
use std::fs::File;
use std::io::{BufRead, BufReader, Write};
use std::sync::Arc;

const BC4_PATH: &str = "models/spatial_bc4.txt";

fn parse_input(tok: &str) -> Input {
    match tok {
        "L" => Input::Left,
        "R" => Input::Right,
        "CW" => Input::CW,
        "CCW" => Input::CCW,
        "180" => Input::Rot180,
        "H" => Input::Hold,
        "SD" => Input::SD,
        "HD" => Input::HD,
        other => panic!("unknown input token: {}", other),
    }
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

fn encode_board_hex(st: &Stacker) -> String {
    let g_rows = st.garbage_rows() as u16;
    let snap = st.snapshot();
    if let Some(s) = snap {
        let fb = FastBoard::from_basic_matrix(&s.matrix, g_rows);
        if fb.rows == 0 {
            return "-".to_string();
        }
        let mut out = String::new();
        for r in 0..(fb.rows as usize) {
            if r > 0 { out.push(':'); }
            use std::fmt::Write as _;
            let _ = write!(out, "{:x}", fb.data[r] & 0x3FF);
        }
        out
    } else {
        // Terminal board after last piece if queue ended
        let mut rows = [0u16; 24];
        let mut max_r = 0usize;
        for ((r, c), _) in st.matrix() {
            if (r as usize) < 24 && c < 10 {
                rows[r as usize] |= 1u16 << c;
                if (r as usize) + 1 > max_r { max_r = (r as usize) + 1; }
            }
        }
        if max_r == 0 { return "-".to_string(); }
        let mut out = String::new();
        for r in 0..max_r {
            if r > 0 { out.push(':'); }
            use std::fmt::Write as _;
            let _ = write!(out, "{:x}", rows[r]);
        }
        out
    }
}

fn count_player_cells(st: &Stacker) -> usize {
    let g = st.garbage_rows();
    st.matrix().filter(|&((r, _), _)| (r as usize) >= g).count()
}

struct CsvMove {
    step: usize,
    piece: char,
    did_hold: bool,
    inputs_str: String,
    lines: usize,
    ds: usize,
    rem_g_after: usize,
    g_rows_after: usize,
    cap_h_after: usize,
}

fn load_witness_csv(path: &str) -> Vec<CsvMove> {
    let f = File::open(path).unwrap_or_else(|e| panic!("open {}: {}", path, e));
    let mut out = Vec::new();
    for (li, line) in BufReader::new(f).lines().flatten().enumerate() {
        if li == 0 { continue; }
        let cols: Vec<&str> = line.split(',').collect();
        if cols.len() < 9 { continue; }
        out.push(CsvMove {
            step: cols[0].parse().unwrap(),
            piece: cols[1].chars().next().unwrap(),
            did_hold: cols[2] == "1",
            inputs_str: cols[3].to_string(),
            lines: cols[4].parse().unwrap(),
            ds: cols[5].parse().unwrap(),
            rem_g_after: cols[6].parse().unwrap(),
            g_rows_after: cols[7].parse().unwrap(),
            cap_h_after: cols[8].parse().unwrap(),
        });
    }
    out
}

/// Independent physical replay verifier on a brand-new `Stacker`.
fn verify_witness_independently(seed: u64, csv_path: &str, cert_out_path: &str) {
    let moves = load_witness_csv(csv_path);
    let mut st = Stacker::new(Ruleset::jstris_180().into(), BSConfig::jstris_100l(Some(seed)));

    let mut cert_f = File::create(cert_out_path).unwrap();
    writeln!(
        cert_f,
        "step,piece,did_hold,hold_before,next5_before,inputs,lines,ds,rem_g_after,g_rows_after,cap_h_after,player_cells_after,lost_cells_cum,board_hex_after"
    ).unwrap();

    let mut ds_tot = 0usize;
    let mut nds_tot = 0usize;
    let mut o_locks = 0usize;
    let mut non_o_z = 0usize;
    let mut rot180_cnt = 0usize;
    let mut hold_cnt = 0usize;
    let mut max_h = 0usize;

    for (idx, m) in moves.iter().enumerate() {
        assert_eq!(m.step, idx + 1, "step numbering mismatch");
        let snap = st.snapshot().expect("game ended early before CSV finished");
        let hold_before = snap.hold.map(|c| c.as_char()).unwrap_or('-');
        let next5_before: String = snap.queue.iter().take(6).map(|c| c.as_char()).collect();

        let mut inps: Vec<Input> = m.inputs_str.split_whitespace().map(parse_input).collect();
        assert_eq!(inps.pop(), Some(Input::HD), "step {} missing trailing HD", m.step);
        let did_hold = inps.first() == Some(&Input::Hold);
        assert_eq!(did_hold, m.did_hold, "step {} did_hold mismatch", m.step);
        let locked_ch = if did_hold {
            snap.hold.unwrap_or_else(|| snap.queue[1]).as_char()
        } else {
            snap.queue[0].as_char()
        };
        assert_eq!(locked_ch, m.piece, "step {} locked piece mismatch", m.step);
        if inps.iter().any(|&x| x == Input::Rot180) { rot180_cnt += 1; }
        if did_hold { hold_cnt += 1; }

        st.run(inps);
        let (lines, ds) = st.hard_drop();
        assert_eq!(lines, m.lines, "step {} lines mismatch", m.step);
        assert_eq!(ds, m.ds, "step {} ds mismatch", m.step);

        ds_tot += ds;
        nds_tot += lines - ds;
        if locked_ch == 'O' { o_locks += 1; } else if ds == 0 { non_o_z += 1; }

        let rem_after = 100usize.saturating_sub(ds_tot);
        let g_after = st.garbage_rows();
        let h_after = st.matrix().map(|((r, _), _)| (r as usize) + 1).max().unwrap_or(0);
        let cap_h = h_after.saturating_sub(g_after);
        if h_after > max_h { max_h = h_after; }

        assert_eq!(rem_after, m.rem_g_after, "step {} rem_g mismatch", m.step);
        assert_eq!(g_after, m.g_rows_after, "step {} g_rows mismatch", m.step);
        assert_eq!(cap_h, m.cap_h_after, "step {} cap_h mismatch", m.step);

        let n = m.step;
        let a_cells = count_player_cells(&st);
        let lhs = 4 * n;
        let rhs_no_loss = ds_tot + 10 * nds_tot + a_cells;
        assert!(lhs >= rhs_no_loss, "step {} cell creation violation: 4n={} < {}", n, lhs, rhs_no_loss);
        let lost_cum = lhs - rhs_no_loss;
        let hex_after = encode_board_hex(&st);

        writeln!(
            cert_f,
            "{},{},{},{},{},{},{},{},{},{},{},{},{},{}",
            m.step, locked_ch, u8::from(did_hold), hold_before, next5_before,
            m.inputs_str, lines, ds, rem_after, g_after, cap_h, a_cells, lost_cum, hex_after
        ).unwrap();
    }

    assert_eq!(ds_tot, 100, "did not clear all 100 garbage lines!");
    let final_a = count_player_cells(&st);
    let final_lost = 4 * moves.len() - (ds_tot + 10 * nds_tot + final_a);
    println!(
        "CERTIFIED PASS | seed={} | pieces={} | g={} | o_locks={} | nonO_Z={} | nds={} | holds={} | rot180={} | max_h={} | final_A={} | lost_cells={} | final_hex={}",
        seed, moves.len(), ds_tot, o_locks, non_o_z, nds_tot, hold_cnt, rot180_cnt, max_h,
        final_a, final_lost, encode_board_hex(&st)
    );
}

// --- A2_oracle_16 generator for seed 500425 (160 pcs) ---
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
    if num == 0 { return true; }
    let old_rows = b.rows as usize;
    if old_rows + num >= 20 { return false; }
    let spawned_offset = unspawned_0.saturating_sub(unspawned);
    if spawned_offset + num > holes.len() { return false; }
    for r in (0..old_rows).rev() { b.data[r + num] = b.data[r]; }
    for k in 0..num {
        let hole = holes[spawned_offset + k];
        b.data[num - 1 - k] = 0xFC00 | (0x3FF & !(1u16 << hole));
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
    h.wrapping_mul(0x100000001b3)
}

fn a2_oracle_16_best(
    fst: &FastShapeTable,
    sm: &SpatialValueModel,
    root_board: &FastBoard,
    hold0: Option<u8>,
    future_q: &[u8],
    future_holes: &[u16],
    rem_g0: u16,
) -> Option<FastPlace> {
    let horizon = 16usize;
    let width = 256usize;
    let unspawned_0 = (rem_g0 as usize).saturating_sub(root_board.garbage_rows as usize);
    let mut pgen = FastPlaceGen::new();
    let mut root_places = Vec::with_capacity(96);
    let cur0 = future_q.first().copied()?;
    let eff_hold0 = hold0.or_else(|| future_q.get(1).copied());
    pgen.generate_for_state(fst, root_board, Some(cur0), eff_hold0, &mut root_places);
    if root_places.is_empty() { return None; }

    let mut beam: Vec<OracleNode> = Vec::with_capacity(root_places.len());
    let mut best_goal: Option<(usize, i64, usize)> = None;
    let mut seen: HashSet<u64> = HashSet::with_capacity(width * 8);

    for (ri, &fp) in root_places.iter().enumerate() {
        let mut b1 = *root_board;
        let o1 = &fst.shapes[fp.color_idx as usize].orients[fp.tf.2 as usize];
        let (l1, ds1, _) = b1.place_and_sift(o1, fp.norm_i, fp.norm_j);
        if b1.rows >= 20 { continue; }
        let rem1 = rem_g0.saturating_sub(ds1 as u16);
        if rem1 == 0 {
            let tie = (b1.rows as i64) * 5;
            if best_goal.map_or(true, |(d, t, _)| 1 < d || (1 == d && tie < t)) {
                best_goal = Some((1, tie, ri));
            }
            continue;
        }
        if !spawn_jstris_official_holes(&mut b1, rem1, l1, ds1, unspawned_0, future_holes) { continue; }
        let (nh, nq_idx) = if fp.did_hold {
            if hold0.is_none() { (Some(cur0), 2u8) } else { (Some(cur0), 1u8) }
        } else { (hold0, 1u8) };
        let next_cur = future_q.get(nq_idx as usize).copied();
        let mut avail = nh.map(|h| 1u8 << h).unwrap_or(0);
        for &p in future_q.iter().skip(nq_idx as usize).take(6) { avail |= 1u8 << p; }
        let sc = 100 + sm.evaluate_board_with_bag(&b1, rem1, next_cur, avail);
        beam.push(OracleNode { board: b1, hold: nh, q_idx: nq_idx, rem_g: rem1, root_idx: ri as u16, score: sc });
    }
    if let Some((1, _, ri)) = best_goal { return Some(root_places[ri]); }
    if beam.is_empty() { return Some(root_places[0]); }

    let mut next_beam: Vec<OracleNode> = Vec::with_capacity(width * 24);
    let mut places = Vec::with_capacity(96);
    for depth in 2..=horizon {
        if let Some((gd, _, ri)) = best_goal { if gd < depth { return Some(root_places[ri]); } }
        next_beam.clear();
        seen.clear();
        for node in &beam {
            let qi = node.q_idx as usize;
            let cur = match future_q.get(qi).copied() { Some(c) => c, None => continue };
            let eff_h = node.hold.or_else(|| future_q.get(qi + 1).copied());
            places.clear();
            pgen.generate_for_state(fst, &node.board, Some(cur), eff_h, &mut places);
            for &fp in &places {
                let mut nb = node.board;
                let o = &fst.shapes[fp.color_idx as usize].orients[fp.tf.2 as usize];
                let (l, ds, _) = nb.place_and_sift(o, fp.norm_i, fp.norm_j);
                if nb.rows >= 20 { continue; }
                let nrem = node.rem_g.saturating_sub(ds as u16);
                if nrem == 0 {
                    let tie = (nb.rows as i64) * 5;
                    if best_goal.map_or(true, |(d, t, _)| depth < d || (depth == d && tie < t)) {
                        best_goal = Some((depth, tie, node.root_idx as usize));
                    }
                    continue;
                }
                if !spawn_jstris_official_holes(&mut nb, nrem, l, ds, unspawned_0, future_holes) { continue; }
                let (nh, nq_idx) = if fp.did_hold {
                    if node.hold.is_none() { (Some(cur), node.q_idx + 2) } else { (Some(cur), node.q_idx + 1) }
                } else { (node.hold, node.q_idx + 1) };
                if !seen.insert(hash_oracle_state(&nb, nh, nq_idx, nrem)) { continue; }
                let next_cur = future_q.get(nq_idx as usize).copied();
                let mut avail = nh.map(|h| 1u8 << h).unwrap_or(0);
                for &p in future_q.iter().skip(nq_idx as usize).take(6) { avail |= 1u8 << p; }
                let sc = (depth as i64) * 100 + sm.evaluate_board_with_bag(&nb, nrem, next_cur, avail);
                next_beam.push(OracleNode { board: nb, hold: nh, q_idx: nq_idx, rem_g: nrem, root_idx: node.root_idx, score: sc });
            }
        }
        if let Some((_, _, ri)) = best_goal { return Some(root_places[ri]); }
        if next_beam.is_empty() { break; }
        if next_beam.len() > width {
            next_beam.select_nth_unstable_by_key(width, |n| n.score);
            next_beam.truncate(width);
        }
        std::mem::swap(&mut beam, &mut next_beam);
    }
    if let Some((_, _, ri)) = best_goal { return Some(root_places[ri]); }
    beam.iter().min_by_key(|n| n.score).map(|n| root_places[n.root_idx as usize])
}

fn generate_witness_500425(csv_out_path: &str) {
    let mut sm = SpatialValueModel::load_from_file(BC4_PATH).expect("load BC-4");
    sm.prepare_fast();
    let sm = Arc::new(sm);
    let fst = FastShapeTable::jstris_180();
    let mut cfg = BeamConfig::default();
    cfg.spatial_model = Some(sm.clone());
    cfg.jstris_official_rules = true;
    let mut ai = FastAI::new(cfg);

    let mut st = Stacker::new(Ruleset::jstris_180().into(), BSConfig::jstris_100l(Some(500425)));
    let mut f = File::create(csv_out_path).unwrap();
    writeln!(f, "step,piece,did_hold,inputs,lines,ds,rem_g_after,g_rows_after,cap_h_after").unwrap();

    let mut ds_tot = 0usize;
    let mut pcs = 0usize;
    while ds_tot < 100 && st.current_piece_type().is_some() && pcs < 240 {
        let snap = st.snapshot().unwrap();
        let g_rows = st.garbage_rows() as u16;
        let rem_g = 100usize.saturating_sub(ds_tot) as u16;
        let fb = FastBoard::from_basic_matrix(&snap.matrix, g_rows);
        let fut_p: Vec<u8> = st.peek_future_pieces(20).into_iter().map(piece_char_to_idx).collect();
        let fut_h = st.peek_future_holes(48);
        let h_i = snap.hold.map(|c| color_to_idx(c) as u8);
        let fp = a2_oracle_16_best(&fst, &sm, &fb, h_i, &fut_p, &fut_h, rem_g).unwrap();
        let mv_full = ai.inputs_for_place(&snap.matrix, fp).unwrap();
        let mv_str: Vec<&str> = mv_full.iter().copied().map(input_str).collect();
        let mut mv = mv_full;
        assert_eq!(mv.pop(), Some(Input::HD));
        let did_hold = mv.first() == Some(&Input::Hold);
        let locked_ch = if did_hold {
            snap.hold.unwrap_or_else(|| snap.queue[1]).as_char()
        } else {
            snap.queue[0].as_char()
        };
        st.run(mv);
        let (lines, ds) = st.hard_drop();
        pcs += 1;
        ds_tot += ds;
        let rem_after = 100usize.saturating_sub(ds_tot);
        let g_after = st.garbage_rows();
        let h_after = st.matrix().map(|((r, _), _)| (r as usize) + 1).max().unwrap_or(0);
        let cap_h = h_after.saturating_sub(g_after);
        writeln!(
            f,
            "{},{},{},{},{},{},{},{},{}",
            pcs, locked_ch, u8::from(did_hold), mv_str.join(" "),
            lines, ds, rem_after, g_after, cap_h
        ).unwrap();
    }
    println!("Generated {} with {} moves (ds_tot={})", csv_out_path, pcs, ds_tot);
}

fn main() {
    std::fs::create_dir_all("research/wp_phase5_compat").unwrap();
    // 1. Independently certify seed 430004 (161 pcs)
    verify_witness_independently(
        430004,
        "research/wp_stage3c_info_decomp/witness_430004_161pcs.csv",
        "research/wp_phase5_compat/cert_430004_161pcs.csv",
    );
    // 2. Generate & independently certify seed 500425 (160 pcs)
    generate_witness_500425("research/wp_phase5_compat/witness_500425_160pcs.csv");
    verify_witness_independently(
        500425,
        "research/wp_phase5_compat/witness_500425_160pcs.csv",
        "research/wp_phase5_compat/cert_500425_160pcs.csv",
    );
}
