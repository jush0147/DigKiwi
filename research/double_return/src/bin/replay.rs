#![allow(dead_code, unused_imports)]
include!("../../../visible_bridges/native.rs");
use serde::Deserialize;
use serde_json::json;
use std::io::{self, BufRead};
#[derive(Deserialize)]
struct Case {
    idx: usize,
    tape: String,
    pile: [u16; 5],
    holes: String,
    remaining: usize,
    carry: char,
    actual: Cap,
    x: u8,
    tail: String,
    flags: [u8; 2],
    path: Vec<(char, bool, String)>,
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
        let mut a: Case = serde_json::from_str(&line.unwrap()).unwrap();
        let t: Vec<_> = format!("{}{}", a.tape, a.tail).chars().collect();
        let mut holes: Vec<_> = a.holes.bytes().map(|v| v - 48).collect();
        let n = holes.len();
        assert_ne!(a.x, holes[n - 1]);
        holes.push(a.x);
        while holes.len() < 24 {
            holes.push((holes.last().unwrap() + 1) % 10)
        }
        let mut b = [0; 9];
        b[..5].copy_from_slice(&a.pile);
        let mut s = make(&rules, b, &holes[..n], Some(t[0]), t[1], &t[2..]);
        let mut d = 0;
        let mut flags = vec![];
        let mut history = vec![];
        let a_piece = if a.carry == t[0] { t[1] } else { t[0] };
        a.path.insert(0, (a_piece, false, "".into()));
        for (i, (p, dig, hex)) in a.path.iter().enumerate() {
            assert!(d <= n);
            assert_eq!(s.current_piece_type(), Some(t[1 + i]));
            let top = holes[d];
            let pre = cap(&s);
            let after = if i == 0 { a.actual } else { unpack(hex) };
            if !*dig
                && i > 0
                && ((a.idx == 76 && a.x == 2 && a.tail == "TZJ")
                    || (a.idx == 688 && a.x == 0 && a.tail == "LIJ"))
            {
                for swap in [false, true] {
                    let mut zz = s.clone();
                    if swap {
                        assert!(step(&mut zz, 'H'))
                    }
                    let typ = zz.current_piece_type().unwrap();
                    let ds = native(&rules, pre, top, zz.garbage_rows(), typ, true);
                    if let Some(plan) = ds.values().next() {
                        for c in plan.trim_end_matches('!').chars() {
                            assert!(step(&mut zz, c))
                        }
                        assert_eq!(zz.hard_drop().1, 1);
                        eprintln!(
                            "{} d={} piece={} count={} alternative={}{}",
                            a.idx,
                            d,
                            typ,
                            ds.len(),
                            if swap { "H" } else { "" },
                            plan
                        );
                    } else {
                        eprintln!("{} d={} piece={} count=0", a.idx, d, typ)
                    }
                }
            }
            let (z, word, lines) = find(&rules, s.clone(), *p, *dig, after);
            for c in word.trim_end_matches('!').chars() {
                assert!(step(&mut s, c))
            }
            assert_eq!(s.hard_drop(), (lines, usize::from(*dig)));
            assert_eq!(cap(&s), after);
            assert_eq!(s.held(), z.held());
            if i == 0 {
                assert_eq!(s.held(), Some(a.carry));
                assert_eq!(lines, 0)
            } else if !dig {
                flags.push(
                    (d + 1) as u8
                        | if lines == 0 { 8 } else { 0 }
                        | (((pre[0] >> top & 1) as u8) << 4)
                        | (((after[0] >> top & 1) as u8) << 5),
                )
            }
            d += usize::from(*dig);
            let goal = (if lines == 0 {
                9
            } else {
                s.garbage_rows().max(3)
            })
            .min(a.remaining - d);
            while s.garbage_rows() < goal {
                s.push_garbage_line(holes[d + s.garbage_rows()] as u16)
            }
            s.reset_piece();
            assert!(!s.is_top_out() && s.deadline() == [' '; 10]);
            assert_eq!(cap(&s), after);
            history.push(json!([
                p,
                word,
                top,
                lines,
                dig,
                s.garbage_rows(),
                s.held(),
                &after[..after.iter().rposition(|&x| x != 0).map_or(0, |i| i + 1)]
            ]));
        }
        flags.resize(2, 0);
        assert_eq!(flags, a.flags);
        assert_eq!(d, n + 1);
        println!("{}", json!([a.idx, a.x, a.tail, history]));
    }
}
