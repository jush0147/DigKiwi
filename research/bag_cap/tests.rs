use super::*;

fn config(mode: Mode) -> Config {
    Config {
        mode,
        max_slack: 2,
        nodes: 2000,
        horizon: 14,
    }
}

// Public V2 Wide trace, NOT a local game. See case.py for the second implementation.
fn witness() -> Observation {
    Observation {
        current: 'T',
        hold: Some('O'),
        next: ['J', 'L', 'I', 'I', 'O'],
        locked: 114,
        remaining: 40,
        garbage_rows: 9,
        rows: [
            991, 895, 1007, 1015, 1007, 1019, 511, 991, 1022, 798, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
        ],
    }
}

#[test]
fn conditional_identity_is_strict() {
    let t = Tables::new();
    let o = witness();
    assert_eq!(o.bag_mask().unwrap(), 127 ^ 3);
    assert_eq!(Bound { target: 159 }.upper(&o), Ok(40));
    let mut c = config(Mode::Wild);
    c.nodes = 20000;
    for mode in [Mode::Source, Mode::Known, Mode::Wild] {
        assert_eq!(t.check(&o, 159, Config { mode, ..c }), Ok(ResultKind::Open));
    }
    assert_eq!(
        t.check(&o, 159, config(Mode::Bag)),
        Ok(ResultKind::StrongStop)
    );
    assert_eq!(
        t.check(&o, 159, config(Mode::Combo)),
        Ok(ResultKind::StrongStop)
    );
    assert_eq!(t.check(&o, 158, c), Ok(ResultKind::BaseStop));
    assert_eq!(t.check(&o, 0, c), Ok(ResultKind::BaseStop));
    assert_eq!(t.check(&o, u16::MAX, c), Ok(ResultKind::Open));
}

#[test]
fn fail_open_and_domain() {
    let t = Tables::new();
    let mut o = witness();
    for mode in [
        Mode::Source,
        Mode::Known,
        Mode::Wild,
        Mode::Bag,
        Mode::Fragments,
        Mode::Combo,
    ] {
        assert_eq!(
            t.check(
                &o,
                159,
                Config {
                    nodes: 0,
                    ..config(mode)
                }
            ),
            Ok(ResultKind::Limit)
        );
        assert_eq!(
            t.check(
                &o,
                159,
                Config {
                    horizon: 0,
                    ..config(mode)
                }
            ),
            Ok(ResultKind::Open)
        );
    }
    o.rows[1] = o.rows[0];
    assert!(t.check(&o, 159, config(Mode::Combo)).is_err());
    o = witness();
    o.next[4] = 'I';
    assert!(t.check(&o, 159, config(Mode::Combo)).is_err());
}

#[test]
fn all_masks_all_draws_including_partial_last_bag() {
    // Independent recurrence: max attainable non-O supply with b draws.
    let mut best = [0usize; 128];
    for b in 1..=140 {
        let mut next = [0usize; 128];
        for mask in 1..=127u8 {
            let total = non_o(&[], mask, b);
            for p in 0..7u8 {
                if mask & (1 << p) == 0 {
                    continue;
                }
                let tail = mask ^ (1 << p);
                let actual =
                    usize::from(p != O) + best[if tail == 0 { 127 } else { tail as usize }];
                let loss = usize::from(p == O && b < mask.count_ones() as usize);
                assert_eq!(total, actual + loss);
                next[mask as usize] = next[mask as usize].max(actual);
            }
            assert_eq!(total, next[mask as usize]);
        }
        best = next;
    }
}

#[test]
fn carry_matches_empty_and_filled_hold_for_every_small_word() {
    use std::collections::BTreeSet;
    fn legal(q: &[u8], h: Option<u8>, n: usize, word: u32, out: &mut BTreeSet<u32>) {
        if n == 0 {
            out.insert(word);
            return;
        }
        legal(&q[1..], h, n - 1, word * 4 + q[0] as u32, out);
        let (p, step) = if let Some(p) = h { (p, 1) } else { (q[1], 2) };
        legal(&q[step..], Some(q[0]), n - 1, word * 4 + p as u32, out);
    }
    fn pair(q: &[u8], carry: u8, word: u32, out: &mut BTreeSet<u32>) {
        if q.is_empty() {
            out.insert(word);
            return;
        }
        for (p, h) in [(carry, q[0]), (q[0], carry)] {
            pair(&q[1..], h, word * 4 + p as u32, out);
        }
    }
    for mut id in 0..3usize.pow(7) {
        let mut q = [0; 7];
        for p in &mut q {
            *p = (id % 3) as u8;
            id /= 3;
        }
        for n in 1..=6 {
            let mut expect = BTreeSet::new();
            pair(&q[1..=n], q[0], 0, &mut expect);
            for (start, held) in [(0, None), (1, Some(q[0]))] {
                let mut paths = BTreeSet::new();
                legal(&q[start..=n], held, n, 0, &mut paths);
                assert_eq!(paths, expect);
            }
        }
    }
}

#[test]
fn cap_sifts_simultaneously_and_forgets_top_rows() {
    let mut cap = Cap {
        rows: [0; K],
        len: K,
    };
    cap.rows[0] = 1022;
    cap.rows[1] = 1020;
    cap.rows[2] = 2;
    assert!(cap.put(&[2], 0).is_none());
    let b = cap.put(&[1, 3, 1], 0).unwrap();
    assert_eq!(b.len, K - 2);
    assert_eq!(b.rows[0], 3);
    // Unknown cells can support a piece crossing the upper projection boundary.
    assert!(b.prep(&[1, 1, 1, 1], b.len - 1, 1).is_some());
}

#[test]
fn every_horizontal_slice_order_is_represented() {
    let t = Tables::new();
    t.cuts.audit_all_orders(&t.preps);
}
