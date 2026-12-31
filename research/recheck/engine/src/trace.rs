//! trace PIECE HOLE NEXT ROWS CELLS: the engine's inputs from a drop to a landing, with the highest row the piece touches (rows counted above the garbage), before and after each fall.
use blockfish::{shape, BasicMatrix, Input, Orientation}; use std::{collections::{HashMap, VecDeque}, convert::TryInto};
fn main() {
    let a: Vec<String> = std::env::args().collect(); let mut m = BasicMatrix::with_cols(10); let mut y = 0;
    let mut row = |v: u16| { for x in 0..10 { if v >> x & 1 == 1 { m.set((y, x)); } } y += 1; }; for i in [3, 2] { row(1023 & !(1 << a[i].parse::<u16>().unwrap())); } for r in a[4].split('/') { row(r.parse().unwrap()); }
    let mut want: Vec<i32> = a[5].split(',').map(|x| x.parse().unwrap()).collect(); want.sort(); let t = shape::jstris_180(); let s = t.shape(a[1].chars().next().unwrap().try_into().unwrap()).unwrap();
    let cells = |t| { let mut b = BasicMatrix::with_cols(10); s.blit_to(&mut b, t); let mut c = vec![]; for y in 0..b.rows() { for x in 0..10 { if b.get((y, x)) { c.push(y as i32 * 10 + x as i32); } } } c };
    let mut from: HashMap<(i16, i16, u8), Option<((i16, i16, Orientation), Input, i32)>> = HashMap::new(); let mut q = VecDeque::new();
    for r in Orientation::iter_all() { for j in s.valid_cols(r, 10) { let u = (s.peak(&m, j, r), j, r); if from.insert((u.0, u.1, r as u8), None).is_none() { q.push_back(u); } } }
    while let Some(u) = q.pop_front() {
        if cells(u) == want { let mut u = u; loop { println!("{:?} cells {:?}", u.2, cells(u)); match from[&(u.0, u.1, u.2 as u8)] { None => { println!("dropped here"); return; } Some((p, i, top)) => { println!("  by {:?}, its highest row right after the turn {}", i, top); u = p; } } } }
        for i in [Input::Left, Input::Right, Input::CW, Input::CCW, Input::Rot180] { if let Some(v) = s.try_input(&m, u, i) { let top = cells(v)[3] / 10 - 2; let v = s.sonic_drop(&m, v); from.entry((v.0, v.1, v.2 as u8)).or_insert_with(|| { q.push_back(v); Some((u, i, top)) }); } }
    }
    println!("not reachable");
}
