#![allow(dead_code, unused_imports)]
include!("../../../visible_bridges/native.rs");
use serde_json::Value;
fn sky(s: &Stacker) -> Vec<u16> {
    let mut b = vec![0; 20];
    for ((i, j), c) in s.matrix() {
        if c != 'G' {
            b[i as usize - s.garbage_rows()] |= 1 << j
        }
    }
    while b.last() == Some(&0) {
        b.pop();
    }
    b
}
fn start(r: &Rc<Ruleset>, b: &[u16], cards: &[char]) -> Stacker {
    let cells = b
        .iter()
        .enumerate()
        .flat_map(|(i, &v)| {
            (0..10)
                .filter(move |j| v >> j & 1 != 0)
                .map(move |j| ((9 + i as u16, j), 'X'))
        })
        .chain((0..9).flat_map(|i| (0..10).filter(move |&j| j != i).map(move |j| ((i, j), 'G'))))
        .collect::<Vec<_>>();
    Stacker::from_jstris_state(r.clone(), &cells, &[], cards[0], None, &cards[1..])
}
fn all(s: &Stacker) -> (usize, Vec<String>) {
    locks(s, true)
}
fn locks(s: &Stacker, dig: bool) -> (usize, Vec<String>) {
    let mut seen = BTreeSet::new();
    let mut hits = BTreeMap::new();
    let mut q = std::collections::VecDeque::from([(s.clone(), String::new())]);
    while let Some((u, w)) = q.pop_front() {
        let (_, y, x, rot, _) = u.current_piece().unwrap();
        if !seen.insert((y, x, rot.rem_euclid(4))) {
            continue;
        }
        let mut target = u.clone();
        let (lines, dug) = target.hard_drop();
        if !dig {
            assert_eq!(lines, 0);
        }
        if (dug == 1) == dig && !target.is_top_out() {
            hits.entry(sky(&target)).or_insert_with(|| format!("{w}!"));
        }
        for key in "lr><2v".chars() {
            let mut v = u.clone();
            if step(&mut v, key) {
                q.push_back((v, format!("{w}{key}")))
            }
        }
    }
    (seen.len(), hits.into_values().collect())
}
fn decode(cmd: &Value) -> String {
    cmd.as_array()
        .unwrap()
        .iter()
        .map(|s| match s.as_str().unwrap() {
            "Left" => 'l',
            "Right" => 'r',
            "SD" => 'v',
            "HD" => '!',
            "CW" => '>',
            "CCW" => '<',
            "Rot180" => '2',
            _ => panic!(),
        })
        .collect()
}
fn play(s: &mut Stacker, w: &str) -> (usize, usize) {
    for c in w.strip_suffix('!').unwrap().chars() {
        assert!(step(s, c))
    }
    let (l, d) = s.hard_drop();
    assert!(!s.is_top_out());
    s.reset_piece();
    (l as usize, d as usize)
}
fn main() {
    let f: Vec<[Value; 2]> = serde_json::from_reader(std::io::stdin()).unwrap();
    let r = Rc::new(Ruleset::jstris_180());
    for pair in f {
        let mut prev = vec![];
        for (i, obj) in pair.iter().enumerate() {
            let k = obj["k"].as_u64().unwrap() as usize;
            let q: Vec<_> = obj["q"].as_str().unwrap().chars().collect();
            let mut s = start(&r, &[], &q);
            let mut old = vec![];
            let mut keys = vec![];
            for t in obj["steps"].as_array().unwrap() {
                old = sky(&s);
                assert_eq!(t["piece"], s.current_piece_type().unwrap().to_string());
                let w = decode(&t["keys"]);
                assert_eq!(play(&mut s, &w), (0, 0));
                keys.push(w);
                assert_eq!(t["cap"], serde_json::json!(sky(&s)));
            }
            assert_eq!(s.current_piece_type(), Some('Z'));
            assert_eq!(s.held(), None);
            let rows: Vec<u16> = serde_json::from_value(obj["o"]["rows"].clone()).unwrap();
            let b = sky(&s);
            assert_eq!(&rows[9..9 + b.len()], b);
            if i == 0 {
                prev = b.clone()
            } else {
                assert_eq!(prev[..k], b[..k]);
                assert_ne!(prev[k], b[k]);
            }
            let z = all(&s);
            let mut h = s.clone();
            assert!(h.hold());
            let alt = all(&h);
            assert_eq!(z.1.is_empty(), i == 0);
            assert!(alt.1.is_empty());
            let w = decode(&obj["keys"]);
            assert_eq!(play(&mut s, &w).1, i);
            let mut sites = vec![];
            for (y, &v) in b.iter().enumerate() {
                for x in 0..10 {
                    if v >> x & 1 != 0 && old.get(y).copied().unwrap_or(0) >> x & 1 == 0 {
                        sites.push((y, x));
                    }
                }
            }
            assert_eq!(sites.len(), 4);
            let mut zs = 0u16;
            let mut either = 0u16;
            for m in 0..16 {
                let mut board = old.clone();
                board.resize(b.len(), 0);
                for (j, &(y, x)) in sites.iter().enumerate() {
                    if m >> j & 1 != 0 {
                        board[y] |= 1 << x
                    }
                }
                let mut u = start(&r, &board, &q[keys.len()..]);
                if !all(&u).1.is_empty() {
                    zs |= 1 << m;
                }
                assert!(u.hold());
                if !all(&u).1.is_empty() {
                    either |= 1 << m;
                }
            }
            let mut j = start(&r, &old, &q[keys.len() - 1..]);
            let no_j = all(&j);
            assert!(j.hold());
            let no_z = all(&j);
            assert_eq!(zs, if i == 0 { 0 } else { 0xf0f0 });
            assert_eq!(either, 0);
            let extended = if i == 1 {
                test_help(&r, k, &q, &keys, &old)
            } else {
                Value::Null
            };
            println!(
                "{}",
                serde_json::json!([k, i, z, alt, sites, zs, either, no_j, no_z, extended])
            );
        }
    }
}
// Bring the piece following Z to the front of bag 1 and store it in Hold.
// At the J decision all potential digging pieces are J, Z, or the saved piece.
fn test_help(r: &Rc<Ruleset>, k: usize, q: &[char], keys: &[String], b: &[u16]) -> Value {
    let mut cards = q.to_vec();
    let i = keys.len() + 1;
    assert!(i < 7);
    let held = cards.remove(i);
    cards.insert(0, held);
    assert_eq!(cards[..7].iter().copied().collect::<BTreeSet<_>>().len(), 7);
    let mut s = start(r, &[], &cards);
    assert!(s.hold());
    for w in &keys[..keys.len() - 1] {
        assert_eq!(play(&mut s, w), (0, 0))
    }
    assert_eq!(sky(&s), b);
    assert_eq!(s.held(), Some(held));
    assert_eq!(s.current_piece_type(), Some('J'));
    assert_eq!(s.next()[0], 'Z');
    let mut options = vec![];
    let mut total = 0;
    for h in [false, true] {
        let mut a = s.clone();
        if h {
            assert!(a.hold())
        }
        let p = a.current_piece_type().unwrap();
        assert!(all(&a).1.is_empty());
        let (_, pre) = locks(&a, false);
        let mut good = vec![];
        for key in &pre {
            let mut u = a.clone();
            assert_eq!(play(&mut u, key), (0, 0));
            if u.is_top_out() {
                continue;
            }
            assert_eq!(u.current_piece_type(), Some('Z'));
            let after = sky(&u);
            for swap in [false, true] {
                let mut v = u.clone();
                if swap && !v.hold() {
                    continue;
                }
                let piece = v.current_piece_type().unwrap();
                for finish in all(&v).1 {
                    let mut replay = v.clone();
                    let (lines, dug) = play(&mut replay, &finish);
                    assert_eq!((lines, dug), (1, 1));
                    let bit = after.get(k).copied().unwrap_or(0) & 128 != 0;
                    good.push(serde_json::json!([key, after, piece, finish, bit]));
                    total += 1;
                }
            }
        }
        options.push(serde_json::json!([p, pre.len(), good]));
    }
    assert!(total > 0);
    serde_json::json!([cards.iter().collect::<String>(), options])
}
