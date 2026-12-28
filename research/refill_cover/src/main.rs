#![allow(dead_code, unused_imports)]
include!(concat!(env!("OUT_DIR"), "/closure.rs"));
use std::io::Write;
const P: &[u8] = b"IJLSTZ";
fn encode(b: &Cap) -> u64 {
    assert!(highest(b) <= 5);
    b[..5].iter().rev().fold(0, |v, &r| (v << 10) | r as u64)
}
fn decode(b: u64) -> Cap {
    let mut c = [0; 15];
    for (i, x) in c[..5].iter_mut().enumerate() {
        *x = ((b >> (i * 10)) & 1023) as u16
    }
    assert_eq!(encode(&c), b);
    c
}
fn main() {
    let lib = library();
    let mut out = io::BufWriter::new(io::stdout().lock());
    let cmd = std::env::args().nth(1).unwrap();
    let mut cnt = 0;
    for line in io::stdin().lock().lines() {
        let z: Vec<u64> = line
            .unwrap()
            .split_whitespace()
            .map(|v| v.parse().unwrap())
            .collect();
        let b = decode(z[0]);
        if cmd == "place" {
            for ((d, v), m) in lib[&'O'].reach(&b, 3, false).locks {
                assert!(!d && m == 1023);
                let v = encode(&v);
                if v.count_ones() == z[0].count_ones() + 4 {
                    writeln!(out, "{} {} {}", z[0], z[1], v).unwrap();
                    cnt += 1
                }
            }
        } else {
            let p = P[z[1] as usize] as char;
            let g = z[2] as usize;
            write!(out, "{} {} {}", z[0], z[1], g).unwrap();
            for ((d, v), m) in lib[&p].reach(&b, g, false).locks {
                if d {
                    write!(out, " {} {}", m, encode(&v)).unwrap()
                }
            }
            writeln!(out).unwrap();
            cnt += 1;
        }
    }
    eprintln!("{cmd} rows {cnt}");
}
