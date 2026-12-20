//! W1 single-layer window relaxation lower-bound solver for Jstris 100L Cheese Race.
//!
//! State: (n, d, hold in {0..7; 7=NONE}, S in 0..1023) -> max Z (i16, -1 = unreachable),
//! where S is the occupancy bitmask of Layer 1 (row directly above top garbage row)
//! and Z is the count of junk cells in Layer 2 and above.
//!
//! Plain-text stdin/file format (one record per line or whitespace-separated):
//!   <label> <piece_stream_chars> <hole_digits>
//! Outputs CSV lines to stdout:
//!   label,lb0,lb1,gap_lb1_lb0,time_ms,ub_checked
//! With `--backtrack`, also prints a witness relaxed trajectory for the first instance.

use std::env;
use std::fs;
use std::io::{self, BufRead};
use std::time::Instant;

const NONE: usize = 7;
const I_P: usize = 0;
const O_P: usize = 1;
const T_P: usize = 2;
const S_P: usize = 3;
const Z_P: usize = 4;
const J_P: usize = 5;
const L_P: usize = 6;
const PIECE_CHARS: [char; 7] = ['I', 'O', 'T', 'S', 'Z', 'J', 'L'];
const FULL: usize = 0x3FF; // 10 bits set
const NUM_MASKS: usize = 1023; // 0..1022 (non-full)

fn parse_piece(c: char) -> usize {
    match c {
        'I' => I_P,
        'O' => O_P,
        'T' => T_P,
        'S' => S_P,
        'Z' => Z_P,
        'J' => J_P,
        'L' => L_P,
        _ => panic!("unknown piece char: {c}"),
    }
}

/// Bottom-row widths W_t from support/guideline.json (verified by shapes.py).
fn bottom_widths(p: usize) -> &'static [usize] {
    match p {
        I_P => &[1, 4],
        O_P => &[2],
        T_P => &[1, 3],
        S_P => &[1, 2],
        Z_P => &[1, 2],
        J_P => &[1, 2, 3],
        L_P => &[1, 2, 3],
        _ => unreachable!(),
    }
}

/// Dig residual Layer-1 segments (lo, hi) relative to hole h, from support/guideline.json
/// (verified by shapes.py). Every segment contains 0 and has length 1..=3.
/// Cells left in Layer 2+ equal 3 - (hi - lo + 1).
fn dig_segments(p: usize) -> &'static [(i32, i32)] {
    match p {
        I_P => &[(0, 0)],
        O_P => &[],
        T_P => &[(-1, 0), (-1, 1), (0, 1)],
        S_P => &[(-1, 0)],
        Z_P => &[(0, 1)],
        J_P => &[(-2, 0), (0, 0)],
        L_P => &[(0, 0), (0, 2)],
        _ => unreachable!(),
    }
}

#[derive(Clone, Copy)]
struct SegMove {
    mask: u16,
    z_add: i16,
}

struct MoveTables {
    low: [Vec<SegMove>; 7],
    dig: [[Vec<SegMove>; 10]; 7],
}

impl MoveTables {
    fn new() -> Self {
        let low = std::array::from_fn(|p| {
            let mut v = Vec::new();
            for &w in bottom_widths(p) {
                let raw = (1u16 << w) - 1;
                for col in 0..=(10 - w) {
                    v.push(SegMove {
                        mask: raw << col,
                        z_add: (4 - w) as i16,
                    });
                }
            }
            v
        });
        let dig = std::array::from_fn(|p| {
            std::array::from_fn(|h| {
                let mut v = Vec::new();
                for &(lo, hi) in dig_segments(p) {
                    let c_lo = h as i32 + lo;
                    let c_hi = h as i32 + hi;
                    if c_lo >= 0 && c_hi < 10 {
                        let w = (c_hi - c_lo + 1) as u32;
                        let mask = (((1u16 << w) - 1) << (c_lo as u32)) as u16;
                        v.push(SegMove {
                            mask,
                            z_add: (3 - w as i16),
                        });
                    }
                }
                v
            })
        });
        Self { low, dig }
    }
}

