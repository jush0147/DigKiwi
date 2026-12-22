include!("edges.rs");
use serde::Deserialize;
use serde_json::json;
use std::collections::HashMap;
use std::io::{self, BufRead};
use std::rc::Rc;
#[allow(dead_code, unused_imports)]
mod engine {
    include!("../visible_bridges/native.rs");
    pub fn list(
        r: &Rc<Ruleset>,
        b: Cap,
        h: u8,
        g: usize,
        p: char,
        dig: bool,
    ) -> BTreeMap<Cap, String> {
        if dig {
            let mut fit = false;
            for d in 0..4 {
                let cells: Vec<_> = r.coords(p, d).collect();
                let &(bottom, x) = cells.iter().min().unwrap();
                if cells.iter().filter(|&&(i, _)| i == bottom).count() == 1
                    && cells.iter().all(|&(i, j)| {
                        let y = i - bottom;
                        let col = h as i16 + j as i16 - x as i16;
                        (0..10).contains(&col) && (y == 0 || b[y as usize - 1] & (1 << col) == 0)
                    })
                {
                    fit = true;
                }
            }
            if !fit {
                return BTreeMap::new();
            }
            return native(r, b, h, g, p, true);
        }
        let start = make(r, b, &pad(h, g), None, p, &['O'; 5]);
        let mut queue = vec![(start, String::new())];
        let mut seen = BTreeSet::new();
        let mut done = BTreeSet::new();
        let mut out = BTreeMap::new();
        let mut i = 0;
        while i < queue.len() {
            let (s, path) = queue[i].clone();
            i += 1;
            let (_, y, x, d, ghost) = s.current_piece().unwrap();
            assert!(y < 50);
            if !seen.insert((y, x, d.rem_euclid(4))) {
                continue;
            }
            if done.insert((ghost, x, d.rem_euclid(4)))
                && r.coords(p, d)
                    .all(|(i, _)| ghost + (i as i16) < (g + 9) as i16)
            {
                let mut z = s.clone();
                if z.hard_drop().1 == 0 {
                    assert!(!z.is_top_out());
                    out.entry(cap(&z)).or_insert_with(|| format!("{path}!"));
                }
            }
            for k in "lr><2v".chars() {
                let mut v = s.clone();
                if step(&mut v, k) {
                    queue.push((v, format!("{path}{k}")))
                }
            }
        }
        out
    }
}

