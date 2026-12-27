include!(concat!(env!("OUT_DIR"), "/end_moves.rs"));
use serde::Deserialize;
use std::io::{self, BufRead};
#[derive(Deserialize)]
struct Item {
    b: Cap,
    hold: char,
    tape: String,
    holes: String,
    cross: usize,
}
struct Game<'a> {
    lib: &'a BTreeMap<char, Shape>,
    tape: Vec<char>,
    holes: Vec<u8>,
    cross: usize,
    cache: BTreeMap<(Cap, u8, usize, char, bool), Vec<(Cap, String)>>,
}
impl Game<'_> {
    fn go(
        &mut self,
        b: Cap,
        h: char,
        n: usize,
        d: usize,
        i: usize,
        cap: usize,
        stop: bool,
        route: &mut Vec<String>,
        counter: &mut usize,
    ) -> bool {
        if d == self.holes.len() || stop && d == self.cross {
            return true;
        }
        let hole = self.holes[d];
        let g = self.holes.len() - d;
        let p = n - d;
        let until = if d < self.cross { i } else { cap };
        if b[0] & (1 << hole) != 0 && (b[0].count_ones() as usize) + 4 * (until - p) < 10 {
            return false;
        }
        *counter += 1;
        let c = self.tape[n];
        for dig in [true, false] {
            if !dig && p == until || dig && d + 1 == self.cross && p != i {
                continue;
            }
            for (u, v) in [(c, h), (h, c)] {
                let children = self
                    .cache
                    .entry((b, hole, g, u, dig))
                    .or_insert_with(|| self.lib[&u].moves(&b, hole, g, dig).into_iter().collect())
                    .clone();
                for (a, k) in children {
                    route.push(if u == c { k } else { format!("H{k}") });
                    if self.go(
                        a,
                        v,
                        n + 1,
                        d + usize::from(dig),
                        i,
                        cap,
                        stop,
                        route,
                        counter,
                    ) {
                        return true;
                    }
                    route.pop();
                }
                if c == h {
                    break;
                }
            }
        }
        false
    }
}
fn main() {
    let r = Ruleset::jstris_180();
    let lib = TYPES.chars().map(|p| (p, Shape::new(&r, p))).collect();
    for line in io::stdin().lock().lines() {
        let a: Item = serde_json::from_str(&line.unwrap()).unwrap();
        let mut g = Game {
            lib: &lib,
            tape: a.tape.chars().collect(),
            holes: a.holes.bytes().map(|b| b - 48).collect(),
            cross: a.cross,
            cache: BTreeMap::new(),
        };
        let high = a.b.iter().rposition(|&v| v != 0).map_or(0, |x| x + 1);
        assert!(a.cross > 0 && a.cross <= g.holes.len() && g.holes.len() + 2 <= 6);
        assert!(high <= 7 && g.holes.len() + high.max(3) + 8 <= 19);
        let max = if std::env::args().nth(1).as_deref() == Some("extra") {
            3
        } else {
            2
        };
        assert!(
            g.holes.len() + max <= 6
                && high.max(3) + 4 * max <= 15
                && g.holes.len() + high.max(3) + 4 * max <= 19
        );
        let mut out = vec![];
        for i in 0..=2 {
            let mut to = vec![];
            let mut all = vec![];
            let mut visited = 0;
            if g.go(a.b, a.hold, 0, 0, i, i, true, &mut to, &mut visited) {
                for cap in i..=max {
                    if g.go(a.b, a.hold, 0, 0, i, cap, false, &mut all, &mut visited) {
                        break;
                    }
                }
            }
            out.push((to, all, visited));
        }
        println!("{}", serde_json::to_string(&out).unwrap());
    }
}
