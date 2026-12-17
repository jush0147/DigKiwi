//! Complete Official Jstris vs DigKiwi Rule Alignment Verification Suite (§2 & §12 Step 1)
//!
//! Independently verifies every rule dimension from `cheese_first_principles_zh_TW.md`:
//!   1. End-to-end turn-by-turn official replay execution (`out_1` 162 pcs + `out_2` 167 pcs = 329 turns)
//!      on `Stacker` (`Ruleset::jstris_180()`, `jstris_ceiling=true`):
//!      - Turn-start observables (`active_piece`, `hold`, `previews`, `20x10 board`, `garbage_height`, `lines_remaining`)
//!      - Exact action replay including 50 `ROTATE_180` actions
//!      - Post-clear `20x10` board cell-for-cell, `lines_cleared`, `garbage_lines_cleared`
//!      - Official §2.1 refill count + post-garbage `20x10` board cell-for-cell
//!   2. `FastPlaceGen` + `FinesseFinder` + `StackerExt` end-to-end 180° verification across all 329 turns,
//!      explicitly confirming `out_2 step=160` is unreachable in 90°-only SRS and reachable via `Input::Rot180` in `jstris_180()`
//!   3. Official Jstris §2.4 ceiling, `deadline` (y=20), partial lock-out, full lock-out, no-overwrite,
//!      deadline line-clear, garbage push to deadline, and spawn-shift + deadline block-out tests
//!   4. Official Jstris §2.1 refill edge cases (G=3, normal-clear 0-refill, l=0->9, endgame, empty-hold reveal)
//!   5. Official Jstris 180-spin kick tables (`Ruleset::jstris_180` & `ShapeTable::jstris_180`)
//!   6. Official Jstris §2.2 rounded hole kernel stationary distribution (1,000,000 transitions)
//!   7. Official Jstris §2.3 first-bag (S,Z)/(Z,S) rejection (20,000 seeds) + independent RNGs
//!   8. Legacy DigKiwi & frozen BC-4 168-piece PB replay 168/168 regression check

use block_stacker::{Config as BSConfig, Ruleset, Stacker};
use blockfish::{
    ai::fast::{color_to_idx, FastBoard, FastPlaceGen, FastShapeTable, EMPTY_ROW},
    finesse::FinesseFinder,
    shape::{jstris_180, srs},
    Input, StackerExt as _,
};
use serde::Deserialize;
use std::collections::HashSet;
use std::convert::TryInto;
use std::fs::File;
use std::io::BufReader;
use std::rc::Rc;

#[derive(Deserialize)]
struct ObsStart {
    active_piece: String,
    hold_piece: Option<String>,
    visible_previews: Vec<String>,
    board_ascii: Vec<String>,
    garbage_height: u16,
    lines_remaining: u16,
}

#[derive(Deserialize)]
struct TurnAction {
    action: String,
}

#[derive(Deserialize)]
struct GarbageAdded {
    hole_column: usize,
}

#[derive(Deserialize)]
struct ExpertPlacement {
    placement_index: usize,
    observable_at_turn_start: ObsStart,
    lines_cleared: usize,
    garbage_lines_cleared_on_turn: usize,
    garbage_height_after_clear: u16,
    lines_remaining_before: u16,
    garbage_added_after_placement: Vec<GarbageAdded>,
    board_after_clear_before_garbage_ascii: Vec<String>,
    board_after_turn_garbage_ascii: Vec<String>,
    turn_actions: Vec<TurnAction>,
}

fn parse_jstris_ascii_to_occupied(rows_top_down: &[String]) -> Vec<((u16, u16), char)> {
    let mut out = Vec::new();
    for (top_idx, line) in rows_top_down.iter().enumerate() {
        let r = (19 - top_idx) as u16;
        for (c, ch) in line.chars().enumerate() {
            if ch != '.' {
                out.push(((r, c as u16), ch));
            }
        }
    }
    out
}

fn stacker_to_jstris_ascii(st: &Stacker) -> Vec<String> {
    let mut grid = [['.'; 10]; 20];
    for ((r, c), ch) in st.matrix() {
        if r < 20 && c < 10 {
            grid[(19 - r) as usize][c as usize] = ch;
        }
    }
    grid.iter().map(|row| row.iter().collect()).collect()
}

