// Adapted from exit_choice/src/bin/confirm.rs. Stop expansion on contact
// when asked, retaining the hard drop itself in both modes.
#![allow(dead_code, unused_imports)]
include!("../../../visible_bridges/native.rs");
use std::io::{self, BufRead};
fn main() {
    let r = Rc::new(Ruleset::jstris_180());
    for line in io::stdin().lock().lines() {
        let (b, h, p, first): (Vec<u16>, Vec<u8>, char, bool) =
            serde_json::from_str(&line.unwrap()).unwrap();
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
        if let Some(keys) = std::env::args().nth(1) {
            let mut s = start;
            let mut out = vec![];
            for k in keys.chars() {
                if k != '!' {
                    assert!(step(&mut s, k))
                }
                let (_, y, x, d, shadow) = s.current_piece().unwrap();
                let row = if k == '!' { shadow } else { y };
                let cells: Vec<_> = r
                    .coords(p, d)
                    .map(|(i, j)| (row + i as i16 + 1 - h.len() as i16, x + j as i16))
                    .collect();
                out.push((k, d.rem_euclid(4), cells));
            }
            println!("{}", serde_json::to_string(&out).unwrap());
            continue;
        }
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
            if first
                && r.coords(p, d)
                    .any(|(off, _)| y + off as i16 == h.len() as i16 - 1)
            {
                assert_eq!(dig, 1);
                continue;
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
