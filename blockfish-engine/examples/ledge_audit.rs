//! Offline comparison of the two real bitboard kernels with FastPlaceGen.
//! Counts distinct normalized locks separately from affected board/piece pairs.
use blockfish::ai::{
    fast::{FastBoard, FastPlaceGen, FastShapeTable},
    LandingAudit,
};
use serde::Serialize;
use std::io::{self, BufRead};

#[derive(Default, Serialize)]
struct Counts {
    pairs: u64,
    in_window: u64,
    omitted_i5: u64,
    above_cap: u64,
    fp: [u64; 2],
    missed: [u64; 2],
    pairs_missing: [u64; 2],
    missed_digs: [u64; 2],
    no_dig_instead: [u64; 2],
    recovered: [u64; 7],
}
struct Audit {
    fst: FastShapeTable,
    gen: FastPlaceGen,
    kernel: LandingAudit,
}

impl Audit {
    fn run(&mut self, c: &mut Counts, cap: u64, x: u16, p: usize) {
        let hole = 1u64 << x;
        let mut b = FastBoard::empty();
        b.garbage_rows = 1;
        b.rows = 1;
        b.data[0] = 1023 ^ hole as u16;
        for i in 0..6 {
            b.data[1 + i] = ((cap >> (10 * i)) & 1023) as u16;
            if b.data[1 + i] != 0 {
                b.rows = (2 + i) as u8;
            }
        }
        let mut moves = vec![];
        self.gen
            .generate_for_state(&self.fst, &b, Some(p as u8), None, &mut moves);
        let mut exact = [0u64; 4];
        for m in moves {
            let o = &self.fst.shapes[p].orients[m.tf.2 as usize];
            if m.norm_i + o.mat_rows as i16 > 7 {
                c.above_cap += 1;
            } else if m.norm_i >= 6 {
                assert_eq!((p, m.norm_i, o.mat_rows), (0, 6, 1));
                c.omitted_i5 += 1;
            } else {
                exact[o.local_mat_idx as usize] |= 1u64 << (m.norm_i * 10 + m.norm_j);
            }
        }
        c.pairs += 1;
        let two = self.kernel.compare(p, cap, hole);
        let mut digs = [false; 2];
        let mut missed = [false; 2];
        for r in 0..4 {
            c.in_window += exact[r].count_ones() as u64;
            c.recovered[p] += (two[1][r] & exact[r] & !two[0][r]).count_ones() as u64;
            for k in 0..2 {
                let v = two[k][r];
                let missing = exact[r] & !v;
                missed[k] |= missing != 0;
                c.fp[k] += (v & !exact[r]).count_ones() as u64;
                c.missed[k] += missing.count_ones() as u64;
                c.missed_digs[k] += (missing & 1023).count_ones() as u64;
                digs[k] |= v & 1023 != 0;
            }
        }
        for k in 0..2 {
            c.pairs_missing[k] += missed[k] as u64;
            c.no_dig_instead[k] += (!digs[k] && exact.iter().any(|m| m & 1023 != 0)) as u64;
        }
    }
}
// Same deterministic stress distribution as the Neon audit.
fn next(s: &mut u64) -> u64 {
    *s = s.wrapping_add(0x9e3779b97f4a7c15);
    let mut z = *s;
    z = (z ^ (z >> 30)).wrapping_mul(0xbf58476d1ce4e5b9);
    z = (z ^ (z >> 27)).wrapping_mul(0x94d049bb133111eb);
    z ^ (z >> 31)
}

fn main() {
    let fst = FastShapeTable::jstris_180();
    let kernel = LandingAudit::new(&fst);
    let mut a = Audit {
        fst,
        kernel,
        gen: FastPlaceGen::new(),
    };
    let mut c = Counts::default();
    match std::env::args().nth(1).as_deref() {
        Some("input") => {
            for line in io::stdin().lock().lines() {
                let (cap, x, p): (u64, u16, usize) = serde_json::from_str(&line.unwrap()).unwrap();
                a.run(&mut c, cap, x, p);
            }
        }
        mode => {
            let mut s = match mode {
                Some("extra") => 0xe765b9ff9473c02d,
                None => 0x20261218_deadbeef,
                _ => panic!("unknown input"),
            };
            for trial in 0..50000usize {
                let x = (next(&mut s) % 10) as u16;
                let mut cap = 0;
                for y in 0..(3 + trial % 4) {
                    let mut r = next(&mut s) & 1023;
                    if trial % 2 == 0 {
                        r |= next(&mut s) & 1023;
                    }
                    if r == 1023 {
                        r ^= 1 << (next(&mut s) % 10);
                    }
                    cap |= r << (10 * y);
                }
                for p in 0..7 {
                    a.run(&mut c, cap, x, p);
                }
            }
        }
    }
    println!("{}", serde_json::to_string_pretty(&c).unwrap());
}
