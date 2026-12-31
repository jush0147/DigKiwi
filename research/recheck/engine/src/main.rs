//! Reads "hole nexthole row/row/..." (rows above the garbage, lowest first) and prints a hash and count of every landing of every piece,
//! using the engine's own peak, try_input and sonic_drop. The next garbage row down is real, so that "solid below" is tested too.
use blockfish::{shape, BasicMatrix, Color, Input, Orientation};
use std::{collections::{BTreeSet, HashSet}, convert::TryInto, io::BufRead};
fn main() {
    let table = shape::jstris_180();
    for line in std::io::stdin().lock().lines() {
        let line = line.unwrap(); let f: Vec<&str> = line.split(' ').collect();
        let (hole, next): (u16, u16) = (f[0].parse().unwrap(), f[1].parse().unwrap());
        let mut m = BasicMatrix::with_cols(10);
        let mut y = 0; let mut row = |v: u16| { for x in 0..10 { if v >> x & 1 == 1 { m.set((y, x)); } } y += 1; };
        for h in [next, hole] { row(1023 & !(1 << h)); }
        for r in f[2].split('/') { row(r.parse().unwrap()); }
        let mut out = String::new();
        for p in "IOTSZJL".chars() {
            let color: Color = p.try_into().unwrap(); let s = table.shape(color).unwrap();
            let mut todo = vec![]; let mut seen = HashSet::new(); let mut cells = BTreeSet::new();
            for r in Orientation::iter_all() { for j in s.valid_cols(r, 10) { todo.push((s.peak(&m, j, r), j, r)); } }
            while let Some(t) = todo.pop() {
                if !seen.insert((t.0, t.1, t.2 as u8)) { continue; }
                for i in [Input::Left, Input::Right, Input::CW, Input::CCW, Input::Rot180] { if let Some(u) = s.try_input(&m, t, i) { todo.push(s.sonic_drop(&m, u)); } }
                let mut b = BasicMatrix::with_cols(10); s.blit_to(&mut b, t);
                let mut c = vec![]; for y in 0..b.rows() { for x in 0..10 { if b.get((y, x)) { c.push((y as i32 - 2) * 10 + x as i32 + 20); } } }
                if c[3] < 130 { cells.insert(c); }
            }
            let mut h: u64 = 7; for c in &cells { for &x in c { h = h.wrapping_mul(1000003) ^ x as u64; } }
            out += &format!("{}:{:x} ", cells.len(), h);
        }
        println!("{}", out);
    }
}
