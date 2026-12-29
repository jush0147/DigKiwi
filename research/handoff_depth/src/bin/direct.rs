//! Full search on selected rows using Stacker directly, including failed cells.
#![allow(dead_code, unused_imports)]
include!("../../../visible_bridges/native.rs");
use std::io::{self, BufRead};

fn search(init: Stacker, holes: &[u8], goals: &[char]) -> Option<Vec<String>> {
    for swap in [false, true] {
        let mut s = init.clone();
        if swap && (!s.hold() || s.is_top_out()) {
            continue;
        }
        let mut q = vec![(s, String::from(if swap { "H" } else { "" }))];
        let mut seen = BTreeSet::new();
        let mut done = BTreeSet::new();
        let mut i = 0;
        while i < q.len() {
            let (s, k) = q[i].clone();
            i += 1;
            let (_, y, x, r, ghost) = s.current_piece().unwrap();
            if !seen.insert((x, y, r.rem_euclid(4))) {
                continue;
            }
            if done.insert((x, ghost, r.rem_euclid(4))) {
                let mut t = s.clone();
                let (lines, d) = t.hard_drop();
                let symbol = if d == 1 {
                    'D'
                } else if lines == 0 {
                    'Z'
                } else {
                    'C'
                };
                if symbol == goals[0] && !t.is_top_out() {
                    let g = t.garbage_rows();
                    let add = if lines == 0 {
                        9 - g
                    } else {
                        usize::from(d == 1 && g < 3)
                    };
                    for _ in 0..add {
                        t.push_garbage_line(holes[d + t.garbage_rows()] as u16)
                    }
                    t.reset_piece();
                    if !t.is_top_out() {
                        let mut path = vec![format!("{k}!")];
                        if goals.len() == 1 {
                            return Some(path);
                        }
                        if let Some(suffix) = search(t, &holes[d..], &goals[1..]) {
                            path.extend(suffix);
                            return Some(path);
                        }
                    }
                }
            }
            if k.len() == 39 {
                continue;
            }
            for a in "lr2<>v".chars() {
                let mut t = s.clone();
                if step(&mut t, a) {
                    q.push((t, format!("{k}{a}")))
                }
            }
        }
    }
    None
}
type Request = ((Vec<u16>, usize, char, char), char, u8, u8, String);
fn main() {
    let rules = Rc::new(Ruleset::jstris_180());
    for line in io::stdin().lock().lines() {
        let ((b, g, h, c), p, x, y, goal): Request = serde_json::from_str(&line.unwrap()).unwrap();
        let mut a = [0; 9];
        a.copy_from_slice(&b[..9]);
        assert!(b[9..].iter().all(|&x| x == 0));
        assert_ne!(x, y);
        let mut holes = vec![x, y];
        for i in 1..11 {
            holes.push((y + i) % 10)
        }
        let s = make(
            &rules,
            a,
            &holes[..g],
            Some(h),
            c,
            &[p, 'I', 'L', 'T', 'S', 'Z', 'J'],
        );
        let result = search(s, &holes, &goal.chars().collect::<Vec<_>>());
        println!("{}", serde_json::to_string(&result).unwrap())
    }
}
