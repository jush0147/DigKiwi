//! Rank initial observations, never act. No Stacker, seed or source enters
//! rank(). Enumerate ways to dig on every one of six straight drops from
//! the first bag, retaining O. The bag's single missing piece is deducible.
//! The resulting static value is a proxy, not a claim about BC-4's actions.
use block_stacker::{Config, Ruleset, Stacker};
use blockfish::{
    ai::{fast::{color_to_idx, FastBoard, EMPTY_ROW}, Snapshot, SpatialValueModel},
    StackerExt,
};
use std::{convert::TryInto, io::{self, Read}, rc::Rc};

// Offsets (row above garbage, column relative to uncovered hole).
// The fourth cell fills that hole. Each orientation has a single lowest cell.
type Triple = [(u32, i32); 3];
const TIPS: [&[Triple]; 7] = [
    &[[(0, 0), (1, 0), (2, 0)]], // I
    &[],                         // O
    &[[(0, -1), (0, 0), (0, 1)], [(0, 0), (0, 1), (1, 0)], [(0, -1), (0, 0), (1, 0)]],
    &[[(0, -1), (0, 0), (1, -1)]], // S
    &[[(0, 0), (0, 1), (1, 1)]], // Z
    &[[(0, 0), (1, 0), (1, 1)], [(0, -2), (0, -1), (0, 0)]], // J
    &[[(0, 0), (1, -1), (1, 0)], [(0, 0), (0, 1), (0, 2)]], // L
];

#[derive(Clone, Copy, Default)]
struct Drop {
    cells: u64,
    blocked: u64,
}
type Table = [[[Drop; 3]; 10]; 7];

fn table() -> Table {
    let mut t = [[[Drop::default(); 3]; 10]; 7];
    for (p, tips) in TIPS.iter().enumerate() {
        for col in 0..10 {
            for (i, shape) in tips.iter().enumerate() {
                let mut cells = 0;
                for &(row, dx) in shape {
                    let x = col as i32 + dx;
                    if !(0..10).contains(&x) {
                        cells = 0;
                        break;
                    }
                    cells |= 1 << (row * 10 + x as u32);
                }
                let mut blocked = cells;
                for shift in [10, 20, 40] {
                    blocked |= blocked << shift;
                }
                t[p][col][i] = Drop { cells, blocked };
            }
        }
    }
    t
}

struct Opening<'a> {
    shapes: &'a Table,
    net: &'a SpatialValueModel,
    bag: [usize; 7],
    holes: [usize; 9],
    best: i64,
    exits: usize,
}

impl Opening<'_> {
    fn visit(&mut self, cap: u64, depth: usize, first: usize) {
        if depth == 6 {
            assert_eq!(first, 1);
            // 3 visible garbage lines remain. Use the whole residual
            // distribution as an availability mask, never the next bag.
            let mut b = FastBoard::empty();
            b.garbage_rows = 3;
            b.rows = 3;
            for i in 0..3 {
                b.data[i] = !(1 << self.holes[8-i]);
            }
            let mut above = cap;
            while above != 0 {
                b.data[b.rows as usize] = EMPTY_ROW | (above as u16 & 1023);
                b.rows += 1;
                above >>= 10;
            }
            self.exits += 1;
            let score = self.net.evaluate_board_with_bag(&b, 94, Some(1), 127);
            self.best = self.best.min(score);
            return;
        }
        let next = self.bag[depth + 1];
        for (piece, held) in [(first, next), (next, first)] {
            for d in self.shapes[piece][self.holes[depth]] {
                if d.cells == 0 || cap & d.blocked != 0 {
                    continue;
                }
                let mut child = cap | d.cells;
                // Only the three bottom rows can have changed.
                for r in (0..3).rev() {
                    let shift = 10*r;
                    if (child >> shift) & 1023 == 1023 {
                        child = (child & ((1 << shift) - 1)) | ((child >> (shift+10)) << shift);
                    }
                }
                self.visit(child, depth + 1, held);
            }
        }
    }
}

fn rank(snap: &Snapshot, shapes: &Table, net: &SpatialValueModel) -> (i64, usize) {
    assert_eq!(snap.queue.len(), 6);
    assert!(snap.hold.is_none());
    assert_eq!(snap.matrix.rows(), 9);
    let mut bag = [0; 7];
    let mut mask = 127u8;
    for (i, &piece) in snap.queue.iter().enumerate() {
        bag[i] = color_to_idx(piece);
        mask &= !(1 << bag[i]);
    }
    assert_eq!(mask.count_ones(), 1);
    bag[6] = mask.trailing_zeros() as usize;
    let mut holes = [0; 9];
    for i in 0..9 {
        holes[i] = (0..10).find(|&x| !snap.matrix.get((8-i as u16, x))).unwrap() as usize;
    }
    let mut s = Opening { shapes, net, bag, holes, best: i64::MAX, exits: 0 };
    s.visit(0, 0, bag[0]);
    (s.best, s.exits)
}

fn main() {
    let rules = Rc::new(Ruleset::jstris_180());
    let mut net = SpatialValueModel::load_from_file("models/spatial_bc4.txt").unwrap();
    net.prepare_fast();
    let shapes = table();
    let mut raw = Vec::new();
    io::stdin().read_to_end(&mut raw).unwrap();
    assert_eq!(raw.len() % 8, 0);
    let mut passed = Vec::new();
    for (i, bytes) in raw.chunks_exact(8).enumerate() {
        let mut cfg = Config::jstris_100l(Some(u64::from_le_bytes(bytes.try_into().unwrap())));
        cfg.jstris_first_bag = false;
        let snap = Stacker::new(rules.clone(), cfg).snapshot().unwrap();
        let (score, exits) = rank(&snap, &shapes, &net);
        if exits > 0 {
            passed.push((score, i, exits));
        }
    }
    passed.sort_unstable();
    println!("{}", serde_json::to_string(&(raw.len()/8, passed)).unwrap());
}
