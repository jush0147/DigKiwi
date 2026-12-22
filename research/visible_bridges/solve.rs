include!("moves.rs");
use serde::Deserialize;
use serde_json::json;
use std::{
    collections::HashMap,
    io::{self, BufRead},
};
#[derive(Deserialize)]
struct Root {
    id: String,
    holes: String,
    pile: [u16; 5],
    tape: String,
    q: String,
}
type State = (Cap, char);
type Digs = HashMap<(Cap, u8, usize, char), BTreeMap<Cap, String>>;
fn choose(h: char, p: char) -> [(char, char, &'static str); 2] {
    [(p, h, ""), (h, p, "H")]
}
fn solve(i: Root, shapes: &BTreeMap<char, Shape>) {
    let mut z = 0;
    let mut hits = vec![];
    let h: Vec<_> = i.holes.bytes().map(|b| b - b'0').collect();
    let t: Vec<_> = i.tape.chars().collect();
    let g = h.len();
    assert!((3..=5).contains(&g) && t.len() == 7);
    let mut b = [0; 9];
    b[..5].copy_from_slice(&i.pile);
    let mut cache = Digs::new();
    let mut covered = BTreeSet::new();
    for (p, c, hold) in choose(t[0], t[1]) {
        for (first, cmd) in shapes[&p].moves(&b, h[0], g, false) {
            if !covered.insert((first, c)) {
                continue;
            }
            z += 1;
            let mut states = BTreeMap::from([((first, c), String::new())]);
            for (j, &x) in h.iter().enumerate() {
                let mut ns = BTreeMap::<State, String>::new();
                for ((cap, carry), path) in states {
                    for (k, other, swap) in choose(carry, t[2 + j]) {
                        let g1 = 9 - j;
                        let edges = cache
                            .entry((cap, x, g1, k))
                            .or_insert_with(|| shapes[&k].moves(&cap, x, g1, true));
                        for (&to, keys) in edges.iter() {
                            ns.entry((to, other))
                                .or_insert_with(|| format!("{path}{swap}{keys}"));
                        }
                    }
                }
                states = ns;
                if states.is_empty() {
                    break;
                }
            }
            if states.is_empty() {
                continue;
            }
            let mut ends = vec![];
            for ((cap, carry), path) in states {
                let mut last = BTreeMap::new();
                // Last current piece already known if g < 5. For g=5 it
                // is exactly the preview newly revealed after the trigger.
                let draws = if g == 5 {
                    i.q.clone()
                } else {
                    t[g + 2].to_string()
                };
                let mut tested = BTreeSet::new();
                for k in draws.chars().chain([carry]) {
                    if !tested.insert(k) {
                        continue;
                    }
                    for x in 0..10 {
                        if x == h[g - 1] {
                            continue;
                        }
                        let edges = cache
                            .entry((cap, x, 9 - g, k))
                            .or_insert_with(|| shapes[&k].moves(&cap, x, 9 - g, true));
                        if let Some((_, keys)) = edges.first_key_value() {
                            last.insert(format!("{x}{k}"), keys.clone());
                        }
                    }
                }
                ends.push(json!([path, cap, carry, last]));
            }
            hits.push(json!([format!("{hold}{cmd}"), first, c, ends]));
        }
    }
    println!("{}", json!({"id":i.id,"count":z,"plans":hits}));
}
fn main() {
    let rules = Ruleset::jstris_180();
    let shapes = TYPES.chars().map(|p| (p, Shape::new(&rules, p))).collect();
    for l in io::stdin().lock().lines() {
        solve(serde_json::from_str(&l.unwrap()).unwrap(), &shapes);
    }
}
