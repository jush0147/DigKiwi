//! Separate ideal grounded upper bound and a strict straight-drop lower bound.
use block_stacker::Ruleset;
type Board = [u16; 32];
const FULL: u16 = 1023;

struct Tile {
    rows: [u16; 4],
    key: String,
    width: usize,
}
fn shapes(r: &Ruleset, p: char) -> Vec<Tile> {
    let mut tiles: Vec<Tile> = vec![];
    for (d, rot) in ["", ">", "2", "<"].iter().enumerate() {
        let coords: Vec<_> = r.coords(p, d as i32).collect();
        let low = coords.iter().map(|v| v.0).min().unwrap();
        for x in -3i16..10 {
            let mut rows = [0u16; 4];
            if coords
                .iter()
                .any(|&(_, j)| !(0..10).contains(&(j as i16 + x)))
            {
                continue;
            }
            for &(i, j) in &coords {
                rows[(i - low) as usize] |= 1 << (j as i16 + x);
            }
            if tiles.iter().any(|v| v.rows == rows) {
                continue;
            }
            let delta = x - r.spawn(p).1;
            let key = format!(
                "{}{}{}!",
                rot,
                "l".repeat((-delta).max(0) as usize),
                "r".repeat(delta.max(0) as usize)
            );
            let width = 1 + rows.iter().rposition(|&m| m != 0).unwrap();
            tiles.push(Tile { rows, key, width });
        }
    }
    tiles
}
fn valid(b: &Board, t: &Tile, y: usize) -> bool {
    (0..t.width).all(|i| b[y + i] & t.rows[i] == 0)
}
fn put(b: &Board, t: &Tile, y: usize) -> Board {
    let mut c = *b;
    for i in 0..t.width {
        c[y + i] |= t.rows[i];
    }
    let mut u = 1;
    for i in 1..32 {
        if c[i] != FULL {
            c[u] = c[i];
            u += 1;
        }
    }
    c[u..].fill(0);
    c
}
mod exact {
    #![allow(dead_code, unused_imports)]
    include!("../../native.rs");
    // Called only for the 404 ambiguity after a geometric success.
    pub fn command(
        a: &super::Board,
        b: &super::Board,
        g: usize,
        p: char,
        h: u8,
        dig: bool,
    ) -> Option<String> {
        assert!(a[10..].iter().all(|v| *v == 0) && b[10..].iter().all(|v| *v == 0));
        let r = Rc::new(Ruleset::jstris_180());
        let start = make(
            &r,
            a[1..10].try_into().unwrap(),
            &pad(h, g),
            None,
            p,
            &['O'; 5],
        );
        let mut q = vec![(start, String::new())];
        let mut seen = BTreeSet::new();
        let mut i = 0;
        while i < q.len() {
            let (s, path) = q[i].clone();
            i += 1;
            let (_, y, x, d, _) = s.current_piece().unwrap();
            if !seen.insert((y, x, d.rem_euclid(4))) {
                continue;
            }
            assert!(y < 50);
            let mut z = s.clone();
            let (_, dug) = z.hard_drop();
            if dug == dig as usize
                && z.matrix()
                    .all(|((i, _), _)| (i as usize) < 9 + z.garbage_rows())
                && cap(&z) == b[1..10]
            {
                return Some(format!("{path}!"));
            }
            for k in "lr><2v".chars() {
                let mut v = s.clone();
                if step(&mut v, k) {
                    q.push((v, format!("{path}{k}")));
                }
            }
        }
        None
    }
}
struct Search {
    exact: bool,
    tape: Vec<char>,
    source: Vec<Vec<Tile>>,
    hs: [usize; 3],
    relax: bool,
    attempts: usize,
    fork: Option<(usize, Box<Search>)>,
}
impl Search {
    fn get(
        &mut self,
        mut b: Board,
        g: usize,
        left: usize,
        i: usize,
        d: usize,
        n: usize,
    ) -> Option<String> {
        // At the requested cut both tails must succeed from the SAME prefix.
        if let Some((cut, _)) = &self.fork {
            if *cut == i {
                let (cut, mut other) = self.fork.take().unwrap();
                let answer = self.get(b, g, left, i, d, n).and_then(|path| {
                    other
                        .get(b, g, left, i, d, 8)
                        .map(|second| format!("{path}/{second}"))
                });
                self.fork = Some((cut, other));
                return answer;
            }
        }
        self.attempts += 1;
        if d == 3 {
            return Some(String::new());
        }
        let extra = n - i - (3 - d);
        let x = self.hs[d];
        b[0] = FULL ^ (1 << x);
        let top = b.iter().rposition(|&v| v != 0).unwrap();
        // No winning move can dig x while its cover is still present.
        if b[1] & (1 << x) != 0 && (FULL ^ b[1]).count_ones() as usize > 4 * extra {
            return None;
        }
        // A repeated hole forces a clear by the time of its second appearance.
        if d == 0 && self.hs[0] == self.hs[2] && (FULL ^ b[1]).count_ones() as usize > 6 + 4 * extra
        {
            return None;
        }
        // For any upcoming hole, all contiguous ordinary blockers above
        // it must disappear before that dig. Each intervening dig contributes
        // at most three ordinary cells. The remaining locks contribute four.
        for j in d..3 {
            let mut need = 0;
            for row in &b[1..] {
                if row & (1 << self.hs[j]) == 0 {
                    break;
                }
                need += (FULL ^ row).count_ones() as usize;
            }
            if need > 4 * extra + 3 * (j - d) {
                return None;
            }
        }
        for dig in [true, false] {
            if !dig && extra == 0 {
                break;
            }
            for (p, c, h) in [(i + 1, left, ""), (left, i + 1, "H")] {
                for j in 0..self.source[p].len() {
                    let t = &self.source[p][j];
                    if dig && t.rows[0] != 1 << x {
                        continue;
                    }
                    let mut y = top + 1;
                    if !self.relax {
                        while y > 0 && valid(&b, t, y - 1) {
                            y -= 1;
                        }
                        if dig != (y == 0) || y + t.width > 9 {
                            continue;
                        }
                        let next = put(&b, t, y);
                        if let Some(path) = self.get(next, g, c, i + 1, d + dig as usize, n) {
                            return Some(format!("{}{}{}", h, self.source[p][j].key, path));
                        }
                    } else {
                        for v in if dig { 0..=0 } else { 1..=y } {
                            let t = &self.source[p][j];
                            if !valid(&b, t, v) || (v > 0 && valid(&b, t, v - 1)) {
                                continue;
                            }
                            let next = put(&b, t, v);
                            let ng = if !self.exact {
                                g
                            } else if dig {
                                (g - 1).max(3)
                            } else if next[1..].iter().map(|v| v.count_ones()).sum::<u32>()
                                > b[1..].iter().map(|v| v.count_ones()).sum::<u32>()
                            {
                                9
                            } else {
                                g
                            };
                            if let Some(path) = self.get(next, ng, c, i + 1, d + dig as usize, n) {
                                if !self.exact {
                                    return Some(path);
                                }
                                if let Some(keys) =
                                    exact::command(&b, &next, g, self.tape[p], x as u8, dig)
                                {
                                    return Some(format!("{h}{keys}{path}"));
                                }
                            }
                        }
                    }
                }
            }
        }
        None
    }
}
fn main() {
    let r = Ruleset::jstris_180();
    let args: Vec<_> = std::env::args().collect();
    let t = &args[1];
    let n: usize = args[2].parse().unwrap();
    if t == "late" {
        assert!((2..=6).contains(&n));
        for relax in [false, true] {
            let new = |t: &str| Search {
                exact: false,
                tape: t.chars().collect(),
                hs: [9, 8, 9],
                source: t.chars().map(|p| shapes(&r, p)).collect(),
                relax,
                attempts: 0,
                fork: None,
            };
            let mut first = new("TIOSTZJI");
            first.fork = Some((n, Box::new(new("TIOSTZJZO"))));
            let result = first.get([0; 32], 4, 0, 0, 0, 7);
            assert_eq!(result.is_some(), n == 2);
            println!(
                "cut={n} relax={relax} result={result:?} visits={}+{}",
                first.attempts,
                first.fork.unwrap().1.attempts
            );
        }
        return;
    }
    assert!(n <= 8 && t.len() > n);
    let mut s = Search {
        exact: false,
        tape: t.chars().collect(),
        hs: [0; 3],
        source: t.chars().map(|p| shapes(&r, p)).collect(),
        relax: false,
        attempts: 0,
        fork: None,
    };
    let mut cnt = [0; 3];
    for x in 0..10 {
        if x == 8 {
            continue;
        }
        for y in 0..10 {
            if y == x {
                continue;
            }
            for z in 0..10 {
                if z == y {
                    continue;
                }
                let id = format!("{x}{y}{z}");
                if args.len() > 3 && !args[3..].contains(&id) {
                    continue;
                }
                s.hs = [x, y, z];
                s.relax = false;
                s.exact = false;
                if let Some(path) = s.get([0; 32], 4, 0, 0, 0, n) {
                    cnt[0] += 1;
                    println!("{id} witnessed {path}");
                } else {
                    s.relax = true;
                    if s.get([0; 32], 4, 0, 0, 0, n).is_none() {
                        cnt[1] += 1;
                        println!("{id} impossible");
                    } else {
                        if id == "404" && n == 5 && t == "TIOSTZJ" {
                            s.exact = true;
                            if let Some(path) = s.get([0; 32], 4, 0, 0, 0, n) {
                                cnt[0] += 1;
                                println!("{id} replay {path}");
                            } else {
                                cnt[1] += 1;
                                println!("{id} excluded");
                            }
                        } else {
                            cnt[2] += 1;
                            println!("{id} open");
                        }
                    }
                }
            }
        }
    }
    eprintln!("{t} n={n} counts={cnt:?} attempts={}", s.attempts);
}