fn ascii_to_bitmask_rows(rows_top_down: &[String]) -> [u16; 20] {
    let mut out = [0u16; 20];
    for (top_idx, line) in rows_top_down.iter().enumerate() {
        let r = 19 - top_idx;
        let mut mask = 0u16;
        for (c, ch) in line.chars().enumerate() {
            if ch != '.' {
                mask |= 1u16 << c;
            }
        }
        out[r] = mask;
    }
    out
}

fn fastboard_to_bitmask_rows(b: &FastBoard) -> [u16; 20] {
    let mut out = [0u16; 20];
    for r in 0..20 {
        if r < b.rows as usize {
            out[r] = b.data[r] & 0x3FF;
        }
    }
    out
}

fn str_to_piece(s: &str) -> char {
    s.chars().next().expect("non-empty piece str")
}

/// Test 1 & Test 2: Full end-to-end turn-by-turn official replay verification + 180° search/finesse verification.
fn test_official_replays_e2e() {
    let rules = Rc::new(Ruleset::jstris_180());
    let shtb_srs = srs();
    let fst_srs = FastShapeTable::from_shape_table(&shtb_srs);
    let shtb_180 = jstris_180();
    let fst_180 = FastShapeTable::from_shape_table(&shtb_180);
    let mut pgen = FastPlaceGen::new();
    let mut ffind = FinesseFinder::new();
    let mut fplaces = Vec::new();

    let mut total_turns = 0usize;
    let mut total_180_actions = 0usize;
    let mut legacy_refill_matches = 0usize;
    let mut srs_unreachable_turns = Vec::new();
    let mut j180_reachable = 0usize;
    let mut j180_finesse_ok = 0usize;

    let fixtures = std::env::var_os("JSTRIS_FIXTURES")
        .map(std::path::PathBuf::from)
        .unwrap_or_else(|| "/tmp".into());
    for (label, path) in [
        ("out_1 (162 pcs)", fixtures.join("out_1/placements.json")),
        ("out_2 (167 pcs)", fixtures.join("out_2/placements.json")),
    ] {
        let f = File::open(path).expect("open reconstructed official Jstris replay");
        let ps: Vec<ExpertPlacement> = serde_json::from_reader(BufReader::new(f)).expect("parse json");

        for p in &ps {
            total_turns += 1;
            let obs = &p.observable_at_turn_start;
            let occupied = parse_jstris_ascii_to_occupied(&obs.board_ascii);
            let cur = str_to_piece(&obs.active_piece);
            let held = obs.hold_piece.as_deref().map(str_to_piece);
            let previews: Vec<char> = obs.visible_previews.iter().map(|s| str_to_piece(s)).collect();

            let mut st = Stacker::from_jstris_state(
                rules.clone(),
                &occupied,
                &[],
                cur,
                held,
                &previews,
            );

            // Verify turn-start observables
            assert_eq!(st.current_piece_type(), Some(cur), "{} step {} cur", label, p.placement_index);
            assert_eq!(st.held(), held, "{} step {} hold", label, p.placement_index);
            assert_eq!(
                &st.next()[..previews.len()],
                &previews[..],
                "{} step {} previews",
                label,
                p.placement_index
            );
            assert_eq!(
                st.garbage_rows() as u16,
                obs.garbage_height,
                "{} step {} garbage_height",
                label,
                p.placement_index
            );
            assert_eq!(
                stacker_to_jstris_ascii(&st),
                obs.board_ascii,
                "{} step {} start board",
                label,
                p.placement_index
            );

            // Replay exact actions on Stacker (including ROTATE_180)
            let mut hd_res = None;
            for act in &p.turn_actions {
                match act.action.as_str() {
                    "MOVE_LEFT" => { st.move_horizontal(-1); }
                    "MOVE_RIGHT" => { st.move_horizontal(1); }
                    "ROTATE_LEFT" => { st.rotate(-1); }
                    "ROTATE_RIGHT" => { st.rotate(1); }
                    "ROTATE_180" => {
                        total_180_actions += 1;
                        st.rotate(2);
                    }
                    "HOLD_BLOCK" => { st.hold(); }
                    "SOFT_DROP_BEGIN_END" | "GRAVITY_STEP" => { st.sonic_drop(); }
                    "HARD_DROP" => { hd_res = Some(st.hard_drop()); }
                    other => panic!("unexpected replay action {} at {} step {}", other, label, p.placement_index),
                }
            }
            let (lines, ds) = hd_res.expect("turn must end with HARD_DROP");
            assert_eq!(lines, p.lines_cleared, "{} step {} lines_cleared", label, p.placement_index);
            assert_eq!(ds, p.garbage_lines_cleared_on_turn, "{} step {} ds", label, p.placement_index);

            // Verify post-clear board cell-for-cell (20x10 = 200 cells)
            assert_eq!(
                stacker_to_jstris_ascii(&st),
                p.board_after_clear_before_garbage_ascii,
                "{} step {} post-clear board mismatch!",
                label,
                p.placement_index
            );

            // Verify §2.1 refill count vs Legacy
            let actual_added = p.garbage_added_after_placement.len();
            let rem_after = p.lines_remaining_before.saturating_sub(ds as u16);
            let unspawned = rem_after.saturating_sub(p.garbage_height_after_clear) as usize;
            let expected_jstris = if lines == 0 {
                9usize.saturating_sub(p.garbage_height_after_clear as usize).min(unspawned)
            } else if ds == 0 {
                0
            } else if p.garbage_height_after_clear < 3 && unspawned > 0 {
                1
            } else {
                0
            };
            assert_eq!(
                expected_jstris, actual_added,
                "{} step {} §2.1 refill mismatch",
                label, p.placement_index
            );
            let legacy_target = if lines > 0 { 4usize } else { 9usize };
            let expected_legacy = legacy_target
                .saturating_sub(p.garbage_height_after_clear as usize)
                .min(unspawned);
            if expected_legacy == actual_added {
                legacy_refill_matches += 1;
            }

            // Push recorded garbage holes and verify post-garbage 20x10 board cell-for-cell!
            for g in &p.garbage_added_after_placement {
                st.push_garbage_line(g.hole_column as u16);
            }
            assert_eq!(
                stacker_to_jstris_ascii(&st),
                p.board_after_turn_garbage_ascii,
                "{} step {} post-garbage board mismatch!",
                label,
                p.placement_index
            );

            // Verify FastPlaceGen + FinesseFinder reachability (90° SRS vs Official Jstris 180°)
            let target_bits = ascii_to_bitmask_rows(&p.board_after_clear_before_garbage_ascii);
            let st_start = Stacker::from_jstris_state(
                rules.clone(),
                &occupied,
                &[],
                cur,
                held,
                &previews,
            );
            let snap = st_start.snapshot().unwrap();
            let fb_start = FastBoard::from_basic_matrix(&snap.matrix, obs.garbage_height);
            let c_nh = Some(color_to_idx(snap.queue[0]) as u8);
            let c_h = snap.hold.or_else(|| snap.queue.get(1).copied()).map(|c| color_to_idx(c) as u8);

            // Check 90°-only SRS reachability
            pgen.generate_for_state(&fst_srs, &fb_start, c_nh, c_h, &mut fplaces);
            let srs_found = fplaces.iter().any(|fp| {
                let mut b = fb_start;
                let o = &fst_srs.shapes[fp.color_idx as usize].orients[fp.tf.2 as usize];
                b.place_and_sift(o, fp.norm_i, fp.norm_j);
                fastboard_to_bitmask_rows(&b) == target_bits
            });
            if !srs_found {
                srs_unreachable_turns.push((label, p.placement_index));
            }

            // Check Official Jstris 180° reachability + FinesseFinder + StackerExt execution
            pgen.generate_for_state(&fst_180, &fb_start, c_nh, c_h, &mut fplaces);
            let j180_match = fplaces.iter().copied().find(|fp| {
                let mut b = fb_start;
                let o = &fst_180.shapes[fp.color_idx as usize].orients[fp.tf.2 as usize];
                b.place_and_sift(o, fp.norm_i, fp.norm_j);
                fastboard_to_bitmask_rows(&b) == target_bits
            });
            let fp = j180_match.unwrap_or_else(|| {
                panic!("{} step {} unreachable even with jstris_180()!", label, p.placement_index)
            });
            j180_reachable += 1;

            // Reconstruct exact inputs via FinesseFinder and execute on Stacker via StackerExt
            let placed_color = fst_180.shapes[fp.color_idx as usize].color;
            let sr = shtb_180.shape(placed_color).unwrap();
            let norm = sr.normalize(fp.tf);
            let mut inps = ffind
                .find(&snap.matrix, sr, norm)
                .unwrap_or_else(|_| panic!("FinesseFinder failed at {} step {}", label, p.placement_index));
            if fp.did_hold {
                inps.insert(0, Input::Hold);
            }
            if !srs_found {
                assert!(
                    inps.contains(&Input::Rot180),
                    "{} step {} was 180-only but FinesseFinder did not emit Input::Rot180!",
                    label,
                    p.placement_index
                );
            }
            let mut st_exec = Stacker::from_jstris_state(
                rules.clone(),
                &occupied,
                &[],
                cur,
                held,
                &previews,
            );
            st_exec.run(inps);
            st_exec.hard_drop();
            let exec_bits = ascii_to_bitmask_rows(&stacker_to_jstris_ascii(&st_exec));
            assert_eq!(
                exec_bits, target_bits,
                "{} step {} FinesseFinder+StackerExt execution board mismatch!",
                label, p.placement_index
            );
            j180_finesse_ok += 1;
        }
    }

    println!(
        "[PASS] Test 1 (End-to-End Official Replays): {}/{} turns (100.0%) exact observables, 20x10 post-clear & post-garbage boards, and {} ROTATE_180 actions! (Legacy refill: {}/{})",
        total_turns, total_turns, total_180_actions, legacy_refill_matches, total_turns
    );
    println!(
        "[PASS] Test 2 (FastPlaceGen + FinesseFinder + StackerExt 180°): {}/{} reachable & executable in jstris_180() | 180-only turns unreachable in 90°-SRS: {:?}",
        j180_finesse_ok, j180_reachable, srs_unreachable_turns
    );
    assert!(
        srs_unreachable_turns.contains(&("out_2 (167 pcs)", 160)),
        "expected out_2 step 160 to be a 180-only placement"
    );
}

