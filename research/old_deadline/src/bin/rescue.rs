// Direct move search for the old nine only, from each actual garbage height.
// Do not use the success-path generator, its support masks or its blocker pruning.
include!("../../../prep_timing/edges.rs");
use serde::Deserialize;
use std::io::{self, BufRead};

#[derive(Deserialize)]
struct Root {
    actual: Cap,
    holes: String,
    tape: String,
    carry: char,
    q: String,
    remaining: usize,
    dug: usize,
}
struct Game<'a> {
    pieces: &'a BTreeMap<char, Shape>,
    top: Vec<u8>,
    tape: Vec<char>,
    m: usize,
    hits: BTreeSet<(Vec<String>, char, usize)>,
}
fn mass(b: Cap) -> u32 {
    b.iter().map(|x| x.count_ones()).sum()
}
impl Game<'_> {
    fn walk(
        &mut self,
        b: Cap,
        d: usize,
        n: usize,
        g: usize,
        left: usize,
        hold: char,
        heads: &mut Vec<String>,
    ) {
        if d == self.top.len() {
            assert_eq!(heads.len(), self.m);
            self.hits
                .insert((heads.clone(), if d + n < 6 { '*' } else { self.tape[5] }, n));
            return;
        }
        let p = self.tape[d + n];
        for (u, h) in [(p, hold), (hold, p)] {
            for dig in [true, false] {
                if !dig && n == 1 {
                    continue;
                }
                for v in self.pieces[&u].moves(&b, self.top[d], g, dig).into_keys() {
                    let next_left = left - usize::from(dig);
                    let next_g = if dig {
                        g - 1
                    } else if mass(v) > mass(b) {
                        9.min(next_left)
                    } else {
                        g
                    };
                    let save = d + n < self.m;
                    if save {
                        let bits = v.iter().rev().fold(0u128, |m, &x| (m << 10) + x as u128);
                        heads.push(format!(
                            "{:x}",
                            bits | ((h as u128) << 90) | ((dig as u128) << 97)
                        ))
                    }
                    self.walk(
                        v,
                        d + usize::from(dig),
                        n + usize::from(!dig),
                        next_g,
                        next_left,
                        h,
                        heads,
                    );
                    if save {
                        heads.pop();
                    }
                }
            }
            if hold == p {
                break;
            }
        }
    }
}
fn main() {
    let r = Ruleset::jstris_180();
    let pieces = TYPES.chars().map(|p| (p, Shape::new(&r, p))).collect();
    for line in io::stdin().lock().lines() {
        let u: Root = serde_json::from_str(&line.unwrap()).unwrap();
        let size = 9usize.saturating_sub(u.dug);
        let mut z = Game {
            pieces: &pieces,
            top: u.holes.bytes().take(size).map(|b| b - 48).collect(),
            tape: u.tape.chars().skip(2).collect(),
            m: u.holes.len() - 2,
            hits: BTreeSet::new(),
        };
        for q in u.q.chars() {
            if size == 0 {
                break;
            }
            z.tape.push(q);
            z.walk(u.actual, 0, 0, 9, u.remaining, u.carry, &mut vec![]);
            z.tape.pop();
            if size < 5 {
                break;
            }
        }
        println!("{}", serde_json::to_string(&z.hits).unwrap());
    }
}
