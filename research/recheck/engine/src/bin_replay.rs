//! replay N ROWS GAMES ANSWERS: replays every solution with the engine's own movement on a board with all garbage rows really there.
//! Checks the piece order, Hold (independent, first use included), that each landing is reachable, the height, and that the Nth hole is dug by the last piece.
use blockfish::{shape, BasicMatrix, Color, Input, Orientation};
use std::{collections::{HashMap, HashSet}, convert::TryInto, fs};
fn main() {
    let a: Vec<String> = std::env::args().collect(); let (n, rows): (usize, i32) = (a[1].parse().unwrap(), a[2].parse().unwrap());
    let games: HashMap<String, (Vec<char>, Vec<u16>)> = fs::read_to_string(&a[3]).unwrap().lines().map(|l| { let f: Vec<&str> = l.split(' ').collect(); (f[0].into(), (f[1].chars().collect(), f[2].bytes().map(|b| (b - 48) as u16).collect())) }).collect();
    let table = shape::jstris_180(); let (mut good, mut hold_first, mut kicked) = (0, 0, 0);
    for l in fs::read_to_string(&a[4]).unwrap().lines() {
        let f: Vec<&str> = l.split(' ').collect(); let least: i32 = f[1].parse().unwrap(); if least < 0 { continue; }
        let (q, holes) = &games[f[0]]; let deep = n + 3; let mut board: Vec<u16> = (0..deep).rev().map(|i| 1023 & !(1 << holes[i])).collect();
        let (mut cur, mut next, mut hold, mut dug) = (q[0], 1, None, 0); assert_eq!(f.len() as i32 - 5, least);
        for mv in &f[5..] {
            assert!(dug < n); let s = mv.trim_start_matches('h');
            if s.len() < mv.len() { let old = hold.replace(cur); cur = old.unwrap_or_else(|| { hold_first += 1; next += 1; q[next - 1] }); }
            let base = (deep - dug) as i32; let mut want: Vec<i32> = s.split(',').map(|x| x.parse::<i32>().unwrap() - 20 + base * 10).collect(); want.sort();
            assert!(want[3] / 10 < base + rows, "too high");
            let mut m = BasicMatrix::with_cols(10); for (y, r) in board.iter().enumerate() { for x in 0..10 { if r >> x & 1 == 1 { m.set((y as u16, x)); } } }
            let color: Color = cur.try_into().unwrap(); let sh = table.shape(color).unwrap(); let mut todo = vec![]; let mut seen = HashSet::new();
            for r in Orientation::iter_all() { for j in sh.valid_cols(r, 10) { todo.push((sh.peak(&m, j, r), j, r)); } } let drops: HashSet<_> = todo.iter().map(|t| (t.0, t.1, t.2 as u8)).collect();
            let mut found = 0;
            while let Some(t) = todo.pop() { if !seen.insert((t.0, t.1, t.2 as u8)) { continue; }
                let mut b = BasicMatrix::with_cols(10); sh.blit_to(&mut b, t); let mut c = vec![]; for y in 0..b.rows() { for x in 0..10 { if b.get((y, x)) { c.push(y as i32 * 10 + x as i32); } } }
                if c == want { found |= if drops.contains(&(t.0, t.1, t.2 as u8)) { 1 } else { 2 }; }
                for i in [Input::Left, Input::Right, Input::CW, Input::CCW, Input::Rot180] { if let Some(u) = sh.try_input(&m, t, i) { todo.push(sh.sonic_drop(&m, u)); } } }
            assert!(found > 0, "{} cannot reach {}", f[0], mv); kicked += (found == 2) as i32;
            for c in want { let (y, x) = ((c / 10) as usize, c % 10); while board.len() <= y { board.push(0); } assert!(board[y] >> x & 1 == 0); board[y] |= 1 << x; }
            let garbage = deep - dug; dug += board[..garbage].iter().filter(|&&r| r == 1023).count(); board.retain(|&r| r != 1023);
            cur = q[next]; next += 1;
        }
        assert_eq!(dug, n); good += 1;
    }
    println!("holes {} rows {}: {} solutions replayed; first Hold used in {}; {} landings need a slide or turn after falling", n, rows, good, hold_first, kicked);
}
