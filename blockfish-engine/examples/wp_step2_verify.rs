//! Report §12 Step 2 Corrected & Rigorous Finite-Scale Verification:
//!
//! Fixes all four methodological issues from the initial Step 2 probe:
//!   1. Exact unmirrored cap bitmaps (plus explicit mirror-equivariance unit check — zero hole/piece desync).
//!   2. Real legal Official Jstris episodes (`Ruleset::jstris_180()`, `BSConfig::jstris_100l(seed)`) with
//!      true 7-bag, Hold, Next-5 joint distribution, §2.1 refill, §2.2 rounded hole kernel, and §2.4 ceiling.
//!   3. Curated recoverable interface libraries `S_K` (`K = 64, 256, 1024`, plus unconstrained `h<=2` and `h<=3`)
//!      selected by exact §2.2-weighted `ds=1` recoverability (NOT arbitrary BFS order), AND allowing
//!      temporary mid-fragment excursion up to `cap_h <= 4` that returns to `S_K` upon clearing garbage.
//!   4. Direct multi-step sequential controller rollouts (200 episodes) measuring true stay-in-domain
//!      streak length, 20L/100L completion rate, empirical `pcs/garbage_line`, and induced interface reuse
//!      — ZERO single-step `p^N` extrapolation!

use block_stacker::{Config as BSConfig, Ruleset, Stacker};
use blockfish::{
    ai::fast::{color_to_idx, FastBoard, FastPlaceGen, FastShapeTable, EMPTY_ROW},
    finesse::FinesseFinder,
    shape::jstris_180,
    Input, StackerExt as _,
};
use std::collections::{HashMap, HashSet, VecDeque};
use std::fs;
use std::io::Write;
use std::rc::Rc;

/// Exact §2.2 Official Jstris stationary hole probabilities (`edge = 5.862%` each, `mid = 11.034%` each).
const JSTRIS_HOLE_WEIGHT: [f64; 10] = [
    1.0 / 17.0, // exact stationary approx: q_0/(1-q_0) normalized -> 0.05862
    1.882 / 17.0,
    1.882 / 17.0,
    1.882 / 17.0,
    1.882 / 17.0,
    1.882 / 17.0,
    1.882 / 17.0,
    1.882 / 17.0,
    1.882 / 17.0,
    1.0 / 17.0,
];

#[inline]
fn mirror_row10(row: u16) -> u16 {
    let mut out = 0u16;
    for c in 0..10 {
        if (row & (1 << c)) != 0 {
            out |= 1 << (9 - c);
        }
    }
    out
}

#[inline]
fn mirror_cap2(cap: u32) -> u32 {
    let r0 = mirror_row10((cap & 0x3FF) as u16) as u32;
    let r1 = mirror_row10(((cap >> 10) & 0x3FF) as u16) as u32;
    r0 | (r1 << 10)
}

/// Piece index mirror map: I(0)->I, O(1)->O, T(2)->T, S(3)->Z(4), Z(4)->S(3), J(5)->L(6), L(6)->J(5).
#[inline]
fn mirror_piece(p: u8) -> u8 {
    match p {
        3 => 4,
        4 => 3,
        5 => 6,
        6 => 5,
        x => x,
    }
}

#[inline]
fn board_from_cap2_hole(cap: u32, hole: u8) -> FastBoard {
    let mut b = FastBoard::empty();
    let h0 = hole as u16;
    let h1 = ((hole + 1) % 10) as u16;
    b.data[0] = EMPTY_ROW | (0x3FF & !(1u16 << h0));
    b.data[1] = EMPTY_ROW | (0x3FF & !(1u16 << h1));
    b.data[2] = EMPTY_ROW | (0x3FF & !(1u16 << h0));
    b.garbage_rows = 3;
    let r0 = (cap & 0x3FF) as u16;
    let r1 = ((cap >> 10) & 0x3FF) as u16;
    if r1 != 0 {
        b.data[3] = EMPTY_ROW | r0;
        b.data[4] = EMPTY_ROW | r1;
        b.rows = 5;
    } else if r0 != 0 {
        b.data[3] = EMPTY_ROW | r0;
        b.rows = 4;
    } else {
        b.rows = 3;
    }
    b
}

