#![allow(dead_code, unused_imports)]
include!(concat!(env!("OUT_DIR"), "/closure.rs"));
use std::io::Write;
const P: &[u8] = b"IJLSTZ";
type Board = u32;

fn encode(b: &Cap) -> Board {
    assert!(highest(b) <= 3);
    (b[0] as u32) | ((b[1] as u32) << 10) | ((b[2] as u32) << 20)
}
fn decode(b: Board) -> Cap {
    cap(&[b as u16 & 1023, (b >> 10) as u16 & 1023, (b >> 20) as u16])
}

// Enumerate every single-foot placement, including those blocked in transit.
fn routes(shape: &Shape, b: &Cap, g: usize, all: bool) -> (Vec<(u8, Board, u8)>, bool) {
    let mut v = BTreeMap::new();
    for (r, cells) in shape.cells.iter().enumerate() {
        let &(low, x) = cells.iter().min().unwrap();
        if cells.iter().filter(|&&(y, _)| y == low).count() != 1 {
            continue;
        }
        for h in 0..10 {
            let u = Pos(-low, h - x, r as i32);
            if shape.guard(b, u) & (1 << h) == 0 {
                continue;
            }
            let t = encode(&shape.result(b, u).1);
            let direct = (1..=3).all(|y| shape.guard(b, Pos(u.0 + y, u.1, u.2)) != 0);
            *v.entry((h as u8, t)).or_insert(false) |= direct;
        }
    }
    let needs = all || v.values().any(|&x| !x);
    let mut legal = BTreeSet::new();
    if needs {
        let a = shape.reach(b, g, false);
        for ((d, z), m) in a.locks {
            if d {
                for h in 0..10 {
                    if (m >> h) & 1 != 0 {
                        legal.insert((h, encode(&z)));
                    }
                }
            }
        }
    }
    let mut edges = vec![];
    for ((h, t), direct) in v {
        let real = legal.remove(&(h, t));
        if needs && direct {
            assert!(real)
        }
        edges.push((h, t, if direct { 2 } else { real as u8 }));
    }
    assert!(legal.is_empty());
    (edges, needs)
}

fn main() {
    let lib = library();
    let all = std::env::args().any(|a| a == "all");
    let mut out = io::BufWriter::new(io::stdout().lock());
    let mut front = BTreeSet::from([(0u8, 0u32)]);
    for t in 0..6 {
        let mut next = BTreeSet::new();
        let mut count = [0; 3];
        let mut bfs = 0;
        for &(used, b) in &front {
            let board = decode(b);
            assert_eq!(used.count_ones() as usize, t);
            for (j, &p) in P.iter().enumerate() {
                if used >> j & 1 != 0 {
                    continue;
                }
                let (v, needed) = routes(&lib[&(p as char)], &board, 9 - t, all);
                bfs += needed as usize;
                write!(out, "{used} {b} {j}").unwrap();
                for (h, v, z) in v {
                    if t < 5 {
                        next.insert((used | (1 << j), v));
                    }
                    count[z as usize] += 1;
                    write!(out, " {h} {v} {z}").unwrap();
                }
                writeln!(out).unwrap();
            }
        }
        eprintln!(
            "depth {t} nodes {} searches {bfs} edge classes {:?}",
            front.len(),
            count
        );
        front = next;
    }
}
