// Additional self-check in a separate copy, never linked into a timed arm.
pub fn boundary_checks() {
    let fst = FastShapeTable::jstris_180();
    let mut gen = FastPlaceGen::new();
    let mut out = Vec::new();
    geo_begin();
    for g in 1..=9usize {
        for hole in 0..10 {
            for cap in [0u16, 0x2a1, 0x060, 0x3fb] {
                let mut a = FastBoard::empty();
                a.garbage_rows = g as u8;
                a.rows = (g + usize::from(cap != 0)) as u8;
                a.data[g] |= cap;
                let mut b = a;
                for j in 0..g {
                    a.data[g - 1 - j] = !(1 << ((hole + j) % 10));
                    b.data[g - 1 - j] = !(1 << ((hole + 9 * j) % 10));
                }
                assert!(surface_key(a).unwrap() == surface_key(b).unwrap());
                for p in 0..7 {
                    let c = Some(p);
                    let h = Some((p + 1) % 7);
                    for (board, x, y) in [
                        (&a, c, h),
                        (&b, h, c),
                        (&b, c, c),
                        (&a, c, None),
                        (&b, None, c),
                    ] {
                        gen.generate_for_state(&fst, board, x, y, &mut out);
                    }
                }
            }
        }
    }
    let mut invalid = FastBoard::empty();
    for (n, g, m) in [(0, 0, 0), (2, 2, 0x3fe), (1, 1, 0x3fc), (19, 1, 0x3fe)] {
        invalid.rows = n;
        invalid.garbage_rows = g;
        invalid.data[..n as usize].fill(EMPTY_ROW | m);
        assert!(surface_key(invalid).is_none());
        gen.generate_for_state(&fst, &invalid, Some(3), None, &mut out);
    }
    let v = geo_finish();
    assert_eq!(v["bypass"], 4);
    assert_eq!(v["checked"], 12604);
    assert!(v["hits"].as_u64().unwrap() > 10000);
    println!("{}", v);
}
