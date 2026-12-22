#![allow(dead_code, unused_imports)]
include!("../../../visible_bridges/native.rs");
use serde::Deserialize;
#[derive(Deserialize)]
struct Path {
    pieces: String,
    holes: Vec<u8>,
    commands: Vec<String>,
}
fn main() {
    let data: Path =
        serde_json::from_str(&std::fs::read_to_string("prefix.json").unwrap()).unwrap();
    let p = data.pieces.chars().collect::<Vec<_>>();
    let holes = data.holes;
    let r = Rc::new(Ruleset::jstris_180());
    let mut s = make(&r, [0; 9], &holes[..9], None, p[0], &p[1..]);
    let mut d = 0;
    for word in data.commands {
        for c in word.strip_suffix('!').unwrap().chars() {
            assert!(step(&mut s, c))
        }
        let (n, k) = s.hard_drop();
        d += k;
        assert!(!s.is_top_out());
        let goal = if n == 0 { 9 } else { 3 };
        while s.garbage_rows() < goal {
            s.push_garbage_line(holes[d + s.garbage_rows()] as u16)
        }
        s.reset_piece();
        assert!(!s.is_top_out() && s.deadline() == [' '; 10]);
    }
    assert_eq!(d, 81);
    assert_eq!(s.garbage_rows(), 5);
    assert_eq!(s.held(), Some('O'));
    assert_eq!(s.current_piece_type(), Some('I'));
    assert_eq!(cap(&s), [889, 769, 512, 0, 0, 0, 0, 0, 0]);
    assert_eq!(&p[150..], &['Z', 'S', 'J', 'L', 'S']);
    let mut mask = [0u16; 5];
    for ((i, j), c) in s.matrix() {
        if c == 'G' {
            mask[4 - i as usize] |= 1 << j;
        }
    }
    assert_eq!(mask, [895, 959, 1015, 1021, 767]);
    println!(
        "148 locks, dug {d}, remaining {}, top-down {:?}, pile {:?}, O I ZSJLS",
        100 - d,
        &holes[d..],
        cap(&s)
    );
}
