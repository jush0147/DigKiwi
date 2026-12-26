// Replay from an empty ordinary region at the beginning of 100L.
// Only the verifier holds the entire queue. Every decision below is a saved key string.
#![allow(dead_code, unused_imports)]
include!("../../visible_bridges/native.rs");
use serde::Deserialize;
use std::io::{self, BufRead};

#[derive(Deserialize)]
struct Case {
    keys: Vec<String>,
    pieces: String,
    garbage: String,
    tag: String,
    remaining: usize,
    tape: String,
    pile: [u16; 5],
    actual: Cap,
    carry: char,
}

fn ordinary(s: &Stacker) -> Vec<u16> {
    let mut b = vec![0u16; 20];
    for ((i, j), c) in s.matrix() {
        if c != 'G' {
            b[i as usize - s.garbage_rows()] |= 1 << j;
        }
    }
    while b.last() == Some(&0) {
        b.pop();
    }
    b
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
fn main() {
    let rules = Rc::new(Ruleset::jstris_180());
    let mut counts = BTreeMap::new();
    let mut actions = BTreeMap::new();
    for line in io::stdin().lock().lines() {
        let a: Case = serde_json::from_str(&line.unwrap()).unwrap();
        let mut holes: Vec<_> = a.garbage.bytes().map(|c| c - b'0').collect();
        let g = holes.len() - (100 - a.remaining);
        while holes.len() < 100 {
            holes.push((holes.last().unwrap() + 1) % 10);
        }
        let word: Vec<_> = a.pieces.chars().collect();
        let mut s = make(&rules, [0; 9], &holes[..9], None, word[0], &word[1..]);
        let mut d = 0;
        for key in &a.keys[..a.keys.len() - 1] {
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
        let group = a.tag.trim_end_matches(char::is_numeric).to_string();
        *counts.entry(group.clone()).or_insert(0usize) += 1;
        *actions.entry(group).or_insert(0usize) += a.keys.len();
    }
    println!("histories {counts:?} locks including trigger {actions:?}");
    assert_eq!(counts.values().sum::<usize>(), 1907);
}
