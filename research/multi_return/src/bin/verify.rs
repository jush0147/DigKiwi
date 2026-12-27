// Native replay of recorded 100L trajectories, histories with exchanged moves,
// and the continuation certificates. No relative shape enumerator.
#![allow(dead_code, unused_imports)]
include!("../../../visible_bridges/native.rs");
use serde::Deserialize;
use std::io::{self, BufRead};
#[derive(Deserialize)]
struct Example {
    tag: String,
    pieces: String,
    garbage: String,
    keys: Vec<String>,
}
fn main() {
    let r = Rc::new(Ruleset::jstris_180());
    for line in io::stdin().lock().lines() {
        let a: Example = serde_json::from_str(&line.unwrap()).unwrap();
        let pieces: Vec<_> = a.pieces.chars().collect();
        let holes: Vec<_> = a.garbage.bytes().map(|b| b - 48).collect();
        assert_eq!(holes.len(), 100);
        let mut s = make(&r, [0; 9], &holes[..9], None, pieces[0], &pieces[1..]);
        let mut d = 0;
        let mut trace = vec![];
        for (t, key) in a.keys.iter().enumerate() {
            let mut row = serde_json::json!([
                d,
                s.garbage_rows(),
                cap(&s),
                s.held(),
                s.current_piece_type(),
                s.next()[..5]
            ]);
            for k in key.strip_suffix('!').unwrap().chars() {
                assert!(step(&mut s, k), "{} {t} {key}", a.tag);
            }
            let p = s.current_piece_type().unwrap();
            let (_, _, x, rot, y) = s.current_piece().unwrap();
            let peak = r
                .coords(p, rot)
                .map(|(i, _)| y + (i as i16) - s.garbage_rows() as i16 + 1)
                .max()
                .unwrap();
            let (lines, dug) = s.hard_drop();
            assert!(
                dug <= 1 && !s.is_top_out() && peak <= 9,
                "{} {t} {x}",
                a.tag
            );
            d += dug;
            let g = s.garbage_rows();
            let refill = if lines == 0 {
                9 - g
            } else {
                usize::from(dug == 1 && g < 3)
            };
            for _ in 0..refill.min(100 - d - g) {
                s.push_garbage_line(holes[d + s.garbage_rows()] as u16);
            }
            s.reset_piece();
            assert!(!s.is_top_out() && s.deadline() == [' '; 10]);
            row.as_array_mut().unwrap().extend([
                serde_json::json!(p),
                serde_json::json!(lines),
                serde_json::json!(dug),
                serde_json::json!(peak),
            ]);
            trace.push(row);
        }
        let end = serde_json::json!([
            d,
            s.garbage_rows(),
            cap(&s),
            s.held(),
            s.current_piece_type(),
            s.next()[..5]
        ]);
        println!("{}", serde_json::json!([a.tag, trace, end]));
    }
}
