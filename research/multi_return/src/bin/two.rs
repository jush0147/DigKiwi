// Exact two-lock reachability conditioned on the event types, for the last return.
include!("../../../prep_timing/edges.rs");
use serde::Deserialize;
use std::io::{self, BufRead};
#[derive(Deserialize)]
struct Item {
    b: Cap,
    h: u8,
    g: usize,
    hold: char,
    tape: String,
    end: Option<(Cap, char)>,
    events: String,
}
fn mass(b: &Cap) -> u32 {
    b.iter().map(|x| x.count_ones()).sum()
}
fn main() {
    let r = Ruleset::jstris_180();
    let lib: BTreeMap<_, _> = TYPES.chars().map(|p| (p, Shape::new(&r, p))).collect();
    for line in io::stdin().lock().lines() {
        let a: Item = serde_json::from_str(&line.unwrap()).unwrap();
        let mut states = BTreeMap::from([((a.b, a.hold, a.g), vec![])]);
        for (p, event) in a.tape.chars().zip(a.events.chars()) {
            let mut new = BTreeMap::new();
            for ((b, h, g), path) in states {
                for (u, v) in [(p, h), (h, p)] {
                    let dig = event == 'D';
                    for (board, k) in lib[&u].moves(&b, a.h, g, dig) {
                        let zero = !dig && mass(&board) > mass(&b);
                        if (event == 'Z') != zero {
                            continue;
                        }
                        let mut w = path.clone();
                        w.push(if p == u { k } else { format!("H{k}") });
                        new.entry((
                            board,
                            v,
                            if dig {
                                g - 1
                            } else if zero && g > 1 {
                                9
                            } else {
                                g
                            },
                        ))
                        .or_insert(w);
                    }
                    if h == p {
                        break;
                    }
                }
            }
            states = new;
        }
        let hits: Vec<_> = states
            .iter()
            .filter(|((b, h, _), _)| a.end.is_none_or(|v| v == (*b, *h)))
            .collect();
        println!(
            "{}",
            serde_json::json!([states.len(), hits.len(), hits.first()])
        );
    }
}