/// Test 3: Official Jstris §2.4 ceiling, deadline (y=20), partial/full lock-out, no-overwrite,
/// deadline line-clear, garbage push to deadline, and spawn-shift + deadline block-out.
fn test_jstris_ceiling_and_deadline() {
    let rules = Rc::new(Ruleset::jstris_180());

    // 3a: Partial lock-out (some cells at y=20, some at y=19) does NOT top-out; writes y=20 to deadline
    // Fill rows 0..19 at cols 0 and 1 (away from spawn cols 3..6) -> O lands at (19,0..1) + (20,0..1)
    let mut occ = Vec::new();
    for r in 0..19u16 {
        occ.push(((r, 0), 'G'));
        occ.push(((r, 1), 'G'));
    }
    let mut st = Stacker::from_jstris_state(rules.clone(), &occ, &[], 'O', None, &['I', 'T', 'L', 'J', 'S']);
    for _ in 0..4 {
        st.move_horizontal(-1);
    }
    let (n, _) = st.hard_drop();
    assert_eq!(n, 0);
    assert!(!st.is_top_out(), "partial lock-out must NOT immediately top out");
    assert_eq!(st.deadline()[0], 'O', "cell at y=20 col 0 must enter deadline");
    assert_eq!(st.deadline()[1], 'O', "cell at y=20 col 1 must enter deadline");
    assert!(st.matrix().all(|((r, _), _)| r < 20), "visible matrix must stay < 20 rows");

    // 3a-2: No-overwrite on deadline: locking a second piece partially into y=20 must NOT overwrite existing deadline cell
    let mut occ_now = Vec::new();
    for r in 0..19u16 {
        occ_now.push(((r, 0), 'G'));
        occ_now.push(((r, 1), 'G'));
    }
    let mut st_now = Stacker::from_jstris_state(
        rules.clone(),
        &occ_now,
        &[(0, 'Z')],
        'O',
        None,
        &['I', 'T', 'L', 'J', 'S'],
    );
    for _ in 0..4 {
        st_now.move_horizontal(-1);
    }
    st_now.hard_drop();
    assert!(!st_now.is_top_out());
    assert_eq!(st_now.deadline()[0], 'Z', "existing deadline[0]='Z' must NOT be overwritten by 'O'");
    assert_eq!(st_now.deadline()[1], 'O', "empty deadline[1] must accept 'O'");

    // 3b: Full lock-out (all 4 cells at y >= 20) MUST top-out!
    let mut occ_full = Vec::new();
    for r in 0..20u16 {
        for c in 3..=6u16 {
            occ_full.push(((r, c), 'G'));
        }
    }
    let mut st_lo = Stacker::from_jstris_state(rules.clone(), &occ_full, &[], 'I', None, &['O', 'T', 'L', 'J', 'S']);
    // Spawn shifts I up from y=19 to y=20; hard-dropping locks all 4 cells at y=20 -> full lock-out!
    st_lo.hard_drop();
    assert!(st_lo.is_top_out(), "full lock-out (all cells y>=20) must top out");
    assert!(st_lo.current_piece_type().is_none(), "current piece must be None after lock-out");

    // 3c: Spawn overlapping deadline[4] triggers block-out
    let mut occ_nw = Vec::new();
    for r in 0..19u16 {
        occ_nw.push(((r, 4), 'G'));
        occ_nw.push(((r, 5), 'G'));
    }
    let st_nw = Stacker::from_jstris_state(
        rules.clone(),
        &occ_nw,
        &[(4, 'Z')],
        'O',
        None,
        &['T', 'L', 'J', 'S', 'I'],
    );
    // O spawns at (19,4),(19,5),(20,4),(20,5) -> collides with deadline[4]='Z' on spawn -> block-out!
    assert!(st_nw.is_top_out(), "spawn overlapping deadline[4] must trigger block-out!");
    assert!(st_nw.current_piece_type().is_none());

    // 3d: Garbage push shifts row 19 into deadline (y=20) and discards old deadline
    let mut occ_gp = Vec::new();
    occ_gp.push(((19, 2), 'T'));
    let mut st_gp = Stacker::from_jstris_state(
        rules.clone(),
        &occ_gp,
        &[(7, 'S')],
        'I',
        None,
        &['O', 'T', 'L', 'J', 'S'],
    );
    st_gp.push_garbage_line(0);
    assert_eq!(st_gp.deadline()[2], 'T', "row 19 cell must shift into deadline");
    assert_eq!(st_gp.deadline()[7], ' ', "old deadline must be discarded on garbage push");

    // 3e: Line clear pulls deadline down into row 19 and clears deadline
    let mut occ_lc = Vec::new();
    for c in 0..9u16 {
        occ_lc.push(((0, c), 'G'));
    }
    let mut st_lc = Stacker::from_jstris_state(
        rules.clone(),
        &occ_lc,
        &[(1, 'L')],
        'I',
        None,
        &['O', 'T', 'L', 'J', 'S'],
    );
    st_lc.rotate(1);
    for _ in 0..6 {
        st_lc.move_horizontal(1);
    }
    let (n_lc, ds_lc) = st_lc.hard_drop();
    assert_eq!((n_lc, ds_lc), (1, 1));
    assert_eq!(st_lc.deadline()[1], ' ', "deadline must clear after matrix line clear");
    assert!(
        st_lc.matrix().any(|((r, c), cc)| r == 19 && c == 1 && cc == 'L'),
        "deadline cell must shift down to row 19 on line clear"
    );

    println!(
        "[PASS] Test 3 (§2.4 Ceiling/Deadline/Lock-out/Block-out): partial lock-out, full lock-out, deadline block-out, garbage push->deadline, and line-clear pull-down all verified!"
    );
}