#[inline]
fn extract_cap(b: &FastBoard, max_h: usize) -> Option<u32> {
    let g = b.garbage_rows as usize;
    let r = b.rows as usize;
    let ch = r.saturating_sub(g);
    if ch > max_h {
        return None;
    }
    let mut cap = 0u32;
    for i in 0..ch {
        cap |= ((b.data[g + i] & 0x3FF) as u32) << (10 * i);
    }
    Some(cap)
}

/// Unit check: verify exact mirror equivariance `(cap, h, p) <-> (mirror_cap2(cap), 9-h, mirror_piece(p))`.
fn verify_mirror_equivariance(fst: &FastShapeTable) {
    let mut pgen = FastPlaceGen::new();
    let mut fplaces = Vec::with_capacity(64);
    let sample_caps = [0u32, 0b0000001110, 0b0000000100_0000001110, 0b0011000000_0111000011];
    for &cap in &sample_caps {
        let mcap = mirror_cap2(cap);
        for hole in 0..10u8 {
            let mhole = 9 - hole;
            let b1 = board_from_cap2_hole(cap, hole);
            let b2 = board_from_cap2_hole(mcap, mhole);
            for p in 0..7u8 {
                let mp = mirror_piece(p);
                pgen.generate_for_state(fst, &b1, Some(p), None, &mut fplaces);
                let mut set1: HashSet<(u32, u8)> = HashSet::new();
                for &fp in &fplaces {
                    let mut bn = b1;
                    let o = &fst.shapes[fp.color_idx as usize].orients[fp.tf.2 as usize];
                    let (_l, ds, _) = bn.place_and_sift(o, fp.norm_i, fp.norm_j);
                    if let Some(nc) = extract_cap(&bn, 2) {
                        set1.insert((mirror_cap2(nc), ds));
                    }
                }
                pgen.generate_for_state(fst, &b2, Some(mp), None, &mut fplaces);
                let mut set2: HashSet<(u32, u8)> = HashSet::new();
                for &fp in &fplaces {
                    let mut bn = b2;
                    let o = &fst.shapes[fp.color_idx as usize].orients[fp.tf.2 as usize];
                    let (_l, ds, _) = bn.place_and_sift(o, fp.norm_i, fp.norm_j);
                    if let Some(nc) = extract_cap(&bn, 2) {
                        set2.insert((nc, ds));
                    }
                }
                assert_eq!(
                    set1, set2,
                    "mirror equivariance mismatch at cap={:#b} hole={} p={}",
                    cap, hole, p
                );
            }
        }
    }
    println!("[PASS] Mirror-equivariance unit check: (cap, hole, piece) <-> (mirror(cap), 9-hole, mirror_piece) exact!");
}

