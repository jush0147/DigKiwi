// No import of the inspected solver or its reachability tables.
#![allow(dead_code, unused_imports)]
include!("../../visible_bridges/native.rs");
use std::io::{self, BufRead};

const TYPES: &str = "IOTSZJL";
fn label(r: &Ruleset, s: &Stacker) -> String {
    let (p, _, x, rot, y) = s.current_piece().unwrap();
    let a = r.coords(p, rot).map(|(_, j)| x + j as i16).min().unwrap();
    let b = r.coords(p, rot).map(|(i, _)| y + i as i16).min().unwrap() - s.garbage_rows() as i16;
    let k = match p {
        'O' => 1,
        'I' | 'S' | 'Z' => 2,
        _ => 4,
    };
    format!(
        "{}/{}/{}/{}",
        TYPES.find(p).unwrap(),
        rot.rem_euclid(k),
        a,
        b
    )
}

type Wins = BTreeMap<String, (String, usize)>;
struct Search {
    rules: Rc<Ruleset>,
    holes: Vec<u8>,
    first: String,
    wins: Wins,
    calls: usize,
}
impl Search {
    fn go(&mut self, s: Stacker, d: usize, keys: &mut Vec<String>, pre: &str, shown: bool) {
        if d == 5 {
            assert!(shown && keys.len() <= 6);
            let z = self
                .wins
                .entry(pre.to_owned())
                .or_insert((keys.join(" "), 0));
            z.1 += 1;
            return;
        }
        assert!(d <= 4 && keys.len() <= d + 1);
        let used = keys.len() > d;
        assert_eq!(shown, d + s.garbage_rows() > 4);
        self.calls += 1;
        for swap in [false, true] {
            let mut start = s.clone();
            if swap && (s.held() == s.current_piece_type() || !start.hold()) {
                continue;
            }
            if start.is_top_out() {
                continue;
            }
            let init = if swap { "H" } else { "" };
            let mut q = vec![(start, init.to_owned())];
            let mut i = 0;
            let mut visited = BTreeSet::new();
            let mut landed = BTreeSet::new();
            while i < q.len() {
                let (u, path) = q[i].clone();
                i += 1;
                let (_, y, x, rot, _) = u.current_piece().unwrap();
                if !visited.insert((y, x, rot.rem_euclid(4))) {
                    continue;
                }
                if path.len() + 1 < 40 {
                    for k in "lr><2v".chars() {
                        let mut v = u.clone();
                        if step(&mut v, k) {
                            q.push((v, format!("{path}{k}")))
                        }
                    }
                }
                let tag = label(&self.rules, &u);
                if !landed.insert(tag.clone()) || (keys.is_empty() && tag != self.first) {
                    continue;
                }
                let mut v = u;
                let (lines, dug) = v.hard_drop();
                assert!(dug <= 1);
                if (used && dug == 0) || v.is_top_out() {
                    continue;
                }
                let total = d + dug;
                let g = if lines == 0 {
                    9
                } else {
                    v.garbage_rows().max(3)
                };
                while v.garbage_rows() < g {
                    v.push_garbage_line(self.holes[total + v.garbage_rows()] as u16);
                }
                v.reset_piece();
                if v.is_top_out() || v.deadline() != [' '; 10] {
                    continue;
                }
                let next = if shown {
                    pre.to_owned()
                } else if pre.is_empty() {
                    tag
                } else {
                    format!("{pre} {tag}")
                };
                keys.push(format!("{path}!"));
                self.go(v, total, keys, &next, total + g > 4);
                keys.pop();
            }
        }
    }
}
type Row = (usize, Vec<u16>, String, String, char, String, String);
fn main() {
    let rules = Rc::new(Ruleset::jstris_180());
    for line in io::stdin().lock().lines() {
        let (i, b, h, q, hold, first, bag): Row = serde_json::from_str(&line.unwrap()).unwrap();
        let mut pile = [0; 9];
        pile[..b.len()].copy_from_slice(&b);
        let mut tape: Vec<_> = q.chars().collect();
        assert_eq!((h.len(), tape.len()), (4, 6));
        // Unused tail for the preview after lock 1. No source beyond #6 can be locked.
        tape.extend(bag.chars());
        tape.extend("IJLOSTZ".chars());
        let old: Vec<_> = h.bytes().map(|a| a - b'0').collect();
        let root = make(&rules, pile, &old, Some(hold), tape[0], &tape[1..]);
        assert_eq!(cap(&root), pile);
        for x in 0..10u8 {
            if x == old[3] {
                continue;
            }
            let mut holes = old.clone();
            holes.extend((0..12).map(|j| (x + j) % 10));
            let mut z = Search {
                rules: rules.clone(),
                holes,
                first: first.clone(),
                wins: BTreeMap::new(),
                calls: 0,
            };
            z.go(root.clone(), 0, &mut vec![], "", false);
            println!("{}", serde_json::json!([i, first, x, z.calls, z.wins]));
        }
    }
}