#[derive(Deserialize)]
struct Input {
    id: String,
    holes: String,
    pile: [u16; 5],
    tape: String,
    q: String,
    remaining: usize,
    actual: Cap,
    carry: char,
}
type Edges = Rc<BTreeMap<Cap, String>>;
type Cache = HashMap<(Cap, u8, usize, char, bool), Edges>;
type Key = (String, String, i8, bool, char, char, u8, char);
struct Solver<'a> {
    r: Rc<Ruleset>,
    shapes: &'a BTreeMap<char, Shape>,
    mode: String,
    cache: Cache,
    q: Vec<char>,
    tape: Vec<char>,
    holes: Vec<u8>,
    remaining: usize,
    hits: BTreeMap<Key, String>,
    old: BTreeMap<String, usize>,
}
#[derive(Clone, Copy)]
struct Node {
    cap: Cap,
    hold: char,
    d: usize,
    g: usize,
    slot: i8,
    forced: bool,
    kind: char,
}
fn mass(b: &Cap) -> u32 {
    b.iter().map(|r| r.count_ones()).sum()
}
fn pairs(h: char, p: char) -> [(char, char, &'static str); 2] {
    [(p, h, ""), (h, p, "H")]
}
impl Solver<'_> {
    fn edges(&mut self, s: Node, x: u8, p: char, dig: bool) -> Edges {
        let k = (s.cap, x, s.g, p, dig);
        if let Some(v) = self.cache.get(&k) {
            return v.clone();
        }
        let map = if self.mode == "native" {
            engine::list(&self.r, s.cap, x, s.g, p, dig)
        } else {
            self.shapes[&p].moves(&s.cap, x, s.g, dig)
        };
        let v = Rc::new(map);
        self.cache.insert(k, v.clone());
        v
    }
    fn walk(&mut self, s: Node, a: &str, route: &str, q: char, known_x: Option<u8>) {
        let n = self.holes.len();
        let i = 2 + s.d + usize::from(s.slot >= 0);
        if i == 7 && q == '-' {
            for p in self.q.clone() {
                self.walk(s, a, route, p, known_x)
            }
            return;
        }
        if s.d == n && known_x.is_none() {
            for x in 0..10 {
                if x != self.holes[n - 1] {
                    self.walk(s, a, route, q, Some(x))
                }
            }
            return;
        }
        let x = known_x.unwrap_or_else(|| self.holes[s.d]);
        // A column already blocked must be opened by the single remaining
        // preparation. The hole itself cannot be entered to clear this row.
        if s.cap[0] & (1 << x) != 0 && (s.slot >= 0 || s.cap[0].count_ones() < 6) {
            return;
        }
        let draws: Vec<char> = match i {
            2..=6 => vec![self.tape[i]],
            7 => vec![q],
            8 => {
                if self.q.len() == 1 {
                    TYPES.chars().collect()
                } else {
                    self.q.iter().copied().filter(|&u| u != q).collect()
                }
            }
            _ => unreachable!(),
        };
        for cur in draws {
            let mut forced = true;
            for (p, c, swap) in pairs(s.hold, cur) {
                let moves = self.edges(s, x, p, true);
                if !moves.is_empty() {
                    forced = false
                }
                if s.d == n {
                    if let Some((_, k)) = moves.first_key_value() {
                        let m = format!("{route}{swap}{k}");
                        let b = m.split_inclusive('!').next().unwrap().to_string();
                        self.hits
                            .entry((
                                a.to_string(),
                                b,
                                s.slot,
                                s.forced,
                                s.kind,
                                q,
                                x,
                                if i == 8 { cur } else { '-' },
                            ))
                            .or_insert(m);
                    }
                } else {
                    for (&cap, k) in moves.iter() {
                        let child = Node {
                            cap,
                            hold: c,
                            d: s.d + 1,
                            g: s.g - 1,
                            ..s
                        };
                        if s.slot < 0 {
                            let old = self.old.get_mut(a).unwrap();
                            *old = (*old).max(child.d)
                        }
                        self.walk(child, a, &format!("{route}{swap}{k}"), q, None);
                    }
                }
            }
            if s.slot >= 0 {
                continue;
            }
            for (p, c, swap) in pairs(s.hold, cur) {
                for (&cap, k) in self.edges(s, x, p, false).iter() {
                    if cap[0] & (1 << x) != 0 {
                        continue;
                    }
                    let zero = mass(&cap) > mass(&s.cap);
                    let g = if zero {
                        9.min(self.remaining - s.d)
                    } else {
                        s.g
                    };
                    let child = Node {
                        cap,
                        hold: c,
                        g,
                        slot: s.d as i8,
                        forced,
                        kind: if zero { 'Z' } else { 'C' },
                        ..s
                    };
                    self.walk(child, a, &format!("{route}{swap}{k}"), q, known_x);
                }
            }
        }
    }
}
fn main() {
    let r = Rc::new(Ruleset::jstris_180());
    let shapes = TYPES
        .chars()
        .map(|p| (p, Shape::new(&r, p)))
        .collect::<BTreeMap<_, _>>();
    let mode = std::env::args().nth(1).unwrap_or("relative".into());
    for l in io::stdin().lock().lines() {
        let input: Input = serde_json::from_str(&l.unwrap()).unwrap();
        let mut z = Solver {
            r: r.clone(),
            shapes: &shapes,
            mode: mode.clone(),
            cache: HashMap::new(),
            tape: input.tape.chars().collect(),
            q: input.q.chars().collect(),
            holes: input.holes.bytes().map(|x| x - 48).collect(),
            remaining: input.remaining,
            hits: BTreeMap::new(),
            old: BTreeMap::new(),
        };
        let g = z.holes.len();
        assert!((3..=5).contains(&g) && input.remaining >= 9);
        let mut base = Node {
            cap: [0; 9],
            hold: z.tape[0],
            d: 0,
            g,
            slot: -1,
            forced: false,
            kind: '-',
        };
        base.cap[..5].copy_from_slice(&input.pile);
        let mut seen = BTreeSet::new();
        let mut actual = None;
        for (p, c, swap) in pairs(base.hold, z.tape[1]) {
            for (&cap, k) in z.edges(base, z.holes[0], p, false).iter() {
                if mass(&cap) != mass(&base.cap) + 4 || !seen.insert((cap, c)) {
                    continue;
                }
                let a = format!("{swap}{k}");
                if (cap, c) == (input.actual, input.carry) {
                    actual = Some(a.clone())
                }
                assert!(z.old.insert(a.clone(), 0).is_none());
                z.walk(
                    Node {
                        cap,
                        hold: c,
                        g: 9,
                        ..base
                    },
                    &a,
                    "",
                    '-',
                    None,
                );
            }
        }
        let hits = z
            .hits
            .into_iter()
            .map(|((a, b, j, f, k, q, x, r), m)| (a, b, j, f, k, q, x, r, m))
            .collect::<Vec<_>>();
        println!(
            "{}",
            json!({"id":input.id,"old":z.old,"actual":actual.unwrap(),"hits":hits})
        );
    }
}