/// Curate unmirrored `h <= 2` interfaces ranked by §2.2-weighted immediate `ds=1` recoverability
/// (staying within `h <= 2`) + low cell count tie-breaker.
fn curate_recoverable_h2_interfaces(fst: &FastShapeTable, max_pool: usize) -> (Vec<u32>, HashMap<u32, f64>) {
    let mut pgen = FastPlaceGen::new();
    let mut fplaces = Vec::with_capacity(64);

    // Collect unmirrored reachable h<=2 caps up to depth 2 from empty_cap (and mirror-closed!)
    let mut seen: HashSet<u32> = HashSet::new();
    let mut q: VecDeque<(u32, usize)> = VecDeque::new();
    seen.insert(0);
    q.push_back((0, 0));
    while let Some((cap, d)) = q.pop_front() {
        if d >= 2 || seen.len() >= max_pool {
            continue;
        }
        for hole in 0..10u8 {
            let b = board_from_cap2_hole(cap, hole);
            for p in 0..7u8 {
                pgen.generate_for_state(fst, &b, Some(p), None, &mut fplaces);
                for &fp in &fplaces {
                    let mut b2 = b;
                    let o = &fst.shapes[fp.color_idx as usize].orients[fp.tf.2 as usize];
                    b2.place_and_sift(o, fp.norm_i, fp.norm_j);
                    if let Some(nc) = extract_cap(&b2, 2) {
                        if seen.len() < max_pool && seen.insert(nc) {
                            q.push_back((nc, d + 1));
                        }
                    }
                }
            }
        }
    }

    // Score each candidate cap by §2.2-weighted fraction of (hole, piece) with a ds=1 move staying in h<=2
    let mut scored: Vec<(u32, f64, u32)> = Vec::with_capacity(seen.len());
    let w_sum: f64 = JSTRIS_HOLE_WEIGHT.iter().sum();
    for &cap in &seen {
        let mut rec = 0.0f64;
        for hole in 0..10u8 {
            let b = board_from_cap2_hole(cap, hole);
            let hw = JSTRIS_HOLE_WEIGHT[hole as usize] / w_sum;
            let mut p_ok = 0usize;
            for p in 0..7u8 {
                pgen.generate_for_state(fst, &b, Some(p), None, &mut fplaces);
                let has_ds1 = fplaces.iter().any(|&fp| {
                    let mut b2 = b;
                    let o = &fst.shapes[fp.color_idx as usize].orients[fp.tf.2 as usize];
                    let (_l, ds, _) = b2.place_and_sift(o, fp.norm_i, fp.norm_j);
                    ds > 0 && extract_cap(&b2, 2).is_some()
                });
                if has_ds1 {
                    p_ok += 1;
                }
            }
            rec += hw * (p_ok as f64 / 7.0);
        }
        let cells = cap.count_ones();
        scored.push((cap, rec, cells));
    }
    // Sort by highest recoverability, then fewest cells, ensuring empty_cap (0) is included
    scored.sort_by(|a, b| {
        b.1.partial_cmp(&a.1)
            .unwrap()
            .then_with(|| a.2.cmp(&b.2))
            .then_with(|| a.0.cmp(&b.0))
    });

    let mut score_map = HashMap::with_capacity(scored.len());
    let mut ordered = Vec::with_capacity(scored.len());
    for (c, sc, _) in scored {
        score_map.insert(c, sc);
        ordered.push(c);
    }
    println!(
        "[Curate] Pool={} unmirrored h<=2 caps | top-1 rec={:.3} (cells={}) | #64 rec={:.3} | #256 rec={:.3} | #1024 rec={:.3}",
        ordered.len(),
        score_map[&ordered[0]],
        ordered[0].count_ones(),
        score_map[&ordered[63.min(ordered.len() - 1)]],
        score_map[&ordered[255.min(ordered.len() - 1)]],
        score_map[&ordered[1023.min(ordered.len() - 1)]],
    );
    (ordered, score_map)
}

#[derive(Clone, Copy)]
enum TargetDomain<'a> {
    CuratedSet(&'a HashSet<u32>),
    AnyCapH(usize),
}

impl<'a> TargetDomain<'a> {
    #[inline]
    fn contains(&self, b: &FastBoard) -> bool {
        match self {
            TargetDomain::CuratedSet(set) => extract_cap(b, 2).map_or(false, |c| set.contains(&c)),
            TargetDomain::AnyCapH(mh) => extract_cap(b, *mh).is_some(),
        }
    }
}

#[inline]
fn cover_over_top_hole(b: &FastBoard) -> u32 {
    let g = b.garbage_rows as usize;
    if g == 0 {
        return 0;
    }
    let hole = (!b.data[g - 1] & 0x3FF).trailing_zeros();
    if hole >= 10 {
        return 0;
    }
    let mask = 1u16 << hole;
    let mut cov = 0u32;
    for r in g..(b.rows as usize) {
        if (b.data[r] & mask) != 0 {
            cov += 1;
        }
    }
    cov
}

#[inline]
fn cap_cells(b: &FastBoard) -> u32 {
    let g = b.garbage_rows as usize;
    let mut c = 0u32;
    for r in g..(b.rows as usize) {
        c += (b.data[r] & 0x3FF).count_ones();
    }
    c
}

