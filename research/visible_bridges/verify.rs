include!("native.rs");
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
        let (trigger, g, stop) = if a.n == 1 { (7, 3, 10) } else { (10, 5, 15) };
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
                    assert_eq!(cap(&s), [64, 0, 0, 0, 0, 0, 0, 0, 0]);
                    assert_eq!(s.held(), Some('I'));
                } else {
                    assert_eq!(d, 10);
                    assert_eq!(cap(&s), [0; 9]);
                    assert_eq!((s.held(), s.current_piece_type()), (Some('T'), Some('I')));
                }
            }
        }
        assert_eq!(locks, stop + a.n);
        assert_eq!(d, a.holes.len());
        tally[a.n] += 1;
    }
    assert_eq!(tally, [0, 9, 81]);
    println!("replayed all {tally:?}");
}

#[derive(Deserialize)]
struct Root {
    id: String,
    holes: String,
    pile: [u16; 5],
    tape: String,
    q: String,
}
type End = (String, Cap, char, BTreeMap<String, String>);
#[derive(Deserialize)]
struct Results {
    id: String,
    count: usize,
    plans: Vec<(String, Cap, char, Vec<End>)>,
}
fn ts(s: &str) -> Vec<u8> {
    s.bytes().map(|x| x - 48).collect()
}
// Cheap necessary checks using actual rules and no reachability approximation on survivors.
fn fits(r: &Ruleset, c: &Cap, h: u8, p: char) -> bool {
    for rot in 0..4 {
        let z: Vec<_> = r.coords(p, rot).collect();
        let &(bottom, col) = z.iter().min().unwrap();
        if z.iter().filter(|e| e.0 == bottom).count() != 1 {
            continue;
        }
        if z.iter().all(|&(y, x)| {
            let j = h as i16 + x as i16 - col as i16;
            (0..10).contains(&j) && (y == bottom || c[(y - bottom - 1) as usize] & (1 << j) == 0)
        }) {
            return true;
        }
    }
    false
}
fn archive(r: &Rc<Ruleset>) {
    let mut roots = 0;
    let mut starts = 0;
    let mut calls = 0;
    let mut old = 0;
    let mut outcomes = 0;
    for line in io::stdin().lock().lines() {
        let line = line.unwrap();
        let (l1, l2) = line.split_once('\t').unwrap();
        let a: Root = serde_json::from_str(l1).unwrap();
        let z: Results = serde_json::from_str(l2).unwrap();
        assert_eq!(a.id, z.id);
        let h = ts(&a.holes);
        let g = h.len();
        let mut base = [0; 9];
        base[..5].copy_from_slice(&a.pile);
        let t: Vec<char> = a.tape.chars().collect();
        let mut bits = BTreeSet::new();
        for j in 0..2 {
            for b in native(r, base, h[0], g, t[j], false).keys() {
                bits.insert((*b, t[1 - j]));
            }
        }
        assert_eq!(bits.len(), z.count);
        starts += bits.len();
        let mut left: BTreeMap<_, _> = z
            .plans
            .iter()
            .map(|(m, b, c, v)| ((*b, *c), (m, v)))
            .collect();
        assert_eq!(left.len(), z.plans.len());
        let mut cache = HashMap::new();
        let mut dig = |b: Cap, x: u8, n: usize, p: char| -> Vec<Cap> {
            cache
                .entry((b, x, n, p))
                .or_insert_with(|| {
                    if !fits(r, &b, x, p) {
                        return Vec::new();
                    }
                    calls += 1;
                    native(r, b, x, n, p, true).into_keys().collect()
                })
                .clone()
        };
        for start in bits {
            let mut q = BTreeSet::from([start]);
            for (j, &x) in h.iter().enumerate() {
                let mut next = BTreeSet::new();
                for (b, c) in q {
                    let a = [c, t[j + 2]];
                    for u in 0..2 {
                        for d in dig(b, x, 9 - j, a[u]) {
                            next.insert((d, a[1 - u]));
                        }
                    }
                }
                q = next;
            }
            if q.is_empty() {
                continue;
            }
            let (cmd, ends) = left.remove(&start).expect("missing first action");
            assert_eq!(q.len(), ends.len());
            let mut s = make(r, base, &h, Some(t[0]), t[1], &t[2..]);
            assert_eq!(run(&mut s, cmd), (0, 0));
            for j in g..9 {
                s.push_garbage_line((h[g - 1] + 1 + (j - g) as u8) as u16 % 10);
            }
            s.reset_piece();
            assert_eq!((cap(&s), s.held().unwrap()), start);
            for (path, b, c, keys) in ends {
                assert!(q.remove(&(*b, *c)));
                let mut game = s.clone();
                for w in path.split_inclusive('!') {
                    assert_eq!(run(&mut game, w).1, 1);
                }
                assert_eq!(
                    (game.garbage_rows(), cap(&game), game.held()),
                    (9 - g, *b, Some(*c))
                );
                old += 1;
                let draws = if g == 5 {
                    a.q.clone()
                } else {
                    t[g + 2].to_string()
                };
                let mut names = BTreeSet::new();
                for x in 0..10 {
                    if x == h[g - 1] {
                        continue;
                    }
                    for p in draws.chars().chain([*c]).collect::<BTreeSet<_>>() {
                        if dig(*b, x, 9 - g, p).is_empty() {
                            continue;
                        }
                        let name = format!("{x}{p}");
                        let mut last = make(r, *b, &pad(x, 9 - g), None, p, &['I'; 5]);
                        assert_eq!(run(&mut last, &keys[&name]).1, 1);
                        names.insert(name);
                        outcomes += 1;
                    }
                }
                assert_eq!(names, keys.keys().cloned().collect());
            }
        }
        assert!(left.is_empty());
        roots += 1;
    }
    println!("roots {roots} starts {starts} native_dig_queries {calls} old_routes {old} final_moves {outcomes}");
}
fn main() {
    let r = Rc::new(Ruleset::jstris_180());
    if std::env::args().nth(1).as_deref() == Some("examples") {
        examples(&r);
    } else {
        archive(&r);
    }
}