/// Exact backward DP for LB0 (ignoring S; only O cannot dig and <=1 dig per lock).
/// Returns max_gain[n][hk] = max additional digs achievable in locks n..ub starting
/// with hold kind hk: 0=NONE, 1=O, 2=NON_O.
fn compute_max_d_gain(stream: &[usize], ub: usize) -> Vec<[i32; 3]> {
    let mut g = vec![[0i32; 3]; ub + 1];
    for n in (0..ub).rev() {
        // hk = 0 (NONE): p = n
        if n + 1 < stream.len() {
            let p0 = stream[n];
            let p1 = stream[n + 1];
            // play p0, keep NONE
            let opt1 = (p0 != O_P) as i32 + g[n + 1][0];
            // hold p0, play p1
            let hk_next = if p0 == O_P { 1 } else { 2 };
            let opt2 = (p1 != O_P) as i32 + g[n + 1][hk_next];
            g[n][0] = opt1.max(opt2);
        }
        // hk = 1 (O): p = n + 1
        if n + 1 < stream.len() {
            let pn = stream[n + 1];
            // play pn, keep O
            let opt1 = (pn != O_P) as i32 + g[n + 1][1];
            // play O (cannot dig), hold pn
            let hk_next = if pn == O_P { 1 } else { 2 };
            let opt2 = g[n + 1][hk_next];
            g[n][1] = opt1.max(opt2);
        }
        // hk = 2 (NON_O): p = n + 1
        if n + 1 < stream.len() {
            let pn = stream[n + 1];
            // play pn, keep NON_O
            let opt1 = (pn != O_P) as i32 + g[n + 1][2];
            // play NON_O (dig=1), hold pn
            let hk_next = if pn == O_P { 1 } else { 2 };
            let opt2 = 1 + g[n + 1][hk_next];
            g[n][2] = opt1.max(opt2);
        }
    }
    g
}

fn solve_lb0(stream: &[usize], target: usize) -> usize {
    for ub in target..=stream.len().saturating_sub(1) {
        let g = compute_max_d_gain(stream, ub);
        if g[0][0] as usize >= target {
            return ub;
        }
    }
    usize::MAX
}

#[inline]
fn hold_kind(h: usize) -> usize {
    if h == NONE {
        0
    } else if h == O_P {
        1
    } else {
        2
    }
}

#[inline]
fn idx(d: usize, h: usize, s: usize) -> usize {
    ((d * 8) + h) * NUM_MASKS + s
}

#[inline]
fn ridx(d: usize, h: usize) -> usize {
    d * 8 + h
}