/// Test 4: Refill edge cases on FastBoard + Stacker.
fn test_refill_edge_cases() {
    let mut rng = 42u64;
    let mut b = FastBoard::empty();
    b.rows = 3;
    b.garbage_rows = 3;
    for r in 0..3 {
        b.data[r] = EMPTY_ROW | (0x3FF & !(1u16 << r));
    }
    assert!(b.spawn_cheese_rows_jstris(50, 1, 1, &mut rng));
    assert_eq!(b.garbage_rows, 3, "G=3 after ds=1 must refill 0");

    b.garbage_rows = 2;
    b.rows = 2;
    assert!(b.spawn_cheese_rows_jstris(50, 1, 1, &mut rng));
    assert_eq!(b.garbage_rows, 3, "G=2 after ds=1 must refill 1 -> G=3");

    b.garbage_rows = 2;
    b.rows = 2;
    assert!(b.spawn_cheese_rows_jstris(50, 1, 0, &mut rng));
    assert_eq!(b.garbage_rows, 2, "normal line clear (ds=0) must refill 0");

    assert!(b.spawn_cheese_rows_jstris(50, 0, 0, &mut rng));
    assert_eq!(b.garbage_rows, 9, "no line clear (l=0) must refill up to 9");

    b.garbage_rows = 2;
    b.rows = 2;
    assert!(b.spawn_cheese_rows_jstris(2, 0, 0, &mut rng));
    assert_eq!(b.garbage_rows, 2, "endgame r==G must refill 0");

    assert!(b.spawn_cheese_rows_jstris(3, 1, 1, &mut rng));
    assert_eq!(b.garbage_rows, 3, "endgame r==G+1 with G<3 & ds>0 refills 1");

    let mut st = Stacker::new(Ruleset::jstris_180().into(), BSConfig::jstris_100l(Some(12345)));
    assert_eq!(st.garbage_rows(), 9);
    assert_eq!(st.garbage_spawned(), 9);
    let q_before: Vec<char> = st.next().to_vec();
    let cur_before = st.current_piece_type().unwrap();
    st.hold();
    assert_eq!(st.held(), Some(cur_before));
    assert_eq!(st.current_piece_type(), Some(q_before[0]));
    assert_eq!(&st.next()[..4], &q_before[1..5]);

    println!("[PASS] Test 4: All §2.1 refill edge cases (G=3, normal-clear 0, l=0->9, endgame, empty-hold) verified!");
}

