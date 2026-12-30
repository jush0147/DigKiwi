// Independent small-horizon enumerator for published #379 inputs.
// No C++ masks, results or lower bounds are read by this binary.
#![allow(dead_code, unused_imports)]
include!(concat!(env!("OUT_DIR"), "/audit.rs"));

#[derive(Copy, Clone, PartialEq, Eq)]
enum Mode {
    Drop,
    Rest,
    Air,
    Free,
    Static,
}
type Edges = BTreeSet<(bool, Cap)>;
fn inside(s: &Shape, u: Pos) -> bool {
    s.cells[u.2 as usize].iter().all(|&(y, _)| u.0 + y <= 6)
}
fn reach(s: &Shape, b: &Cap, g: usize, x: u8, mode: Mode, dig_only: bool) -> Edges {
    let mut edges = Edges::new();
    if dig_only {
        let any = s.cells.iter().enumerate().any(|(r, c)| {
            let &(y, j) = c.iter().min().unwrap();
            s.ok(b, x, Pos(-y, x as i16 - j, r as i32))
        });
        if !any {
            return edges;
        }
    }
    if mode == Mode::Static {
        for r in 0..4 {
            for y in -3..=6 {
                for col in -3..10 {
                    let u = Pos(y, col, r);
                    if inside(s, u) && s.ok(b, x, u) && !s.ok(b, x, Pos(y - 1, col, r)) {
                        edges.insert(s.result(b, u));
                    }
                }
            }
        }
        return edges;
    }
    let mut queue = vec![];
    let mut visited = [false; 45 * 64];
    let mut add = |q: &mut Vec<Pos>, u: Pos| {
        if !visited[index(u)] {
            visited[index(u)] = true;
            q.push(u);
        }
    };
    let restricted = mode == Mode::Drop || mode == Mode::Rest;
    if restricted {
        for r in 0..4 {
            for col in -3..10 {
                let u = Pos(10, col, r);
                if s.ok(b, x, u) {
                    let v = s.drop(b, x, u);
                    if inside(s, v) {
                        add(&mut queue, v)
                    }
                }
            }
        }
    } else {
        let start = s.start(g);
        assert!(s.ok(b, x, start));
        add(&mut queue, start);
    }
    let mut i = 0;
    while i < queue.len() {
        let u = queue[i];
        i += 1;
        let v = s.drop(b, x, u);
        if mode == Mode::Free || inside(s, v) {
            edges.insert(s.result(b, v));
        }
        if mode == Mode::Drop {
            continue;
        }
        if !restricted {
            add(&mut queue, v)
        }
        for k in 0..5 {
            if let Some(v) = s.apply(b, x, u, k) {
                if restricted {
                    // First valid kick consumes the turn. Test the six-row limit before falling.
                    if inside(s, v) {
                        add(&mut queue, s.drop(b, x, v))
                    }
                } else {
                    add(&mut queue, v)
                }
            }
        }
    }
    edges
}
fn solve(
    lib: &Lib,
    b: Cap,
    g: usize,
    left: usize,
    h: char,
    seq: &[char],
    holes: &[u8],
    mode: Mode,
) -> usize {
    let mut best = 4;
    for (p, next) in choices(h, seq[0]) {
        let forced = seq.len() == holes.len();
        for (dig, v) in reach(&lib[&p], &b, g, holes[0], mode, forced)
            .into_iter()
            .rev()
        {
            if !dig && forced {
                continue;
            }
            if dig && holes.len() == 1 {
                return 1;
            }
            let ng = if dig {
                (g - 1).max(3)
            } else {
                advance(&b, &v, g, left)
            };
            best = best.min(
                1 + solve(
                    lib,
                    v,
                    ng,
                    left - dig as usize,
                    next,
                    &seq[1..],
                    &holes[dig as usize..],
                    mode,
                ),
            );
            if best == holes.len() {
                return best;
            }
        }
    }
    best
}
// Project the spare away, retaining the nine ordered source pairs.
// Both remaining locks dig, hence all target cells are within the six-row cap.
fn projected(lib: &Lib, b: Cap, g: usize, w: &[char], t: u8, q: u8, mode: Mode) -> bool {
    for x in 0..3 {
        for (d, v) in reach(&lib[&w[x]], &b, g, t, mode, true) {
            if !d {
                continue;
            }
            for y in 0..4 {
                if x != y
                    && reach(&lib[&w[y]], &v, (g - 1).max(3), q, mode, true)
                        .iter()
                        .any(|&(d, _)| d)
                {
                    return true;
                }
            }
        }
    }
    false
}
fn main() {
    let lib = library();
    for line in io::stdin().lock().lines() {
        let (b, g, word, t, q, left): (Vec<u16>, usize, String, u8, u8, usize) =
            serde_json::from_str(&line.unwrap()).unwrap();
        let w: Vec<char> = word.chars().collect();
        assert!(left >= 8 && left >= g && b.len() <= 6 && w.len() == 4 && t != q);
        let ans = [Mode::Drop, Mode::Rest, Mode::Air, Mode::Free, Mode::Static]
            .map(|mode| solve(&lib, cap(&b), g, left, w[0], &w[1..], &[t, q], mode));
        let bare =
            [Mode::Drop, Mode::Static].map(|mode| projected(&lib, cap(&b), g, &w, t, q, mode));
        println!("{}", serde_json::to_string(&(ans, bare)).unwrap());
    }
}
