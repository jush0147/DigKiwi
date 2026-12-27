// Search the two missing clock pairs using a fixed D/Z schedule.
include!("../../../prep_timing/edges.rs");
use serde::Deserialize;
use std::io::{self, BufRead};
#[derive(Deserialize)]
struct Start {
    pile: Cap,
    holes: String,
    tape: String,
    hold: char,
    bag: String,
    left: usize,
}
fn mass(b: &Cap) -> u32 {
    b.iter().map(|x| x.count_ones()).sum()
}
struct Forge<'a> {
    lib: &'a BTreeMap<char, Shape>,
    holes: Vec<u8>,
    tape: Vec<char>,
    cut: usize,
    word: String,
    path: Vec<String>,
}
impl Forge<'_> {
    fn run(&mut self, b: Cap, g: usize, h: char, d: usize, bag: &str) -> bool {
        let n = self.path.len();
        if n == 10 {
            return true;
        }
        let dig = n != self.cut && n != 9;
        let draw = if n < 6 {
            self.tape[n].to_string()
        } else if bag.is_empty() {
            TYPES.to_string()
        } else {
            bag.to_string()
        };
        for p in draw.chars() {
            let rest = if n < 6 {
                bag.to_string()
            } else {
                self.word.push(p);
                draw.replace(p, "")
            };
            for (used, next) in [(p, h), (h, p)] {
                for (v, k) in self.lib[&used].moves(&b, self.holes[d], g, dig) {
                    if !dig && mass(&v) != mass(&b) + 4 {
                        continue;
                    }
                    self.path.push(if used == p { k } else { format!("H{k}") });
                    if self.run(
                        v,
                        if dig { (g - 1).max(3) } else { 9 },
                        next,
                        d + usize::from(dig),
                        &rest,
                    ) {
                        return true;
                    }
                    self.path.pop();
                }
                if p == h {
                    break;
                }
            }
            if n >= 6 {
                self.word.pop();
            }
        }
        false
    }
}
fn main() {
    let r = Ruleset::jstris_180();
    let lib = TYPES.chars().map(|p| (p, Shape::new(&r, p))).collect();
    for line in io::stdin().lock().lines() {
        let a: Start = serde_json::from_str(&line.unwrap()).unwrap();
        assert!(a.left >= 17);
        for cut in [5, 7] {
            let mut f = Forge {
                lib: &lib,
                holes: a.holes.bytes().map(|c| c - b'0').collect(),
                tape: a.tape.chars().collect(),
                cut,
                word: String::new(),
                path: vec![],
            };
            let ok = f.run(a.pile, 9, a.hold, 0, &a.bag);
            println!("{}", serde_json::json!([cut, ok, f.word, f.path]));
        }
    }
}
