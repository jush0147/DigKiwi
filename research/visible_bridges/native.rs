// Independent closure under actual Stacker commands. No shape emulation here.
use block_stacker::{Ruleset, Stacker};
use std::collections::{BTreeMap, BTreeSet, HashMap};
use std::rc::Rc;
type Cap = [u16; 9];
fn step(s: &mut Stacker, c: char) -> bool {
    match c {
        'H' => s.hold(),
        'l' => s.move_horizontal(-1),
        'r' => s.move_horizontal(1),
        '>' => s.rotate(1),
        '<' => s.rotate(-1),
        '2' => s.rotate(2),
        'v' => s.sonic_drop(),
        _ => panic!("unsupported input"),
    }
}
fn make(
    r: &Rc<Ruleset>,
    b: Cap,
    h: &[u8],
    hold: Option<char>,
    cur: char,
    tail: &[char],
) -> Stacker {
    let mut cells = vec![];
    let g = h.len() as u16;
    for (j, &x) in h.iter().enumerate() {
        for i in 0..10u16 {
            if i != x as u16 {
                cells.push(((g - 1 - j as u16, i), 'G'));
            }
        }
    }
    for (j, row) in b.iter().enumerate() {
        for i in 0..10u16 {
            if row >> i & 1 != 0 {
                cells.push(((g + j as u16, i), 'H'));
            }
        }
    }
    Stacker::from_jstris_state(r.clone(), &cells, &[], cur, hold, tail)
}
fn cap(s: &Stacker) -> Cap {
    let mut b = [0; 9];
    for ((i, j), c) in s.matrix() {
        if c != 'G' {
            b[i as usize - s.garbage_rows()] |= 1 << j;
        }
    }
    b
}
fn pad(h: u8, g: usize) -> Vec<u8> {
    (0..g).map(|i| (h + i as u8) % 10).collect()
}
fn native(r: &Rc<Ruleset>, b: Cap, h: u8, g: usize, p: char, dig: bool) -> BTreeMap<Cap, String> {
    let start = make(r, b, &pad(h, g), None, p, &['O'; 5]);
    let mut seen = BTreeSet::new();
    let mut done = BTreeSet::new();
    let mut queue = vec![(start, String::new())];
    let mut i = 0;
    let mut out = BTreeMap::new();
    while i < queue.len() {
        let (s, path) = queue[i].clone();
        i += 1;
        let (_, y, x, d, ghost) = s.current_piece().unwrap();
        assert!(y < 50);
        if !seen.insert((y, x, d.rem_euclid(4))) {
            continue;
        }
        if done.insert((ghost, x, d.rem_euclid(4))) {
            let mut z = s.clone();
            let (all, garb) = z.hard_drop();
            if (!dig && all == 0) || (dig && garb == 1) {
                assert!(!z.is_top_out());
                out.entry(cap(&z)).or_insert_with(|| format!("{path}!"));
            }
        }
        for k in "lr><2v".chars() {
            let mut next = s.clone();
            if step(&mut next, k) {
                queue.push((next, format!("{path}{k}")));
            }
        }
    }
    out
}