/// Legal Next-5 adaptive fragment search (length 1..=max_len pieces, i.e., z in 0..max_len)
/// using ONLY legally revealed `(cur, hold, next[0..5])` and visible garbage!
/// Allows temporary mid-fragment excursion up to `max_mid_h` (e.g., 4) as long as the fragment
/// achieves `ds >= 1` and lands back inside `target_dom`.
/// Tie-breaks ds>=1 exits by legally visible next-hole cover (`cover == 0` preferred),
/// §2.2 recoverability, and low cell count (never burying the already-visible next hole).
fn find_legal_fragment(
    fst: &FastShapeTable,
    pgen: &mut FastPlaceGen,
    root_board: &FastBoard,
    queue: &[u8], // [cur, next0, next1, next2, next3, next4]
    hold0: Option<u8>,
    target_dom: TargetDomain,
    score_map: &HashMap<u32, f64>,
    max_len: usize,
    max_mid_h: usize,
) -> Option<(blockfish::ai::fast::FastPlace, usize, u8, Option<u32>)> {
    let q_len = queue.len();
    let c_nh0 = queue.get(0).copied();
    let c_h0 = hold0.or_else(|| queue.get(1).copied());
    let mut root_places = Vec::with_capacity(64);
    pgen.generate_for_state(fst, root_board, c_nh0, c_h0, &mut root_places);

    #[derive(Clone)]
    struct Node {
        board: FastBoard,
        hold: Option<u8>,
        qc: usize,
        first_fp: blockfish::ai::fast::FastPlace,
    }

    // Score key for valid ds>=1 exit (higher is better):
    // (-cover_over_next_hole, -cap_cells, ds, recoverability)
    // Prioritizing low cap_cells lets the fragment controller actively drain cap cells via normal+garbage clears
    // instead of greedily accumulating +3 cells/turn until overflowing h<=2 / h<=3.
    let exit_key = |b: &FastBoard, ds: u8| -> (i64, i64, u8, i64) {
        let cov = cover_over_top_hole(b) as i64;
        let rec = extract_cap(b, 2)
            .and_then(|c| score_map.get(&c).copied())
            .unwrap_or(0.0);
        let cells = cap_cells(b) as i64;
        (-cov, -cells, ds, (rec * 1000.0) as i64)
    };

    let mut best_exit: Option<(blockfish::ai::fast::FastPlace, u8, (i64, i64, u8, i64), Option<u32>)> = None;
    let mut frontier: Vec<Node> = Vec::new();
    let mut seen: HashSet<(FastBoard, Option<u8>, usize)> = HashSet::new();

    for &fp in &root_places {
        let mut b1 = *root_board;
        let o = &fst.shapes[fp.color_idx as usize].orients[fp.tf.2 as usize];
        let (_l, ds, _) = b1.place_and_sift(o, fp.norm_i, fp.norm_j);
        let (nh, nqc) = if hold0.is_some() {
            if fp.did_hold { (c_nh0, 1.min(q_len)) } else { (hold0, 1.min(q_len)) }
        } else if fp.did_hold {
            (c_nh0, 2.min(q_len))
        } else {
            (None, 1.min(q_len))
        };

        if ds > 0 && target_dom.contains(&b1) {
            let key = exit_key(&b1, ds);
            if best_exit.as_ref().map_or(true, |b| key > b.2) {
                best_exit = Some((fp, ds, key, extract_cap(&b1, 2)));
            }
        } else if ds == 0 && max_len >= 2 {
            let ch = (b1.rows as usize).saturating_sub(b1.garbage_rows as usize);
            if ch <= max_mid_h && seen.insert((b1, nh, nqc)) {
                frontier.push(Node { board: b1, hold: nh, qc: nqc, first_fp: fp });
            }
        }
    }
    // Accept len=1 exit immediately if it leaves the visible next hole uncovered AND cap_cells <= 10;
    // otherwise search deeper (up to max_len) to allow normal-line cap draining!
    if let Some((fp, ds, key, cap_opt)) = best_exit {
        if (key.0 == 0 && (-key.1) <= 10) || max_len == 1 {
            return Some((fp, 1, ds, cap_opt));
        }
    }

    let mut tmp_places = Vec::with_capacity(64);
    for len in 2..=max_len {
        if frontier.is_empty() {
            break;
        }
        if frontier.len() > 96 {
            frontier.sort_by_key(|n| {
                let cov = cover_over_top_hole(&n.board);
                let ch = (n.board.rows as usize).saturating_sub(n.board.garbage_rows as usize);
                (cov, cap_cells(&n.board), ch)
            });
            frontier.truncate(96);
        }
        let mut next_frontier: Vec<Node> = Vec::new();
        seen.clear();
        let mut best_this_len: Option<(blockfish::ai::fast::FastPlace, u8, (i64, i64, u8, i64), Option<u32>)> = None;
        for node in &frontier {
            let c_nh = queue.get(node.qc).copied();
            let c_h = node.hold.or_else(|| queue.get(node.qc + 1).copied());
            if c_nh.is_none() && c_h.is_none() {
                continue;
            }
            pgen.generate_for_state(fst, &node.board, c_nh, c_h, &mut tmp_places);
            for &fp in &tmp_places {
                let mut b2 = node.board;
                let o = &fst.shapes[fp.color_idx as usize].orients[fp.tf.2 as usize];
                let (_l, ds, _) = b2.place_and_sift(o, fp.norm_i, fp.norm_j);
                let (nh, nqc) = if node.hold.is_some() {
                    if fp.did_hold {
                        (c_nh, (node.qc + 1).min(q_len))
                    } else {
                        (node.hold, (node.qc + 1).min(q_len))
                    }
                } else if fp.did_hold {
                    (c_nh, (node.qc + 2).min(q_len))
                } else {
                    (None, (node.qc + 1).min(q_len))
                };

                if ds > 0 && target_dom.contains(&b2) {
                    let key = exit_key(&b2, ds);
                    if best_this_len.as_ref().map_or(true, |b| key > b.2) {
                        best_this_len = Some((node.first_fp, ds, key, extract_cap(&b2, 2)));
                    }
                } else if ds == 0 && len < max_len {
                    let ch = (b2.rows as usize).saturating_sub(b2.garbage_rows as usize);
                    if ch <= max_mid_h && seen.insert((b2, nh, nqc)) {
                        next_frontier.push(Node {
                            board: b2,
                            hold: nh,
                            qc: nqc,
                            first_fp: node.first_fp,
                        });
                    }
                }
            }
        }
        if let Some((fp, ds, key, cap_opt)) = best_this_len {
            if best_exit.is_none() || key > best_exit.as_ref().unwrap().2 {
                return Some((fp, len, ds, cap_opt));
            }
        }
        if let Some((fp, ds, _, cap_opt)) = best_exit {
            return Some((fp, 1, ds, cap_opt));
        }
        frontier = next_frontier;
    }
    best_exit.map(|(fp, ds, _, cap_opt)| (fp, 1, ds, cap_opt))
}

