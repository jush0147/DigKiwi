include!("../visible_bridges/native.rs");
use serde::Deserialize;
use std::io::{self, BufRead};
#[derive(Deserialize)]
struct Root {
    id: String,
    holes: String,
    pile: [u16; 5],
    tape: String,
    q: String,
    remaining: usize,
    actual: Cap,
    carry: char,
}
#[derive(Deserialize)]
struct Cert {
    id: String,
    actual: String,
    hits: Vec<(String, String, i8, bool, char, char, u8, char, String)>,
}
fn main() {
    let rules = Rc::new(Ruleset::jstris_180());
    let mut roots = 0;
    let mut routes = 0;
    let mut checked = 0;
    let mut vol = 0;
    let mut num = 0;
    let mut stable = 0;
    let mut direct = HashMap::new();
    let mut new_heights = HashMap::new();
    for row in io::stdin().lock().lines() {
        let row = row.unwrap();
        let (l, r) = row.split_once('\t').unwrap();
        let a: Root = serde_json::from_str(l).unwrap();
        let z: Cert = serde_json::from_str(r).unwrap();
        assert_eq!(a.id, z.id);
        let mut b = [0; 9];
        b[..5].copy_from_slice(&a.pile);
        roots += 1;
        let n = a.holes.len();
        let t: Vec<_> = a.tape.chars().collect();
        for (act, reply, j, forced, kind, q, x, tail, path) in z.hits {
            let mut holes = a.holes.bytes().map(|c| c - 48).collect::<Vec<_>>();
            assert_ne!(x, *holes.last().unwrap());
            holes.push(x);
            while holes.len() < 24 {
                holes.push((holes.last().unwrap() + 1) % 10)
            }
            let mut seq = t.clone();
            if q != '-' {
                assert!(a.q.contains(q));
                seq.push(q)
            }
            if tail != '-' {
                assert!(n == 5 && j >= 0 && q != '-');
                assert!(a.q.len() == 1 || (tail != q && a.q.contains(tail)));
                seq.push(tail);
            }
            assert_eq!(seq.len(), (n + 3 + usize::from(j >= 0)).max(7));
            let mut s = make(&rules, b, &holes[..n], Some(t[0]), t[1], &seq[2..]);
            let mut d = 0;
            let mut steps = 0;
            assert_eq!(path.split_inclusive('!').next(), Some(reply.as_str()));
            let mut compare_height = false;
            for (i, word) in std::iter::once(act.as_str())
                .chain(path.split_inclusive('!'))
                .enumerate()
            {
                assert!(word.ends_with('!'));
                steps += 1;
                assert_eq!(s.current_piece_type(), Some(seq[i + 1]));
                let prep = j >= 0 && i == 1 + j as usize;
                if prep {
                    assert_eq!(d, j as usize);
                    let possible = [s.held().unwrap(), s.current_piece_type().unwrap()]
                        .into_iter()
                        .any(|p| {
                            let key = (cap(&s), holes[d], s.garbage_rows(), p);
                            *direct.entry(key).or_insert_with(|| {
                                !native(&rules, key.0, key.1, key.2, p, true).is_empty()
                            })
                        });
                    assert_eq!(possible, !forced);
                    checked += 1;
                    compare_height = kind == 'Z' && d > 0 && d < n && a.remaining >= 9 + d;
                    if compare_height {
                        num += 1;
                        vol += usize::from(possible)
                    }
                }
                if compare_height && !prep {
                    // Same board with no second rise, measured in garbage-relative coordinates.
                    let h = holes[d];
                    for p in [s.held().unwrap(), s.current_piece_type().unwrap()] {
                        let key = (cap(&s), h, s.garbage_rows(), 9 - d, p);
                        if let std::collections::hash_map::Entry::Vacant(e) = new_heights.entry(key)
                        {
                            let real = native(&rules, key.0, h, key.2, p, true)
                                .into_keys()
                                .collect::<BTreeSet<_>>();
                            let low = native(&rules, key.0, h, key.3, p, true)
                                .into_keys()
                                .collect::<BTreeSet<_>>();
                            if real == low {
                                stable += 1
                            }
                            e.insert(());
                        }
                    }
                }
                for (idx, c) in word.trim_end_matches('!').chars().enumerate() {
                    assert!(c != 'H' || idx == 0);
                    assert!(step(&mut s, c))
                }
                let (p, _, _, dir, y) = s.current_piece().unwrap();
                assert!(rules
                    .coords(p, dir)
                    .all(|(i, _)| y + (i as i16) < (s.garbage_rows() + 9) as i16));
                let (lines, dug) = s.hard_drop();
                assert_eq!(dug, usize::from(i > 0 && !prep));
                if i == 0 {
                    assert_eq!(lines, 0);
                    if act == z.actual {
                        assert_eq!((cap(&s), s.held()), (a.actual, Some(a.carry)))
                    }
                }
                if prep {
                    assert_eq!(if lines == 0 { 'Z' } else { 'C' }, kind)
                }
                d += dug;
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
            }
            assert_eq!((d, steps), (n + 1, n + 2 + usize::from(j >= 0)));
            routes += 1;
        }
    }
    println!("roots {roots} witnesses {routes} prep_checks {checked} dig_queries {} inner_returns {num} voluntary {vol} height_pairs {} same {stable}",direct.len(),new_heights.len());
}