/// Check if W1 relaxation can reach d == target within exactly <= ub locks.
/// Returns (feasible, optional_saved_layers_for_backtrack).
fn check_w1_feasible(
    stream: &[usize],
    holes: &[usize],
    tables: &MoveTables,
    target: usize,
    ub: usize,
    save_layers: bool,
) -> (bool, Vec<Vec<i16>>) {
    let max_gain = compute_max_d_gain(stream, ub);
    if (max_gain[0][0] as usize) < target {
        return (false, Vec::new());
    }

    let stride_d = target + 1;
    let total = stride_d * 8 * NUM_MASKS;
    let mut cur = vec![-1i16; total];
    let mut nxt = vec![-1i16; total];
    let mut zmax_reset = vec![-1i16; stride_d * 8];
    cur[idx(0, NONE, 0)] = 0;

    let mut saved = if save_layers {
        Vec::with_capacity(ub + 1)
    } else {
        Vec::new()
    };
    if save_layers {
        saved.push(cur.clone());
    }

    let popcnt: [i16; NUM_MASKS] = std::array::from_fn(|m| m.count_ones() as i16);

    for n in 0..ub {
        nxt.fill(-1);
        zmax_reset.fill(-1);

        let d_min_base = [
            (target as i32 - max_gain[n][0]).max(0) as usize,
            (target as i32 - max_gain[n][1]).max(0) as usize,
            (target as i32 - max_gain[n][2]).max(0) as usize,
        ];
        let d_max = n.min(target);
        let rem_next = &max_gain[n + 1];
        let need_min = |d_new: usize, nh: usize| -> bool {
            d_new + rem_next[hold_kind(nh)] as usize >= target
        };

        for d in 0..=d_max {
            for h in 0..8 {
                let hk = hold_kind(h);
                if d < d_min_base[hk] {
                    continue;
                }
                let p = n + usize::from(h != NONE);
                // Two piece choices: (piece_played, next_hold)
                let choices: [(usize, usize); 2] = if h == NONE {
                    if p + 1 >= stream.len() {
                        continue;
                    }
                    [(stream[p], NONE), (stream[p + 1], stream[p])]
                } else {
                    if p >= stream.len() {
                        continue;
                    }
                    [(stream[p], h), (h, stream[p])]
                };

                let base = idx(d, h, 0);
                // Pre-check if either choice can still reach target with no dig or with dig
                let c0_ok_nodig = need_min(d, choices[0].1);
                let c1_ok_nodig = need_min(d, choices[1].1);
                let c0_ok_dig = d < target && choices[0].0 != O_P && need_min(d + 1, choices[0].1);
                let c1_ok_dig = d < target && choices[1].0 != O_P && need_min(d + 1, choices[1].1);
                if !(c0_ok_nodig || c1_ok_nodig || c0_ok_dig || c1_ok_dig) {
                    continue;
                }

                // Skip empty (d, h) slices
                let mut any = false;
                for s in 0..NUM_MASKS {
                    if cur[base + s] >= 0 {
                        any = true;
                        break;
                    }
                }
                if !any {
                    continue;
                }

                let hole_col = if d < target { holes[d] } else { 0 };
                let hole_bit = 1u16 << hole_col;

                for (ci, &(piece, nh)) in choices.iter().enumerate() {
                    let ok_nodig = if ci == 0 { c0_ok_nodig } else { c1_ok_nodig };
                    let ok_dig = if ci == 0 { c0_ok_dig } else { c1_ok_dig };
                    let nb_nodig = idx(d, nh, 0);
                    let nr_nodig = ridx(d, nh);
                    let nb_dig = if ok_dig { idx(d + 1, nh, 0) } else { 0 };
                    let nr_dig = if ok_dig { ridx(d + 1, nh) } else { 0 };
                    let low_moves = &tables.low[piece];
                    let dig_moves = &tables.dig[piece][hole_col];

                    for s in 0..NUM_MASKS {
                        let z = cur[base + s];
                        if z < 0 {
                            continue;
                        }
                        let su = s as u16;
                        if ok_nodig {
                            // High placement
                            let zh = z + 4;
                            let slot = &mut nxt[nb_nodig + s];
                            if zh > *slot {
                                *slot = zh;
                            }
                            // Low non-dig placements (may block hole)
                            for mv in low_moves {
                                if (su & mv.mask) == 0 {
                                    let ns = (su | mv.mask) as usize;
                                    let nz = z + mv.z_add;
                                    if ns == FULL {
                                        let rz = &mut zmax_reset[nr_nodig];
                                        if nz > *rz {
                                            *rz = nz;
                                        }
                                    } else {
                                        let slot = &mut nxt[nb_nodig + ns];
                                        if nz > *slot {
                                            *slot = nz;
                                        }
                                    }
                                }
                            }
                        }
                        if ok_dig && (su & hole_bit) == 0 {
                            for mv in dig_moves {
                                if (su & mv.mask) == 0 {
                                    let ns = (su | mv.mask) as usize;
                                    let nz = z + mv.z_add;
                                    if ns == FULL {
                                        let rz = &mut zmax_reset[nr_dig];
                                        if nz > *rz {
                                            *rz = nz;
                                        }
                                    } else {
                                        let slot = &mut nxt[nb_dig + ns];
                                        if nz > *slot {
                                            *slot = nz;
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }

        // Apply Layer-1 full-clear resets: choose any non-full R with |R| <= Zmax
        for d in 0..=target.min(n + 1) {
            for h in 0..8 {
                let zmax = zmax_reset[ridx(d, h)];
                if zmax < 0 {
                    continue;
                }
                let nb = idx(d, h, 0);
                for r in 0..NUM_MASKS {
                    let pop = popcnt[r];
                    if zmax >= pop {
                        let nz = zmax - pop;
                        let slot = &mut nxt[nb + r];
                        if nz > *slot {
                            *slot = nz;
                        }
                    }
                }
            }
        }

        std::mem::swap(&mut cur, &mut nxt);
        if save_layers {
            saved.push(cur.clone());
        }
    }

    // Check if d == target is reachable at layer ub
    let base = idx(target, 0, 0);
    let feasible = cur[base..base + 8 * NUM_MASKS].iter().any(|&z| z >= 0);
    (feasible, saved)
}

/// Reconstruct one relaxed optimal witness trajectory from saved layers.
fn backtrack_witness(
    stream: &[usize],
    holes: &[usize],
    tables: &MoveTables,
    target: usize,
    ub: usize,
    saved: &[Vec<i16>],
) -> Vec<String> {
    // Pick a reachable terminal state with maximal Z
    let last = &saved[ub];
    let mut best = (0usize, 0usize, -1i16);
    for h in 0..8 {
        for s in 0..NUM_MASKS {
            let z = last[idx(target, h, s)];
            if z > best.2 {
                best = (h, s, z);
            }
        }
    }
    assert!(best.2 >= 0);
    let (mut cur_d, mut cur_h, mut cur_s, mut cur_z) = (target, best.0, best.1, best.2);
    let mut steps = Vec::with_capacity(ub);

    for n in (0..ub).rev() {
        let prev = &saved[n];
        let mut found = None;
        'outer: for d in [cur_d, cur_d.saturating_sub(1)] {
            if d > cur_d || d > n {
                continue;
            }
            let is_dig_step = d + 1 == cur_d;
            let hole_col = if d < target { holes[d] } else { 0 };
            let hole_bit = 1u16 << hole_col;
            for h in 0..8 {
                let p = n + usize::from(h != NONE);
                let choices: [(usize, usize, &str); 2] = if h == NONE {
                    if p + 1 >= stream.len() {
                        continue;
                    }
                    [(stream[p], NONE, "play"), (stream[p + 1], stream[p], "hold")]
                } else {
                    if p >= stream.len() {
                        continue;
                    }
                    [(stream[p], h, "play"), (h, stream[p], "hold")]
                };
                for &(piece, nh, act) in &choices {
                    if nh != cur_h {
                        continue;
                    }
                    if is_dig_step && piece == O_P {
                        continue;
                    }
                    let base = idx(d, h, 0);
                    for s in 0..NUM_MASKS {
                        let z = prev[base + s];
                        if z < 0 {
                            continue;
                        }
                        let su = s as u16;
                        if !is_dig_step {
                            // High place
                            if s == cur_s && z + 4 >= cur_z {
                                found = Some((
                                    d,
                                    h,
                                    s,
                                    z,
                                    format!(
                                        "n={n:3} d={d:2}->{cur_d:2} {act} {} h={}->{cur_h} HIGH S={s:010b} Z={z}->{}",
                                        PIECE_CHARS[piece],
                                        if h == NONE { '-' } else { PIECE_CHARS[h] },
                                        z + 4
                                    ),
                                ));
                                break 'outer;
                            }
                            for mv in &tables.low[piece] {
                                if (su & mv.mask) == 0 {
                                    let ns = (su | mv.mask) as usize;
                                    let nz = z + mv.z_add;
                                    if ns == FULL {
                                        let pop = cur_s.count_ones() as i16;
                                        if nz >= pop && nz - pop >= cur_z {
                                            found = Some((
                                                d,
                                                h,
                                                s,
                                                z,
                                                format!(
                                                    "n={n:3} d={d:2}->{cur_d:2} {act} {} LOW+CLEAR Z={z}->{nz} reset_R={cur_s:010b}(|{pop}|) Z'={}",
                                                    PIECE_CHARS[piece],
                                                    nz - pop
                                                ),
                                            ));
                                            break 'outer;
                                        }
                                    } else if ns == cur_s && nz >= cur_z {
                                        found = Some((
                                            d,
                                            h,
                                            s,
                                            z,
                                            format!(
                                                "n={n:3} d={d:2}->{cur_d:2} {act} {} LOW mask={:010b} Z={z}->{nz}",
                                                PIECE_CHARS[piece], mv.mask
                                            ),
                                        ));
                                        break 'outer;
                                    }
                                }
                            }
                        } else if (su & hole_bit) == 0 {
                            for mv in &tables.dig[piece][hole_col] {
                                if (su & mv.mask) == 0 {
                                    let ns = (su | mv.mask) as usize;
                                    let nz = z + mv.z_add;
                                    if ns == FULL {
                                        let pop = cur_s.count_ones() as i16;
                                        if nz >= pop && nz - pop >= cur_z {
                                            found = Some((
                                                d,
                                                h,
                                                s,
                                                z,
                                                format!(
                                                    "n={n:3} d={d:2}->{cur_d:2} {act} {} DIG(h={hole_col})+CLEAR Z={z}->{nz} reset_R={cur_s:010b}(|{pop}|) Z'={}",
                                                    PIECE_CHARS[piece],
                                                    nz - pop
                                                ),
                                            ));
                                            break 'outer;
                                        }
                                    } else if ns == cur_s && nz >= cur_z {
                                        found = Some((
                                            d,
                                            h,
                                            s,
                                            z,
                                            format!(
                                                "n={n:3} d={d:2}->{cur_d:2} {act} {} DIG(h={hole_col}) mask={:010b} Z={z}->{nz}",
                                                PIECE_CHARS[piece], mv.mask
                                            ),
                                        ));
                                        break 'outer;
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }
        let (pd, ph, ps, pz, desc) = found.expect("backtrack failed to find predecessor");
        steps.push(desc);
        cur_d = pd;
        cur_h = ph;
        cur_s = ps;
        cur_z = pz;
    }
    steps.reverse();
    steps
}

fn solve_instance(
    stream: &[usize],
    holes: &[usize],
    tables: &MoveTables,
    max_ub: usize,
    do_backtrack: bool,
) -> (usize, usize, Vec<String>) {
    let target = holes.len();
    let lb0 = solve_lb0(stream, target);
    let mut ub = lb0;
    while ub <= max_ub {
        let (ok, saved) = check_w1_feasible(stream, holes, tables, target, ub, do_backtrack);
        if ok {
            let witness = if do_backtrack {
                backtrack_witness(stream, holes, tables, target, ub, &saved)
            } else {
                Vec::new()
            };
            return (lb0, ub, witness);
        }
        ub += 1;
    }
    (lb0, usize::MAX, Vec::new())
}

fn main() {
    let args: Vec<String> = env::args().collect();
    let mut max_ub: usize = 200;
    let mut maxdigs_k: Option<usize> = None;
    let mut do_backtrack = false;
    let mut file_path: Option<String> = None;

    let mut i = 1;
    while i < args.len() {
        match args[i].as_str() {
            "--max-ub" => {
                i += 1;
                max_ub = args[i].parse().expect("bad --max-ub");
            }
            "--maxdigs" => {
                i += 1;
                maxdigs_k = Some(args[i].parse().expect("bad --maxdigs"));
            }
            "--backtrack" => do_backtrack = true,
            p => file_path = Some(p.to_string()),
        }
        i += 1;
    }

    let tables = MoveTables::new();
    let lines: Vec<String> = match file_path {
        Some(p) => fs::read_to_string(p)
            .expect("read input")
            .lines()
            .map(|s| s.to_string())
            .collect(),
        None => io::stdin()
            .lock()
            .lines()
            .map(|l| l.expect("stdin"))
            .collect(),
    };

    if let Some(k) = maxdigs_k {
        println!("label,k,maxdigs");
        for line in lines {
            let line = line.trim();
            if line.is_empty() || line.starts_with('#') {
                continue;
            }
            let parts: Vec<&str> = line.split_whitespace().collect();
            assert!(parts.len() == 3, "expected 3 fields: label pieces holes");
            let label = parts[0];
            let stream: Vec<usize> = parts[1].chars().map(parse_piece).collect();
            let g = compute_max_d_gain(&stream, k);
            println!("{label},{k},{}", g[0][0]);
        }
        return;
    }

    println!("label,lb0,lb1,gap,time_ms");
    let mut bt_done = false;
    for line in lines {
        let line = line.trim();
        if line.is_empty() || line.starts_with('#') {
            continue;
        }
        let parts: Vec<&str> = line.split_whitespace().collect();
        assert!(parts.len() == 3, "expected 3 fields: label pieces holes");
        let label = parts[0];
        let stream: Vec<usize> = parts[1].chars().map(parse_piece).collect();
        let holes: Vec<usize> = parts[2]
            .chars()
            .map(|c| c.to_digit(10).expect("digit") as usize)
            .collect();
        let t0 = Instant::now();
        let bt = do_backtrack && !bt_done;
        let (lb0, lb1, witness) = solve_instance(&stream, &holes, &tables, max_ub, bt);
        let ms = t0.elapsed().as_secs_f64() * 1000.0;
        let gap = if lb1 == usize::MAX {
            -1
        } else {
            (lb1 as i64) - (lb0 as i64)
        };
        println!("{label},{lb0},{lb1},{gap},{ms:.2}");
        if bt {
            bt_done = true;
            eprintln!("=== Witness for {label} (lb0={lb0}, lb1={lb1}) ===");
            for w in witness {
                eprintln!("{w}");
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_all_same_hole_impossible_under_seal() {
        // Two consecutive holes at column 0: after digging hole 0, every non-O piece
        // places a cell in column 0 of Layer 1! So digging hole 1 requires clearing
        // Layer 1 FIRST, which needs at least 9 other cells in Layer 1.
        // With 2 pieces [I, I] and holes [0, 0]: cannot dig both in 2 locks!
        let tables = MoveTables::new();
        let stream: Vec<usize> = "IIIIIIII".chars().map(parse_piece).collect();
        let holes = vec![0, 0];
        let (lb0, lb1, _) = solve_instance(&stream, &holes, &tables, 20, false);
        assert_eq!(lb0, 2);
        // To clear Layer 1 after I digs (1 cell at col 0, Z=2): need 9 more cells in L1.
        // Wait: 1 I flat gives 4 cells, 1 I flat gives 4 cells, 1 I vert gives 1 cell -> 3 locks!
        // Total: dig(1) + flat(4) + flat(4) + vert(1 -> clear!) + dig(1) = 5 locks!
        assert_eq!(lb1, 5, "two identical holes with all I pieces require 5 locks");
    }

    #[test]
    fn test_o_piece_forces_lb0() {
        let tables = MoveTables::new();
        // O, O, I, I, I -> must lock at least 1 O to dig 2 holes (at most 1 O kept in hold)
        let stream: Vec<usize> = "OOIII".chars().map(parse_piece).collect();
        let holes = vec![2, 5];
        let (lb0, lb1, _) = solve_instance(&stream, &holes, &tables, 10, false);
        assert_eq!(lb0, 3);
        assert!(lb1 >= lb0);
        // Digging 2 (I) and 5 (I) in 3 locks with one O played high is feasible!
        assert_eq!(lb1, 3);
    }

    #[test]
    fn test_adjacent_dig_collision_j_l_t() {
        let tables = MoveTables::new();
        // First hole at 3, second at 2, third at 1 with [T, T, T]:
        // T has segs (-1,0), (-1,1), (0,1), EVERY one contains col 3 and at least one of {2, 4}.
        // Even if T1 uses (0,1) -> occupies {3,4}, T2 can dig h=2 using (-1,0) -> occupies {1,2},
        // then T3 CANNOT dig h=1 because col 1 is occupied! Wait: if T1 uses (0,1)={3,4},
        // T2 at h=2 uses (-1,0)={1,2}, then {1,2,3,4} are occupied, blocking h=1.
        // If T1 uses (0,1)={3,4}, T2 at h=2 uses (-1,1)={1,2,3} -> collides at 3!
        // So [3,2,1] with T,T,T is NOT diggable in 3 locks!
        let stream: Vec<usize> = "TTTTTTT".chars().map(parse_piece).collect();
        let holes = vec![3, 2, 1];
        let (lb0, lb1, _) = solve_instance(&stream, &holes, &tables, 10, false);
        assert_eq!(lb0, 3);
        assert!(lb1 > 3, "T,T,T on holes 3,2,1 must require >3 locks, got {lb1}");
    }

    #[test]
    fn test_mirror_symmetry() {
        let tables = MoveTables::new();
        let s1: Vec<usize> = "SZJLTIOZSLJTIO".chars().map(parse_piece).collect();
        let mirror_piece = |p: usize| match p {
            S_P => Z_P,
            Z_P => S_P,
            J_P => L_P,
            L_P => J_P,
            x => x,
        };
        let s1_m: Vec<usize> = s1.iter().map(|&p| mirror_piece(p)).collect();
        let h1 = vec![0, 1, 2, 1, 3, 2, 4, 3];
        let h1_m: Vec<usize> = h1.iter().map(|&h| 9 - h).collect();
        let a = solve_instance(&s1, &h1, &tables, 20, false);
        let b = solve_instance(&s1_m, &h1_m, &tables, 20, false);
        assert_eq!((a.0, a.1), (b.0, b.1), "mirror symmetry violated");
    }

    #[test]
    fn test_blocking_hole_is_allowed_for_clear() {
        // Test that low placement IS allowed to cover the current hole h (blocking it to clear L1).
        let tables = MoveTables::new();
        // Start with holes [0, 0] and [I, I, I, I, I] -> only passes test_all_same_hole if blocking h=0 works!
        let stream: Vec<usize> = "IIIIII".chars().map(parse_piece).collect();
        let holes = vec![0, 0];
        let (_, lb1, _) = solve_instance(&stream, &holes, &tables, 10, false);
        assert_eq!(lb1, 5);
    }
}
