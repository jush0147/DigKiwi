// Compressed list of all successful (first two actions, exit, draw prefix).
include!(concat!(env!("OUT_DIR"), "/end_moves.rs"));
use serde::Deserialize;
use std::io::{self, BufRead};
type Board = [u16; 9];
#[derive(Deserialize)]
struct Root {
    b: Board,
    hold: char,
    holes: String,
    tape: String,
    cross: usize,
    words: Vec<String>,
}
type State = (usize, usize, Cap, char);
type Link = (usize, usize, usize);
struct Walk<'a> {
    lib: &'a BTreeMap<char, Shape>,
    tape: Vec<char>,
    holes: Vec<u8>,
    cross: usize,
    words: Vec<String>,
    moves: BTreeMap<(Cap, usize, char, bool), Vec<(Cap, String)>>,
    ids: BTreeMap<State, usize>,
    seen: BTreeSet<(Link, usize, String)>,
    hits: BTreeMap<(Link, String), Vec<String>>,
    peak: usize,
    tested: usize,
}
impl Walk<'_> {
    fn go(
        &mut self,
        b: Cap,
        h: char,
        n: usize,
        d: usize,
        mut link: Link,
        word: String,
        path: &mut Vec<String>,
    ) {
        let m = self.holes.len();
        let key = (n, d, b, h);
        let id = *self.ids.get(&key).unwrap_or(&0);
        let id = if id == 0 {
            let a = self.ids.len() + 1;
            self.ids.insert(key, a);
            a
        } else {
            id
        };
        if n == 1 {
            link.0 = id
        }
        if n == 2 {
            link.1 = id
        }
        if d == self.cross && link.2 == 0 {
            link.2 = id
        }
        if d == m {
            let value = self
                .hits
                .entry((link, word))
                .or_insert_with(|| path.clone());
            if path.len() < value.len() {
                *value = path.clone()
            }
            return;
        }
        if !self.seen.insert((link, id, word.clone())) {
            return;
        }
        let x = self.holes[d];
        let p = n - d;
        if b[0] & (1 << x) != 0 && b[0].count_ones() + 4 * ((2 - p) as u32) < 10 {
            return;
        }
        let draws: BTreeSet<char> = if n < 6 {
            [self.tape[n]].into_iter().collect()
        } else {
            self.words
                .iter()
                .filter(|w| w.starts_with(&word))
                .map(|w| w.as_bytes()[n - 6] as char)
                .collect()
        };
        for c in draws {
            let mut w = word.clone();
            if n >= 6 {
                w.push(c)
            }
            for (u, v) in [(c, h), (h, c)] {
                for dig in [true, false] {
                    if !dig && p >= 2 {
                        continue;
                    }
                    let kids = self
                        .moves
                        .entry((b, d, u, dig))
                        .or_insert_with(|| {
                            self.lib[&u].moves(&b, x, m - d, dig).into_iter().collect()
                        })
                        .clone();
                    for (a, k) in kids {
                        self.tested += 1;
                        let j = d + usize::from(dig);
                        let height = a.iter().rposition(|&r| r != 0).map_or(0, |s| s + 1);
                        self.peak = self.peak.max(height + m - j);
                        assert!(height + m - j <= 19);
                        path.push(if u == c { k } else { format!("H{k}") });
                        self.go(a, v, n + 1, j, link, w.clone(), path);
                        path.pop();
                    }
                }
                if c == h {
                    break;
                }
            }
        }
    }
}
fn main() {
    let r = Ruleset::jstris_180();
    let lib = TYPES.chars().map(|p| (p, Shape::new(&r, p))).collect();
    for line in io::stdin().lock().lines() {
        let z: Root = serde_json::from_str(&line.unwrap()).unwrap();
        let mut q = Walk {
            lib: &lib,
            tape: z.tape.chars().collect(),
            holes: z.holes.bytes().map(|x| x - 48).collect(),
            cross: z.cross,
            words: z.words,
            moves: BTreeMap::new(),
            ids: BTreeMap::new(),
            seen: BTreeSet::new(),
            hits: BTreeMap::new(),
            peak: 0,
            tested: 0,
        };
        let mut b = [0; 15];
        b[..9].copy_from_slice(&z.b);
        assert!(q.holes.len() <= 6 && z.cross > 0 && z.cross < q.holes.len() && q.tape.len() == 6);
        assert!(b[6..].iter().all(|&x| x == 0));
        q.go(b, z.hold, 0, 0, (0, 0, 0), String::new(), &mut vec![]);
        let use_ids: BTreeSet<_> = q
            .hits
            .keys()
            .flat_map(|((a, b, c), _)| [*a, *b, *c])
            .collect();
        let ids: BTreeMap<_, _> = q
            .ids
            .iter()
            .filter(|(_, j)| use_ids.contains(j))
            .map(|(k, v)| (v, k))
            .collect();
        let metrics = [
            q.peak,
            q.tested,
            q.seen.len(),
            q.ids.len(),
            q.moves.len(),
            q.hits.len(),
        ];
        println!(
            "{}",
            serde_json::json!([metrics, ids, q.hits.into_iter().collect::<Vec<_>>()])
        );
    }
}
