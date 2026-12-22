#![allow(dead_code, unused_imports)]
include!("../../../visible_bridges/native.rs");
fn main() {
    let r = Rc::new(Ruleset::jstris_180());
    let mut s = make(
        &r,
        [883, 33, 0, 0, 0, 0, 0, 0, 0],
        &[7, 1, 4, 5],
        Some('L'),
        'S',
        &['I', 'J', 'Z', 'T', 'O', 'I'],
    );
    for (index, word) in ["l!", "Hrrr<!", "rrrr<r!", "ll<!", "<!", "H>!", "lll<l!"]
        .iter()
        .enumerate()
    {
        if index == 2 {
            assert_eq!(cap(&s)[0], 249);
            assert_eq!(s.held(), Some('I'));
            for p in ['I', 'J'] {
                let digs = native(&r, cap(&s), 1, s.garbage_rows(), p, true);
                println!("Available dig {p} {digs:?}");
                assert!(!digs.is_empty());
            }
        }
        for c in word.trim_end_matches('!').chars() {
            assert!(step(&mut s, c));
        }
        let p = s.current_piece_type().unwrap();
        let (clears, dug) = s.hard_drop();
        if index == 0 {
            for h in [0, 1, 2, 3, 4] {
                s.push_garbage_line(h)
            }
        }
        if index == 2 {
            s.push_garbage_line(5)
        }
        s.reset_piece();
        println!(
            "{word} {p} cleared={clears} dug={dug} G={} cap={:?}",
            s.garbage_rows(),
            cap(&s)
        );
    }
}
