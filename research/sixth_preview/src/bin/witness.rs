// Standalone native search. No imports from the primary search or move tables.
#![allow(dead_code, unused_imports)]
include!("../../../visible_bridges/native.rs");
use std::io::{self, BufRead};
type Input = (
    String,
    Vec<(usize, u8, char, bool, Vec<u16>, bool, Vec<u16>)>,
    String,
    String,
    Vec<u8>,
    usize,
);
type Lock = BTreeMap<(bool, Cap), String>;
type Key = (Cap, usize, u8, char);
type Route = Vec<(char, Vec<u16>, String)>;
fn board(rows: &[u16]) -> Cap {
    let mut b = [0; 9];
    b[..rows.len()].copy_from_slice(rows);
    b
}
fn trim(b: &Cap) -> Vec<u16> {
    b[..b.iter().rposition(|&x| x > 0).map_or(0, |i| i + 1)].to_vec()
}
struct Test {
    r: Rc<Ruleset>,
    memo: HashMap<Key, Lock>,
    cards: Vec<char>,
    holes: Vec<u8>,
    us: Vec<char>,
    found: Vec<(Route, Vec<(char, String)>)>,
    left: usize,
    visits: [usize; 6],
}
impl Test {
    fn options(&mut self, b: Cap, g: usize, h: u8, p: char) -> &Lock {
        let r = &self.r;
        self.memo.entry((b, g, h, p)).or_insert_with(|| {
            let s = make(r, b, &pad(h, g), None, p, &['O'; 5]);
            let mut q = std::collections::VecDeque::from([(s, String::new())]);
            let mut reached = BTreeSet::new();
            let mut locked = BTreeSet::new();
            let mut out = Lock::new();
            while let Some((s, w)) = q.pop_front() {
                let (_, y, x, d, j) = s.current_piece().unwrap();
                if !reached.insert((y, x, d.rem_euclid(4))) {
                    continue;
                }
                if locked.insert((j, x, d.rem_euclid(4))) {
                    let mut v = s.clone();
                    let (_, n) = v.hard_drop();
                    // A second preparation is never allowed. During the prefix
                    // only the prescribed targets are needed, all <= 9.
                    if !v.is_top_out()
                        && v.matrix()
                            .all(|((i, _), c)| c == 'G' || (i as usize) < v.garbage_rows() + 9)
                    {
                        out.entry((n == 1, cap(&v)))
                            .or_insert_with(|| format!("{w}!"));
                    } else {
                        assert!(n == 0 && trim(&b).len() > 5);
                    }
                }
                for c in "lr><2v".chars() {
                    let mut v = s.clone();
                    if step(&mut v, c) {
                        q.push_back((v, format!("{w}{c}")))
                    }
                }
            }
            out
        })
    }
    fn visit(&mut self, b: Cap, g: usize, d: usize, saved: char, path: &mut Route) {
        let t = path.len();
        if d == 5 {
            let good = self.us.iter().map(|&u| (u, String::new())).collect();
            self.found.push((path.clone(), good));
            return;
        }
        if d == t {
            assert!(trim(&b).len() <= 5);
        }
        self.visits[t] += 1;
        let h = self.holes[d];
        if t == 5 {
            let mut ends = vec![];
            for u in self.us.clone() {
                for p in [u, saved] {
                    if let Some((_, key)) = self.options(b, g, h, p).iter().find(|(k, _)| k.0) {
                        ends.push((
                            u,
                            if p == u {
                                key.clone()
                            } else {
                                format!("H{key}")
                            },
                        ));
                        break;
                    }
                }
            }
            if !ends.is_empty() {
                self.found.push((path.clone(), ends))
            }
            return;
        }
        let c = self.cards[t + 1];
        for hold in [false, true] {
            if hold && saved == c {
                continue;
            }
            let (p, z) = if hold { (saved, c) } else { (c, saved) };
            for ((dig, v), keys) in self.options(b, g, h, p).clone() {
                if !dig && d < t {
                    continue;
                }
                let count = |x: &Cap| x.iter().map(|a| a.count_ones()).sum::<u32>();
                let ng = if dig {
                    g - 1
                } else if count(&b) + 4 == count(&v) {
                    9.min(self.left - d)
                } else {
                    g
                };
                path.push((p, trim(&v), if hold { format!("H{keys}") } else { keys }));
                self.visit(v, ng, d + dig as usize, z, path);
                path.pop();
            }
        }
    }
}
fn main() {
    for line in io::stdin().lock().lines() {
        let (tag, steps, cards, us, holes, left): Input =
            serde_json::from_str(&line.unwrap()).unwrap();
        let mut test = Test {
            r: Rc::new(Ruleset::jstris_180()),
            cards: cards.chars().collect(),
            us: us.chars().collect(),
            holes,
            memo: HashMap::new(),
            found: vec![],
            left,
            visits: [0; 6],
        };
        let mut prefix = vec![];
        let mut final_b = [0; 9];
        for (i, (g, h, p, swap, b, d, v)) in steps.into_iter().enumerate() {
            assert_eq!(final_b, board(&b));
            final_b = board(&v);
            let w = test
                .options(board(&b), g, h, p)
                .get(&(d, final_b))
                .unwrap_or_else(|| panic!("{} prefix {} {:?} {:?} {}", tag, i + 1, b, v, p));
            prefix.push(if swap { format!("H{w}") } else { w.clone() });
        }
        test.visit(final_b, 9, 0, test.cards[0], &mut vec![]);
        println!(
            "{}",
            serde_json::to_string(&(tag, prefix, test.found, test.memo.len(), test.visits))
                .unwrap()
        );
    }
}
