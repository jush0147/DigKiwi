#![allow(dead_code, unused_imports)]
include!("../../../visible_bridges/native.rs");
use serde::Deserialize;
use std::io::{self, BufRead};
#[derive(Deserialize)]
struct Path {
    id: String,
    pieces: String,
    holes: Vec<u8>,
    commands: Vec<String>,
}
fn main() {
    for row in io::stdin().lock().lines() {
        let u: Path = serde_json::from_str(&row.unwrap()).unwrap();
        let p = u.pieces.chars().collect::<Vec<_>>();
        let r = Rc::new(Ruleset::jstris_180());
        let mut s = make(&r, [0; 9], &u.holes[..9], None, p[0], &p[1..]);
        let mut dug = 0;
        let mut spawned = 9;
        assert_eq!(u.commands.len(), 98);
        for word in &u.commands {
            for c in word.strip_suffix('!').unwrap().chars() {
                assert!(step(&mut s, c))
            }
            let (n, k) = s.hard_drop();
            dug += k;
            assert!(!s.is_top_out());
            let goal = if n == 0 { 9 } else { 3 };
            while s.garbage_rows() < goal {
                assert_eq!(spawned, dug + s.garbage_rows());
                s.push_garbage_line(u.holes[spawned] as u16);
                spawned += 1;
            }
            s.reset_piece();
            assert!(!s.is_top_out() && s.deadline() == [' '; 10]);
        }
        assert_eq!((dug, spawned, s.garbage_rows()), (51, 56, 5));
        assert_eq!(s.held(), Some(p[98]));
        assert_eq!(s.current_piece_type(), Some(p[99]));
        assert_eq!(cap(&s), [8, 0, 0, 0, 0, 0, 0, 0, 0]);
        let mut mask = [0u16; 5];
        for ((i, j), c) in s.matrix() {
            if c == 'G' {
                mask[4 - i as usize] |= 1 << j;
            }
        }
        for i in 0..5 {
            assert_eq!(mask[i], 1023 ^ (1 << u.holes[51 + i]))
        }
        println!("{} 98 locks, dug {dug}, remaining 49, holes {:?}, ordinary [8], hold {}, current {}, preview {:?}",u.id,&u.holes[51..],p[98],p[99],&p[100..]);
    }
}
