// Every path with at most one non-dig up to the most recent unfinished target.
// Retain action prefixes through the relevant draws and all uninterrupted dig milestones.
include!("../../prep_timing/edges.rs");
use serde::Deserialize;
use std::io::{self, BufRead};

#[derive(Deserialize)]
struct Start {
    pile: Cap,
    holes: String,
    tape: String,
    hold: Option<char>,
    bag: String,
    all9: Vec<(i32, usize)>,
    left: usize,
}

fn mass(b: &Cap) -> u32 {
    b.iter().map(|p| p.count_ones()).sum()
}
struct Search<'a> {
    pieces: &'a BTreeMap<char, Shape>,
    holes: Vec<u8>,
    tape: Vec<char>,
    depth: usize,
    end: usize,
    left: usize,
    events: BTreeSet<(Vec<String>, String, usize, usize)>,
    trace: bool,
    hist: Vec<(char, String)>,
}

impl Search<'_> {
    fn walk(
        &mut self,
        b: Cap,
        g: usize,
        hold: char,
        d: usize,
        first: usize,
        rem: &str,
        extra: &mut String,
        keys: &mut Vec<String>,
    ) {
        let n = d + usize::from(first < 9);
        if (d > 0 && first == 9) || d == self.end {
            let mark = (keys.clone(), extra.clone(), d, first);
            if self.events.insert(mark.clone()) && self.trace {
                eprintln!("{}", serde_json::json!([mark, self.hist]));
            }
        }
        if d == self.end {
            return;
        }
        let draws = if n < 6 {
            self.tape[n].to_string()
        } else if rem.is_empty() {
            TYPES.to_string()
        } else {
            rem.to_string()
        };
        for cur in draws.chars() {
            let rest = if n >= 6 {
                extra.push(cur);
                draws.replace(cur, "")
            } else {
                String::new()
            };
            for (used, next) in [(cur, hold), (hold, cur)] {
                for dig in [true, false] {
                    if !dig && first < 9 {
                        continue;
                    }
                    for (v, path) in self.pieces[&used].moves(&b, self.holes[d], g, dig) {
                        let e = d + usize::from(dig);
                        let size = if dig {
                            (g - 1).max(3)
                        } else if mass(&v) > mass(&b) {
                            9
                        } else {
                            g
                        };
                        if n < self.depth {
                            let code = v.iter().rev().fold(0u128, |x, &w| (x << 10) | w as u128);
                            keys.push(format!(
                                "{:x}",
                                code | ((next as u128) << 90) | ((dig as u128) << 97)
                            ));
                        }
                        if self.trace {
                            self.hist.push((
                                used,
                                if used == cur {
                                    path
                                } else {
                                    format!("H{path}")
                                },
                            ));
                        }
                        self.walk(
                            v,
                            size.min(self.left - e),
                            next,
                            e,
                            if dig { first } else { d },
                            if n >= 6 { &rest } else { rem },
                            extra,
                            keys,
                        );
                        if self.trace {
                            self.hist.pop();
                        }
                        if n < self.depth {
                            keys.pop();
                        }
                    }
                }
                if cur == hold {
                    break;
                }
            }
            if n >= 6 {
                extra.pop();
            }
        }
    }
}

fn main() {
    let r = Ruleset::jstris_180();
    let pieces = TYPES.chars().map(|p| (p, Shape::new(&r, p))).collect();
    let trace = std::env::args().any(|x| x == "trace");
    for line in io::stdin().lock().lines() {
        let a: Start = serde_json::from_str(&line.unwrap()).unwrap();
        let end = a.all9[0].0.max(0) as usize;
        if end == 0 || a.hold.is_none() {
            println!("[]");
            continue;
        }
        assert!(end <= 8 && a.left >= 9);
        let mut game = Search {
            pieces: &pieces,
            holes: a.holes.bytes().map(|v| v - b'0').collect(),
            tape: a.tape.chars().collect(),
            depth: end.saturating_sub(5).max(1),
            end,
            left: a.left,
            events: BTreeSet::new(),
            trace,
            hist: vec![],
        };
        game.walk(
            a.pile,
            9,
            a.hold.unwrap(),
            0,
            9,
            &a.bag,
            &mut String::new(),
            &mut vec![],
        );
        println!("{}", serde_json::to_string(&game.events).unwrap());
    }
}
