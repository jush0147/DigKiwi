// Filter viable relaxed edges using the actual block-stacker API, not edges.rs.
#![allow(dead_code, unused_imports)]
include!("../../../visible_bridges/native.rs");
use std::io::{self, BufRead};
fn main() {
    let r = Rc::new(Ruleset::jstris_180());
    for line in io::stdin().lock().lines() {
        let (b, h, p): (Vec<u16>, Vec<u8>, char) = serde_json::from_str(&line.unwrap()).unwrap();
        let mut cells = vec![];
        for (i, &mask) in b.iter().enumerate() {
            for j in 0..10 {
                if mask >> j & 1 == 1 {
                    cells.push((((i + h.len()) as u16, j as u16), 'A'));
                }
            }
        }
        for (i, &hole) in h.iter().rev().enumerate() {
            for j in 0..10 {
                if j != hole {
                    cells.push(((i as u16, j as u16), 'G'));
                }
            }
        }
        let start = Stacker::from_jstris_state(r.clone(), &cells, &[], p, None, &['O'; 6]);
        let mut visited = BTreeSet::new();
        let mut queue = vec![start];
        let mut out = BTreeSet::new();
        while let Some(s) = queue.pop() {
            let (_, y, x, d, _) = s.current_piece().unwrap();
            if !visited.insert((y, x, d.rem_euclid(4))) {
                continue;
            }
            let mut z = s.clone();
            let (_, dig) = z.hard_drop();
            if !z.is_top_out() && z.deadline() == [' '; 10] {
                let mut rows = vec![];
                for ((u, v), c) in z.matrix() {
                    if c == 'G' {
                        continue;
                    }
                    let i = u as usize - z.garbage_rows();
                    if rows.len() <= i {
                        rows.resize(i + 1, 0u16);
                    }
                    rows[i] |= 1 << v;
                }
                out.insert((dig, rows));
            }
            for k in "v2<>rl".chars() {
                let mut next = s.clone();
                if step(&mut next, k) {
                    queue.push(next);
                }
            }
        }
        println!("{}", serde_json::to_string(&out).unwrap());
    }
}