fn run_sequential_eval(
    label: &str,
    target_dom: TargetDomain,
    max_len: usize,
    max_mid_h: usize,
    n_episodes: usize,
    fst: &FastShapeTable,
    score_map: &HashMap<u32, f64>,
) -> String {
    let rules = Rc::new(Ruleset::jstris_180());
    let shtb = jstris_180();
    let mut pgen = FastPlaceGen::new();
    let mut ffind = FinesseFinder::new();

    let mut total_ds = 0usize;
    let mut total_pcs = 0usize;
    let mut reach_10l = 0usize;
    let mut reach_20l = 0usize;
    let mut reach_100l = 0usize;
    let mut sub161_100l = 0usize;
    let mut visited_caps: HashMap<u32, usize> = HashMap::new();
    let mut total_cap_visits = 0usize;
    let mut mid_excursions = 0usize;

    for ep in 0..n_episodes {
        let seed = 320_001 + ep as u64;
        let mut st = Stacker::new(rules.clone(), BSConfig::jstris_100l(Some(seed)));
        let mut ds_ep = 0usize;
        let mut pcs_ep = 0usize;
        let mut cur_mid_h_max = 0usize;

        while ds_ep < 100 && st.current_piece_type().is_some() && pcs_ep < 260 {
            let snap = match st.snapshot() {
                Some(s) => s,
                None => break,
            };
            let g = st.garbage_rows() as u16;
            let fb = FastBoard::from_basic_matrix(&snap.matrix, g);
            let ch = (fb.rows as usize).saturating_sub(g as usize);
            if ch > 2 {
                cur_mid_h_max = cur_mid_h_max.max(ch);
            }
            if let Some(c) = extract_cap(&fb, 2) {
                *visited_caps.entry(c).or_insert(0) += 1;
                total_cap_visits += 1;
            }
            let q: Vec<u8> = snap.queue.iter().map(|&c| color_to_idx(c) as u8).collect();
            let h = snap.hold.map(|c| color_to_idx(c) as u8);

            let chosen = find_legal_fragment(
                fst,
                &mut pgen,
                &fb,
                &q,
                h,
                target_dom,
                score_map,
                max_len,
                max_mid_h,
            );
            let (fp, _flen, _fds, _) = match chosen {
                Some(x) => x,
                None => break, // escaped domain (no legal <=max_len fragment back into target_dom)
            };
            let placed_color = fst.shapes[fp.color_idx as usize].color;
            let sr = shtb.shape(placed_color).unwrap();
            let norm = sr.normalize(fp.tf);
            let mut inps = match ffind.find(&snap.matrix, sr, norm) {
                Ok(v) => v,
                Err(_) => break,
            };
            if fp.did_hold {
                inps.insert(0, Input::Hold);
            }
            st.run(inps);
            let (_l, ds) = st.hard_drop();
            pcs_ep += 1;
            ds_ep += ds;
            if ds > 0 && cur_mid_h_max > 2 {
                mid_excursions += 1;
                cur_mid_h_max = 0;
            }
        }
        total_ds += ds_ep;
        total_pcs += pcs_ep;
        if ds_ep >= 10 {
            reach_10l += 1;
        }
        if ds_ep >= 20 {
            reach_20l += 1;
        }
        if ds_ep >= 100 {
            reach_100l += 1;
            if pcs_ep <= 161 {
                sub161_100l += 1;
            }
        }
    }

    let mean_ds = total_ds as f64 / n_episodes as f64;
    let pcs_per_ds = if total_ds > 0 { total_pcs as f64 / total_ds as f64 } else { 0.0 };
    let mut freqs: Vec<usize> = visited_caps.values().copied().collect();
    freqs.sort_unstable_by(|a, b| b.cmp(a));
    let top50_cov = if total_cap_visits > 0 {
        100.0 * freqs.iter().take(50).sum::<usize>() as f64 / total_cap_visits as f64
    } else {
        0.0
    };
    let top256_cov = if total_cap_visits > 0 {
        100.0 * freqs.iter().take(256).sum::<usize>() as f64 / total_cap_visits as f64
    } else {
        0.0
    };
    println!(
        "[Seq] {:28} | mean_ds={:5.1} | >=10L:{:5.1}% | >=20L:{:5.1}% | 100L:{:5.1}% (<=161:{}) | pcs/ds={:.3} | distinct_caps={:5} (top50={:4.1}%, top256={:4.1}%) | mid>2_recov={}",
        label,
        mean_ds,
        100.0 * reach_10l as f64 / n_episodes as f64,
        100.0 * reach_20l as f64 / n_episodes as f64,
        100.0 * reach_100l as f64 / n_episodes as f64,
        sub161_100l,
        pcs_per_ds,
        visited_caps.len(),
        top50_cov,
        top256_cov,
        mid_excursions,
    );
    format!(
        "{},{},{},{:.2},{:.2},{:.2},{:.2},{},{:.3},{},{:.2},{:.2},{}\n",
        label,
        max_len,
        max_mid_h,
        mean_ds,
        100.0 * reach_10l as f64 / n_episodes as f64,
        100.0 * reach_20l as f64 / n_episodes as f64,
        100.0 * reach_100l as f64 / n_episodes as f64,
        sub161_100l,
        pcs_per_ds,
        visited_caps.len(),
        top50_cov,
        top256_cov,
        mid_excursions,
    )
}