/// Test 5: Jstris 180-spin kick tables on Ruleset & ShapeTable.
fn test_180_kicks() {
    let r180 = Ruleset::jstris_180();
    let r90 = Ruleset::guideline();
    let s180 = jstris_180();
    let s90 = srs();
    for typ in ['I', 'J', 'L', 'S', 'T', 'Z'] {
        assert_eq!(r180.kicks(typ, 0, 2).collect::<Vec<_>>(), vec![(0, 0), (1, 0)]);
        assert_eq!(r180.kicks(typ, 1, 3).collect::<Vec<_>>(), vec![(0, 0), (0, 1)]);
        assert_eq!(r180.kicks(typ, 2, 0).collect::<Vec<_>>(), vec![(0, 0), (-1, 0)]);
        assert_eq!(r180.kicks(typ, 3, 1).collect::<Vec<_>>(), vec![(0, 0), (0, -1)]);
        assert!(!r90.allow_180 && r180.allow_180);

        let c: blockfish::Color = typ.try_into().unwrap();
        let sh180 = s180.shape(c).unwrap();
        let sh90 = s90.shape(c).unwrap();
        use blockfish::Orientation::*;
        assert_eq!(sh180.kicks(R0, R2), &[(0, 0), (1, 0)]);
        assert_eq!(sh180.kicks(R1, R3), &[(0, 0), (0, 1)]);
        assert_eq!(sh180.kicks(R2, R0), &[(0, 0), (-1, 0)]);
        assert_eq!(sh180.kicks(R3, R1), &[(0, 0), (0, -1)]);
        assert!(sh90.kicks(R0, R2).is_empty());
    }
    assert_eq!(r180.kicks('O', 0, 2).collect::<Vec<_>>(), vec![(0, 0)]);
    println!("[PASS] Test 5: Jstris 180-spin kick tables verified in both block-stacker & blockfish ShapeTable!");
}

