#![allow(dead_code, unused_imports)]
// Independent entrance to the move graph. Use the frozen solver only to
// generate cases, not to populate the table being tested.
include!("../../edges.rs");
use std::{
    collections::HashMap,
    io::{self, BufRead},
};
mod samples {
    include!("../../timing.rs");
    pub fn queries(line: &str) -> Cache {
        let r = Rc::new(Ruleset::jstris_180());
        let shapes = TYPES
            .chars()
            .map(|p| (p, Shape::new(&r, p)))
            .collect::<BTreeMap<_, _>>();
        let input: Input = serde_json::from_str(line).unwrap();
        let mut z = Solver {
            r,
            shapes: &shapes,
            mode: "relative".into(),
            cache: HashMap::new(),
            tape: input.tape.chars().collect(),
            q: input.q.chars().collect(),
            holes: input.holes.bytes().map(|x| x - 48).collect(),
            remaining: input.remaining,
            hits: BTreeMap::new(),
            old: BTreeMap::new(),
        };
        let mut base = Node {
            cap: [0; 9],
            hold: z.tape[0],
            d: 0,
            g: z.holes.len(),
            slot: -1,
            forced: false,
            kind: '-',
        };
        base.cap[..5].copy_from_slice(&input.pile);
        let mut seen = BTreeSet::new();
        for (p, c, swap) in pairs(base.hold, z.tape[1]) {
            for (&cap, k) in z.edges(base, z.holes[0], p, false).iter() {
                if mass(&cap) != mass(&base.cap) + 4 || !seen.insert((cap, c)) {
                    continue;
                }
                let a = format!("{swap}{k}");
                z.old.insert(a.clone(), 0);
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
        z.cache
    }
}
type Ports = (BTreeSet<Cap>, BTreeSet<Cap>);
fn project(s: &Shape, b: &Cap, h: u8) -> Ports {
    let mut out = Ports::default();
    let top = b.iter().rposition(|&r| r != 0).map_or(0, |i| 1 + i as i16);
    let mut seen = BTreeSet::new();
    let mut work = vec![];
    for d in 0..4 {
        for x in -3..10 {
            let a = Pos(top + 1, x, d);
            if s.ok(b, h, a) {
                let v = s.drop(b, h, a);
                if seen.insert(v) {
                    work.push(v)
                }
            }
        }
    }
    while let Some(u) = work.pop() {
        if !s.ok(b, h, Pos(u.0 - 1, u.1, u.2)) {
            let mut c = *b;
            let mut dig = false;
            let mut admissible = true;
            for &(i, j) in &s.cells[u.2 as usize] {
                let y = i + u.0;
                if y == 0 {
                    dig = true
                } else if y > 9 {
                    admissible = false
                } else {
                    c[y as usize - 1] |= 1 << (j + u.1)
                }
            }
            if admissible {
                let mut v = [0; 9];
                let mut index = 0;
                for r in c {
                    if r != FULL {
                        v[index] = r;
                        index += 1
                    }
                }
                if dig {
                    out.1.insert(v);
                } else {
                    out.0.insert(v);
                }
            }
        }
        // Direct drops onto the skyline may themselves be valid terminal preparations.
        if u.0 > top {
            continue;
        }
        for k in 0..6 {
            if let Some(v) = s.apply(b, h, u, k) {
                if v.0 <= top && seen.insert(v) {
                    work.push(v)
                }
            }
        }
    }
    out
}
fn main() {
    let rules = Ruleset::jstris_180();
    let shapes = TYPES
        .chars()
        .map(|p| (p, Shape::new(&rules, p)))
        .collect::<BTreeMap<_, _>>();
    let (mut roots, mut queries, mut keys, mut ends, mut empty) = (0, 0, 0, 0, 0);
    for row in io::stdin().lock().lines() {
        let line = row.unwrap();
        roots += 1;
        let mut cache = HashMap::new();
        for ((b, h, g, p, dig), moves) in samples::queries(&line) {
            queries += 1;
            let pair = cache
                .entry((b, h, p))
                .or_insert_with(|| project(&shapes[&p], &b, h));
            let caps = if dig { &pair.1 } else { &pair.0 };
            assert!(
                moves.keys().eq(caps.iter()),
                "{line} {b:?} {h} {g} {p} {dig}"
            );
            ends += caps.len();
            empty += usize::from(caps.is_empty());
        }
        keys += cache.len();
    }
    println!("roots {roots} comparisons {queries} empty {empty} projected_keys {keys} compared_endpoints {ends}");
}
