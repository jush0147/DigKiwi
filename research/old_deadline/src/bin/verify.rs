// Based on window_code for 100L prefixes and second_hole for target search.
// Replay from an empty ordinary region at the beginning of 100L.
// Only the verifier holds the entire queue. Every decision below is a saved key string.
#![allow(dead_code, unused_imports)]
include!("../../../visible_bridges/native.rs");
use serde::Deserialize;
use std::io::{self, BufRead};

#[derive(Deserialize)]
struct Case {
    keys: Vec<String>,
    pieces: String,
    garbage: String,
    tag: String,
    tail: String,
    path: Vec<(char, bool, String)>,
    status: String,
    remaining: usize,
    tape: String,
    pile: [u16; 5],
    actual: Cap,
    carry: char,
}

fn play(s: &mut Stacker, keys: &str, holes: &[u8], d: &mut usize) -> (char, usize, usize) {
    for k in keys.strip_suffix('!').unwrap().chars() {
        assert!(step(s, k));
    }
    let piece = s.current_piece_type().unwrap();
    let (lines, dug) = s.hard_drop();
    assert!(dug <= 1 && !s.is_top_out());
    *d += dug;
    let g = s.garbage_rows();
    let refill = if lines == 0 {
        9 - g
    } else {
        usize::from(dug > 0 && g < 3)
    };
    for _ in 0..refill.min(100 - *d - g) {
        s.push_garbage_line(holes[*d + s.garbage_rows()] as u16);
    }
    s.reset_piece();
    assert!(!s.is_top_out() && s.deadline() == [' '; 10]);
    (piece, lines, dug)
}
fn unpack(s: &str) -> Cap {
    let v = u128::from_str_radix(s, 16).unwrap();
    std::array::from_fn(|j| ((v >> (10 * j)) & 1023) as u16)
}
// Search actual Stacker transitions, without using relative Shape::moves.
fn find(r: &Rc<Ruleset>, mut s: Stacker, p: char, dig: bool, b: Cap) -> (Stacker, String, usize) {
    let mut path = String::new();
    if s.current_piece_type() != Some(p) {
        assert!(step(&mut s, 'H'));
        path.push('H');
        assert_eq!(s.current_piece_type(), Some(p));
    }
    let mut q = std::collections::VecDeque::from([(s, path)]);
    let mut seen = BTreeSet::new();
    let mut locks = BTreeSet::new();
    while let Some((s, path)) = q.pop_front() {
        let (_, y, x, d, ghost) = s.current_piece().unwrap();
        assert!(y < 50);
        if !seen.insert((y, x, d.rem_euclid(4))) {
            continue;
        }
        if locks.insert((ghost, x, d.rem_euclid(4)))
            && r.coords(p, d)
                .all(|(i, _)| ghost + (i as i16) < (s.garbage_rows() + 9) as i16)
        {
            let mut z = s.clone();
            let (lines, dug) = z.hard_drop();
            if dug == usize::from(dig) && cap(&z) == b {
                return (z, format!("{path}!"), lines);
            }
        }
        for c in "lr><2v".chars() {
            let mut z = s.clone();
            if step(&mut z, c) {
                q.push_back((z, format!("{path}{c}")))
            }
        }
    }
    panic!("target not found")
}
fn main() {
    let rules = Rc::new(Ruleset::jstris_180());

    for line in io::stdin().lock().lines() {
        let a: Case = serde_json::from_str(&line.unwrap()).unwrap();
        let mut holes: Vec<_> = a.garbage.bytes().map(|c| c - b'0').collect();
        let g = 5;
        while holes.len() < 100 {
            holes.push((holes.last().unwrap() + 1) % 10);
        }
        let word: Vec<_> = a.pieces.chars().collect();
        let mut s = make(&rules, [0; 9], &holes[..9], None, word[0], &word[1..]);
        let mut d = 0;
        let mut clock = (0, 0);
        for (i, key) in a.keys[..a.keys.len() - 1].iter().enumerate() {
            if s.garbage_rows() == 9 {
                clock = (i, d);
            }
            play(&mut s, key, &holes, &mut d);
        }
        assert_eq!((d, s.garbage_rows()), (100 - a.remaining, g), "{}", a.tag);
        assert_eq!(cap(&s)[..5], a.pile);
        assert!(cap(&s)[5..].iter().all(|x| *x == 0));
        let t: Vec<_> = a.tape.chars().collect();
        assert_eq!((s.held(), s.current_piece_type()), (Some(t[0]), Some(t[1])));
        assert_eq!(&s.next()[..5], &t[2..]);
        let (_, lines, dug) = play(&mut s, a.keys.last().unwrap(), &holes, &mut d);
        assert_eq!((lines, dug, s.garbage_rows()), (0, 0, 9));
        assert_eq!(cap(&s), a.actual);
        assert_eq!(s.held(), Some(a.carry));

        assert_eq!((a.keys.len() - clock.0, d - clock.1), (5, 4));
        assert_eq!(s.current_piece_type(), Some('L'));
        assert_eq!(s.next()[..5], ['T', 'Z', 'I', 'O', 'S']);
        let start = d;
        let mut history = vec![];
        let mut old = false;
        for (i, (p, dig, hex)) in a.path.iter().enumerate() {
            let after = unpack(hex);
            let (_, word, _) = find(&rules, s.clone(), *p, *dig, after);
            let (used, cleared, n) = play(&mut s, &word, &holes, &mut d);
            assert_eq!((used, n, cap(&s)), (*p, usize::from(*dig), after));
            if d - start == 5 && i < 6 {
                old = true;
            }
            history.push(serde_json::json!([p, word, cleared, n, s.held(), after]));
        }
        match a.status.as_str() {
            "C" => assert!(old && d - start == 5),
            "Y" => assert!(!old && d - start == 7 && history.len() == 9),
            "stop" => assert!(!old && history.len() == 3),
            _ => panic!(),
        }
        println!("{}", serde_json::json!([a.tag, a.tail, a.status, history]));
    }
}
