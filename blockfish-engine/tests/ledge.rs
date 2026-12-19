#![cfg(feature = "ledge-audit")]
use blockfish::ai::{
    fast::{FastBoard, FastPlaceGen, FastShapeTable},
    LandingAudit,
};

// Compare the moving piece with the full generator, retaining only the
// normalized endpoints that the historical six-row beam can represent.
fn compare(cap: u64, x: usize, p: u8) -> [u64; 4] {
    let fst = FastShapeTable::jstris_180();
    let audit = LandingAudit::new(&fst);
    let mut board = FastBoard::empty();
    board.rows = 1;
    board.garbage_rows = 1;
    board.data[0] = 1023 ^ (1 << x);
    for i in 0..6 {
        board.data[1 + i] = ((cap >> (10 * i)) & 1023) as u16;
        if board.data[1 + i] != 0 {
            board.rows = (2 + i) as u8;
        }
    }
    let mut moves = vec![];
    FastPlaceGen::new().generate_for_state(&fst, &board, Some(p), None, &mut moves);
    let mut exact = [0u64; 4];
    for m in moves {
        let o = &fst.shapes[p as usize].orients[m.tf.2 as usize];
        if m.norm_i < 6 && m.norm_i + i16::from(o.mat_rows) <= 7 {
            exact[o.local_mat_idx as usize] |= 1u64 << (m.norm_i * 10 + m.norm_j);
        }
    }
    let [v2, ledge] = audit.compare(p as usize, cap, 1 << x);
    assert_eq!(ledge, exact);
    for i in 0..4 {
        assert_eq!(v2[i] & !exact[i], 0);
    }
    std::array::from_fn(|i| exact[i] & !v2[i])
}

#[test]
fn recovers_a_legal_endpoint_after_leaving_the_window() {
    // Neon new_fn_witnesses[0], L.
    assert_ne!(compare(0x1aa0b5b27883f4f, 2, 6), [0; 4]);
}

#[test]
fn an_earlier_high_i_kick_still_has_priority() {
    compare(0x089028f463d, 5, 0);
}

#[test]
fn clean_floor_and_ragged_overhangs_match_full_motion() {
    for cap in [0, 0x2aa155, 0x7f000801f00801, 0x2aa1552aa1552aa] {
        for x in 0..10 {
            for p in 0..7 {
                compare(cap, x, p);
            }
        }
    }
}
