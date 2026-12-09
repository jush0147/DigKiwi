//! Enumerate the archived tail-7-5 entry in the simulator input graph.
use block_stacker::{Ruleset, Stacker};
use serde_json::{json, Value};
use std::{
    collections::{BTreeMap, HashSet, VecDeque},
    io,
    rc::Rc,
};
type Cells = [(i16, i16); 4];

fn locks(start: &Stacker) -> BTreeMap<Cells, Stacker> {
    let mut seen = HashSet::new();
    let mut queue = VecDeque::from([start.clone()]);
    let mut locks = BTreeMap::new();
    while let Some(s) = queue.pop_front() {
        let (p, y, x, r, ghost) = s.current_piece().unwrap();
        if !seen.insert((y, x, r.rem_euclid(4))) {
            continue;
        }
        let mut cells = [(0, 0); 4];
        for (i, (dy, dx)) in s.ruleset().coords(p, r).enumerate() {
            cells[i] = (ghost + dy as i16, x + dx as i16);
        }
        cells.sort_unstable();
        locks.entry(cells).or_insert_with(|| {
            let mut child = s.clone();
            child.hard_drop();
            assert!(!child.is_top_out());
            child
        });
        for op in 0..6 {
            let mut t = s.clone();
            let moved = match op {
                0 => t.move_horizontal(-1),
                1 => t.move_horizontal(1),
                2 => t.rotate(1),
                3 => t.rotate(-1),
                4 => t.rotate(2),
                _ => t.sonic_drop(),
            };
            if moved {
                queue.push_back(t);
            }
        }
    }
    locks
}

fn main() {
    let r: Value = serde_json::from_reader(io::stdin()).unwrap();
    let g = r["g"].as_u64().unwrap() as usize;
    let mut occ = Vec::new();
    for (y, row) in r["rows"].as_array().unwrap().iter().enumerate() {
        for x in 0..10 {
            if row.as_u64().unwrap() & (1 << x) != 0 {
                occ.push(((y as u16, x), if y < g { 'G' } else { 'T' }));
            }
        }
    }
    let ch = |v: &Value| v.as_str().unwrap().chars().next().unwrap();
    let q: Vec<_> = r["q"].as_array().unwrap().iter().map(ch).collect();
    assert!(r["deadline"]
        .as_array()
        .unwrap()
        .iter()
        .all(|v| ch(v) == ' '));
    let root = Stacker::from_jstris_state(
        Rc::new(Ruleset::jstris_180()),
        &occ,
        &[],
        ch(&r["cur"]),
        Some(ch(&r["hold"])),
        &q,
    );
    if std::env::args().nth(1).as_deref() == Some("children") {
        let mut out = vec![];
        for (_, s) in locks(&root) {
            let mut b = vec![0u16; 20];
            for ((y, x), _) in s.matrix() {
                b[y as usize] |= 1 << x;
            }
            while b.last() == Some(&0) {
                b.pop();
            }
            out.push((b, s.garbage_rows()));
        }
        println!("{}", json!(out));
        return;
    }
    let mut rows = vec![];
    for swap in [false, true] {
        let mut s = root.clone();
        if swap {
            s.hold();
        }
        let first = locks(&s);
        let mut n = 0;
        let mut distinct = 0;
        let mut min = usize::MAX;
        let mut max = 0;
        for state in first.values() {
            let mut h = state.clone();
            h.hold();
            let plain = locks(state).len();
            let count = plain + locks(&h).len();
            distinct += if state.held() == state.current_piece_type() {
                plain
            } else {
                count
            };
            min = min.min(count);
            max = max.max(count);
            n += count;
        }
        rows.push(json!({"piece":s.current_piece_type(),"first":first.len(),"two_inputs":n,"two_distinct_per_parent":distinct,"min_second":min,"max_second":max}));
    }
    let budgets: Value =
        serde_json::from_reader(std::fs::File::open("research/window_count/budgets.json").unwrap())
            .unwrap();
    let mut actual = root;
    let mut witness = vec![];
    for step in budgets[2]["geometry_witness"].as_array().unwrap() {
        if step[1] == 1 {
            assert!(actual.hold());
        }
        assert_eq!(actual.current_piece_type(), Some(ch(&step[0])));
        let target: Vec<u16> = serde_json::from_value(step[3].clone()).unwrap();
        let matched = locks(&actual).into_iter().find(|(_, b)| {
            let mut rows = vec![0u16; target.len()];
            for ((y, x), _) in b.matrix() {
                if y as usize >= rows.len() {
                    return false;
                }
                rows[y as usize] |= 1 << x;
            }
            rows == target && b.garbage_rows() == step[2].as_u64().unwrap() as usize
        });
        if let Some((cells, b)) = matched {
            witness.push(cells);
            actual = b;
        } else {
            break;
        }
    }
    assert_eq!(witness.len(), 7);
    assert_eq!(actual.garbage_rows(), 1);
    println!("{}", json!({"counts":rows,"verified_prefix":witness}));
}
