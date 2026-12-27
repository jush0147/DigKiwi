// Enumerate alternatives without changing the garbage dig schedule.
include!("../../../prep_timing/edges.rs");
use serde::Deserialize;
use std::io::{self, BufRead};
#[derive(Deserialize)]
struct Item {
    b: Cap,
    hold: char,
    tape: String,
    holes: String,
    events: String,
}
fn main() {
    let r = Ruleset::jstris_180();
    let lib: BTreeMap<_, _> = TYPES.chars().map(|p| (p, Shape::new(&r, p))).collect();
    for line in io::stdin().lock().lines() {
        let a: Item = serde_json::from_str(&line.unwrap()).unwrap();
        let mut states = BTreeMap::from([((a.b, a.hold), Vec::<String>::new())]);
        let mut d = 0;
        for (p, e) in a.tape.chars().zip(a.events.chars()) {
            let mut next = BTreeMap::new();
            let dig = e == 'D';
            for ((b, h), path) in states {
                for (u, v) in [(p, h), (h, p)] {
                    for (z, k) in
                        lib[&u].moves(&b, a.holes.as_bytes()[d] - 48, a.holes.len() - d, dig)
                    {
                        let mut moves = path.clone();
                        moves.push(if p == u { k } else { format!("H{k}") });
                        next.entry((z, v)).or_insert(moves);
                    }
                    if p == h {
                        break;
                    }
                }
            }
            d += usize::from(dig);
            if let Some(w) = std::env::args().nth(1) {
                let width = w.parse::<usize>().unwrap();
                let mut list: Vec<_> = next.into_iter().collect();
                list.sort_by_key(|((b, _), _)| {
                    let mut roof = 0;
                    let mut loss = 0;
                    for (j, &r) in b.iter().enumerate().rev() {
                        roof |= r;
                        loss += (roof ^ r).count_ones() * 40 + (j as u32 + 2) * r.count_ones();
                    }
                    if d < a.holes.len() && b[0] & (1 << (a.holes.as_bytes()[d] - 48)) != 0 {
                        loss += 50
                    }
                    loss
                });
                next = list.into_iter().take(width).collect();
            }
            states = next;
        }
        println!(
            "{}",
            serde_json::to_string(&states.into_iter().collect::<Vec<_>>()).unwrap()
        );
    }
}