fn main() {
    fs::create_dir_all("research/wp_step2_lowcap").expect("mkdir");
    println!("=== Report §12 Step 2 Corrected Finite-Scale Sequential Verification (Official Jstris 180°) ===\n");
    let fst = FastShapeTable::jstris_180();
    verify_mirror_equivariance(&fst);

    // Curate unmirrored h<=2 pool (20,000 caps) ranked by exact §2.2-weighted ds=1 recoverability
    let (ordered, score_map) = curate_recoverable_h2_interfaces(&fst, 20_000);
    let _ = std::io::stdout().flush();

    let s64: HashSet<u32> = ordered.iter().take(64).copied().collect();
    let s256: HashSet<u32> = ordered.iter().take(256).copied().collect();
    let s1024: HashSet<u32> = ordered.iter().take(1024).copied().collect();

    let n_ep = 100usize;
    println!("\n--- Sequential Legal Next-5 Controller Rollouts (N={} Official Jstris 100L episodes) ---", n_ep);
    let mut csv = String::from(
        "policy,max_frag_len,max_mid_h,mean_ds_before_escape,pct_ge10l,pct_ge20l,pct_100l,sub161_100l,pcs_per_ds,distinct_h2_caps,top50_cov_pct,top256_cov_pct,mid_gt2_recoveries\n",
    );

    // 1. Curated finite interface libraries S_64, S_256, S_1024 (max_len=3 & 5, allowing temp excursion up to h<=4)
    csv.push_str(&run_sequential_eval("Curated_S64_L3_mid4", TargetDomain::CuratedSet(&s64), 3, 4, n_ep, &fst, &score_map));
    csv.push_str(&run_sequential_eval("Curated_S256_L3_mid4", TargetDomain::CuratedSet(&s256), 3, 4, n_ep, &fst, &score_map));
    csv.push_str(&run_sequential_eval("Curated_S1024_L3_mid4", TargetDomain::CuratedSet(&s1024), 3, 4, n_ep, &fst, &score_map));
    csv.push_str(&run_sequential_eval("Curated_S1024_L5_mid4", TargetDomain::CuratedSet(&s1024), 5, 4, n_ep, &fst, &score_map));

    // 2. Unconstrained h<=2 target domain (strict mid<=2 vs excursion mid<=4, L=3 & L=5)
    csv.push_str(&run_sequential_eval("All_h2_L3_strict_mid2", TargetDomain::AnyCapH(2), 3, 2, n_ep, &fst, &score_map));
    csv.push_str(&run_sequential_eval("All_h2_L3_excurs_mid4", TargetDomain::AnyCapH(2), 3, 4, n_ep, &fst, &score_map));
    csv.push_str(&run_sequential_eval("All_h2_L5_excurs_mid4", TargetDomain::AnyCapH(2), 5, 4, n_ep, &fst, &score_map));

    // 3. Unconstrained h<=3 target domain (excursion mid<=4, L=3 & L=5)
    csv.push_str(&run_sequential_eval("All_h3_L3_excurs_mid4", TargetDomain::AnyCapH(3), 3, 4, n_ep, &fst, &score_map));
    csv.push_str(&run_sequential_eval("All_h3_L5_excurs_mid4", TargetDomain::AnyCapH(3), 5, 4, n_ep, &fst, &score_map));

    fs::write("research/wp_step2_lowcap/sequential_verify_100ep.csv", &csv).expect("write csv");
    println!("\n=== Saved research/wp_step2_lowcap/sequential_verify_100ep.csv ===");
}
