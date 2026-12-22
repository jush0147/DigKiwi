#![allow(dead_code, unused_imports)]
include!("../../native.rs");
use serde::Deserialize;
use std::io::{self, BufRead};
fn run(s: &mut Stacker, commands: &str) -> (usize, usize) {
    assert!(commands.ends_with('!'));
    for (j, c) in commands.trim_end_matches('!').chars().enumerate() {
        assert!(j == 0 || c != 'H');
        assert!(step(s, c), "{commands} {c} {s:?}");
    }
    let (all, d) = s.hard_drop();
    assert!(d <= 1 && !s.is_top_out() && s.deadline() == [' '; 10]);
    (all, d)
}
#[derive(Deserialize)]
struct Case {
    n: usize,
    pieces: String,
    holes: String,
    path: String,
}
fn examples(r: &Rc<Ruleset>) {
    let mut tally = [0; 3];
    for line in io::stdin().lock().lines() {
        let a: Case = serde_json::from_str(&line.unwrap()).unwrap();
        let pieces: Vec<_> = a.pieces.chars().collect();
        for bag in pieces.chunks(7) {
            assert_eq!(bag.iter().copied().collect::<BTreeSet<_>>().len(), 7);
        }
        assert!(!matches!(&a.pieces[..2], "SZ" | "ZS"));
        let mut holes: Vec<_> = a.holes.bytes().map(|v| v - 48).collect();
        assert!(holes.windows(2).all(|p| p[0] != p[1]));
        while holes.len() < 100 {
            holes.push((holes.last().unwrap() + 1) % 10);
        }
        let mut s = make(r, [0; 9], &holes[..9], None, pieces[0], &pieces[1..]);
        let mut d = 0;
        assert_eq!(a.n, 1);
        let (trigger, g, stop) = (7, 3, 10);
        let mut locks = 0;
        for word in a.path.split_inclusive('!') {
            locks += 1;
            let before = s.garbage_rows();
            let (lines, dug) = run(&mut s, word);
            d += dug;
            let target = if lines == 0 {
                9
            } else {
                s.garbage_rows().max(3)
            };
            while s.garbage_rows() < target {
                s.push_garbage_line(holes[d + s.garbage_rows()] as u16);
            }
            assert!(s.matrix().all(|((i, _), _)| i < 18));
            s.reset_piece();
            assert!(!s.is_top_out());
            if locks == trigger {
                assert_eq!((before, lines, s.garbage_rows()), (g, 0, 9));
            }
            if locks > trigger {
                assert_eq!(dug, 1);
            }
            if locks == stop {
                if a.n == 1 {
                    assert_eq!(d, 9);
                    let special = a.holes.ends_with('5');
                    let pair = if special {
                        (991, 192, 'S')
                    } else {
                        (32, 0, 'J')
                    };
                    assert_eq!(cap(&s), [pair.0, pair.1, 0, 0, 0, 0, 0, 0, 0]);
                    assert_eq!(s.held(), Some(pair.2));
                    assert_eq!(s.current_piece_type(), Some('I'));
                }
            }
        }
        assert_eq!(locks, stop + a.n);
        assert_eq!(d, a.holes.len());
        tally[a.n] += 1;
    }
    assert_eq!(tally, [0, 9, 0]);
    println!("replayed all {tally:?}");
}

fn main() {
    examples(&Rc::new(Ruleset::jstris_180()));
}