/// Test 6: §2.2 rounded hole kernel stationary distribution (N=1,000,000).
fn test_hole_kernel_stats() {
    let mut rng = 0xCAFEBABE12345678u64;
    let mut counts = [0u64; 10];
    let mut prev: Option<u16> = None;
    let mut adj_same = 0u64;
    let n = 1_000_000u64;
    for _ in 0..n {
        let h = FastBoard::sample_jstris_hole(prev, &mut rng);
        if Some(h) == prev {
            adj_same += 1;
        }
        counts[h as usize] += 1;
        prev = Some(h);
    }
    assert_eq!(adj_same, 0);
    let edge_pct = 100.0 * (counts[0] + counts[9]) as f64 / n as f64;
    assert!((edge_pct - 11.724).abs() < 0.25, "edge_pct={} far from 11.724%", edge_pct);
    println!(
        "[PASS] Test 6 (§2.2 JstrisRounded kernel, N=1,000,000): adj_same=0 | edge={:.3}% (theo 11.724%)",
        edge_pct
    );
}

/// Test 7: §2.3 first-bag rejection + independent RNGs (N=20,000 seeds).
fn test_first_bag_and_rng() {
    let rules = Rc::new(Ruleset::jstris_180());
    let mut jstris_sz = 0usize;
    let mut legacy_sz = 0usize;
    let mut unique_first_holes = HashSet::new();
    let n = 20_000u64;
    for seed in 1..=n {
        let st_j = Stacker::new(rules.clone(), BSConfig::jstris_100l(Some(seed)));
        let p0 = st_j.current_piece_type().unwrap();
        let p1 = st_j.next()[0];
        if (p0 == 'S' && p1 == 'Z') || (p0 == 'Z' && p1 == 'S') {
            jstris_sz += 1;
        }
        if seed <= 100 {
            // Check hole column of row 0
            let mut row0 = 0u16;
            for ((r, c), _) in st_j.matrix() {
                if r == 0 {
                    row0 |= 1 << c;
                }
            }
            unique_first_holes.insert((!row0 & 0x3FF).trailing_zeros());
        }
        let mut lcfg = BSConfig::default();
        lcfg.prng_seed = Some(seed);
        lcfg.garbage.total_lines = Some(100);
        let st_l = Stacker::new(Ruleset::guideline().into(), lcfg);
        let lp0 = st_l.current_piece_type().unwrap();
        let lp1 = st_l.next()[0];
        if (lp0 == 'S' && lp1 == 'Z') || (lp0 == 'Z' && lp1 == 'S') {
            legacy_sz += 1;
        }
    }
    assert_eq!(jstris_sz, 0);
    assert!(unique_first_holes.len() >= 8);
    println!(
        "[PASS] Test 7 (§2.3 First-Bag & Independent RNG, N=20,000): Jstris SZ/ZS = 0/20000 | Legacy = {}/20000 ({:.2}%)",
        legacy_sz,
        100.0 * legacy_sz as f64 / n as f64
    );
}

