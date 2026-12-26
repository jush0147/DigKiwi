// Replay from an empty ordinary region at the beginning of 100L.
// Only the verifier holds the entire queue. Every decision below is a saved key string.
#![allow(dead_code, unused_imports)]
include!("../../visible_bridges/native.rs");
use serde::Deserialize;
use std::io::{self, BufRead};

#[derive(Deserialize)]
struct Origin {
    holes: String,
    pieces: String,
    actions: Vec<String>,
}
type Move = (char, String, u8, usize, bool, usize, char, Vec<u16>);
type Route = (usize, char, usize, usize, String, Vec<Move>);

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
fn verify(o: &Origin, routes: &[Route], nold: usize) {
    let four = nold == 4;
    let prefix = if four { 55 } else { 62 };
    let digs = if four { 29 } else { 33 };
    let bag = prefix + 1;
    let oid = if four { 116178 } else { 81024 };
    let rules = Rc::new(Ruleset::jstris_180());
    let mut holes: Vec<u8> = o.holes.bytes().map(|v| v - b'0').collect();
    while holes.len() < 100 {
        holes.push((holes.last().unwrap() + 1) % 10);
    }
    assert!(holes
        .windows(2)
        .all(|x| x[0] != x[1] && x[0] < 10 && x[1] < 10));
    assert_eq!(o.actions.len(), prefix);
    let mut seen = BTreeSet::new();
    let mut keys = BTreeMap::new();
    let mut locks = 0;
    for (id, k, x, y, w, route) in routes.iter().filter(|r| r.0 == oid).cloned() {
        assert_eq!((id, x, y), (oid, if four { 6 } else { 7 }, 1));
        assert_eq!(w.len(), nold - 1);
        assert!(
            w.starts_with(if four { 'S' } else { 'O' })
                && (k == 'D' || k == 'P' && !w.starts_with(if four { "SO" } else { "OOS" }))
        );
        assert!(seen.insert((k, w.clone())));
        let mut word = o.pieces.clone() + &w[1..];
        for p in "IJLOSTZ".chars() {
            if !w[1..].contains(p) {
                word.push(p);
            }
        }
        word.push_str("IJLOSTZ");
        let queue: Vec<_> = word.chars().collect();
        assert!(!word.starts_with("ZS") && !word.starts_with("SZ"));
        assert_eq!(word.len(), bag + 21);
        for bag in queue.chunks(7) {
            let mut t = bag.to_vec();
            t.sort_unstable();
            assert_eq!(t.iter().collect::<String>(), "IJLOSTZ");
        }
        let mut s = make(&rules, [0; 9], &holes[..9], None, queue[0], &queue[1..]);
        let mut d = 0;
        for key in &o.actions {
            play(&mut s, key, &holes, &mut d);
        }
        assert_eq!(
            (d, s.garbage_rows(), ordinary(&s)),
            (
                digs,
                nold,
                if four {
                    vec![903, 901]
                } else {
                    vec![1019, 745]
                }
            )
        );
        assert_eq!(
            (s.held(), s.current_piece_type()),
            if four {
                (Some('O'), Some('O'))
            } else {
                (Some('I'), Some('Z'))
            }
        );
        assert_eq!(
            s.next()[..5],
            if four {
                ['T', 'Z', 'L', 'J', 'I']
            } else {
                ['J', 'L', 'S', 'I', 'T']
            }
        );
        let mut prep = 0;
        for (i, (p, key, h, l, dug, g, held, v)) in route.iter().enumerate() {
            assert_eq!(*h, holes[d]);
            assert_eq!(s.current_piece_type(), Some(queue[bag + i]));
            assert_eq!(s.next()[..5], queue[bag + 1 + i..bag + 6 + i]);
            // Check a stronger restriction than Next-5. Same first g−2 responses.
            let info = if i == 0 {
                ('-', i, "")
            } else if i <= nold - 2 {
                (k, i, "")
            } else {
                (k, i, w.as_str())
            };
            let obs = (info.0, info.1, info.2.to_string());
            assert_eq!(keys.entry(obs).or_insert_with(|| key.clone()), key);
            let result = play(&mut s, key, &holes, &mut d);
            assert_eq!(result, (*p, *l, usize::from(*dug)));
            assert_eq!(
                (s.garbage_rows(), s.held(), ordinary(&s)),
                (*g, Some(*held), v.clone())
            );
            if i == 0 {
                assert_eq!((d, *l, *g), (digs, 0, 9));
                assert_eq!(
                    *v,
                    if four {
                        vec![999, 997]
                    } else {
                        vec![1019, 1001, 768, 512]
                    }
                );
            } else {
                if i == 1 {
                    assert_eq!(*dug, k == 'D');
                }
                if !dug {
                    prep += 1;
                    assert!(prep <= 2);
                }
            }
        }
        assert_eq!((d, route.len()), {
            let steps = nold + if k == 'D' { 1 } else { 2 };
            (digs + steps, steps + 3)
        });
        locks += o.actions.len() + route.len();
    }
    let n = seen.iter().filter(|x| x.0 == 'D').count();
    assert_eq!((n, seen.len()), if four { (42, 78) } else { (210, 415) });
    println!("prefix {prefix} locks, {digs} digs, {nold} garbage rows");
    println!(
        "from 100L start: D {} P {} total locks {} (shared prefixes repeated)",
        n,
        seen.len() - n,
        locks
    );
}
fn check_six() {
    let rules = Rc::new(Ruleset::jstris_180());
    let mut n = 0;
    for line in std::fs::read_to_string("target/six").unwrap().lines() {
        let path: Vec<(Vec<u16>, char, Vec<u16>, u8, bool)> = serde_json::from_str(line).unwrap();
        let mut g = 9;
        let mut blocked = false;
        for (i, (b, p, z, h, dig)) in path.into_iter().enumerate() {
            let mut cap0 = [0; 9];
            cap0[..b.len()].copy_from_slice(&b);
            let mut goal = [0; 9];
            goal[..z.len()].copy_from_slice(&z);
            // All last five moves are digs, so this tests precisely the relevant moves.
            if dig {
                let ends = native(&rules, cap0, h, g, p, true);
                if !ends.contains_key(&goal) {
                    println!("route {n} unreachable dig at response {} height {g} {p} hole {h} from {b:?} to {z:?} legal outcomes {}",i+1,ends.len());
                    blocked = true;
                    break;
                }
                g -= 1;
            } else if z.iter().map(|v| v.count_ones()).sum::<u32>()
                > b.iter().map(|v| v.count_ones()).sum()
            {
                g = 9;
            }
        }
        assert!(blocked);
        n += 1;
    }
    assert_eq!(n, 6);
}
fn main() {
    let origins: Vec<Origin> =
        serde_json::from_str(&std::fs::read_to_string("origin.json").unwrap()).unwrap();
    let routes: Vec<Route> = io::stdin()
        .lock()
        .lines()
        .map(|l| serde_json::from_str(&l.unwrap()).unwrap())
        .collect();
    assert_eq!(routes.len(), 493);
    for (i, o) in origins.iter().enumerate() {
        verify(o, &routes, 4 + i);
    }
    check_six();
}