/// Test 8: Frozen BC-4 Legacy 168-piece PB replay 168/168 regression check.
fn test_legacy_pb_regression() {
    #[derive(Deserialize)]
    struct PbMove {
        inputs: Vec<String>,
        lines_cleared: usize,
        ds_cleared: usize,
    }
    #[derive(Deserialize)]
    struct PbRecord {
        seed: u64,
        pieces: usize,
    }
    #[derive(Deserialize)]
    struct PbReplay {
        record: PbRecord,
        moves: Vec<PbMove>,
    }
    let path = "benchmarks/bc4_m5005/seed_102015_pcs_168.replay.json";
    let f = File::open(path).expect("open frozen BC-4 PB replay");
    let rep: PbReplay = serde_json::from_reader(BufReader::new(f)).expect("parse PB replay");
    let mut cfg = BSConfig::default();
    cfg.prng_seed = Some(rep.record.seed);
    cfg.garbage.total_lines = Some(100);
    let mut st = Stacker::new(Ruleset::guideline().into(), cfg);
    let mut ds_tot = 0usize;
    for (idx, mv) in rep.moves.iter().enumerate() {
        let mut inps: Vec<Input> = mv
            .inputs
            .iter()
            .map(|s| match s.as_str() {
                "Left" => Input::Left,
                "Right" => Input::Right,
                "CW" => Input::CW,
                "CCW" => Input::CCW,
                "Rot180" => Input::Rot180,
                "SD" => Input::SD,
                "HD" => Input::HD,
                "Hold" => Input::Hold,
                other => panic!("unknown input {}", other),
            })
            .collect();
        assert_eq!(inps.pop(), Some(Input::HD));
        st.run(inps);
        let (l, ds) = st.hard_drop();
        assert_eq!((l, ds), (mv.lines_cleared, mv.ds_cleared), "PB step {} mismatch", idx + 1);
        ds_tot += ds;
    }
    assert_eq!(rep.moves.len(), rep.record.pieces);
    assert_eq!(ds_tot, 100);
    println!(
        "[PASS] Test 8 (Frozen BC-4 Legacy PB Replay): seed {} verified {}/{} exact (100L)!",
        rep.record.seed, rep.record.pieces, rep.record.pieces
    );
}

fn main() {
    println!("=== Complete Official Jstris vs DigKiwi Rule Verification Suite (§2 & §12 Step 1) ===\n");
    test_official_replays_e2e();
    test_jstris_ceiling_and_deadline();
    test_refill_edge_cases();
    test_180_kicks();
    test_hole_kernel_stats();
    test_first_bag_and_rng();
    test_legacy_pb_regression();
    println!("\n=== ALL 8 OFFICIAL JSTRIS & LEGACY REGRESSION VERIFICATION SUITES PASSED! ===");
}
