use super::*;

// A bit denotes one first lock. Never condition that lock on future holes.
type Bits = u64;
const HIGH: usize = 10;
#[derive(Clone)]
struct Many {
    cells: [[Bits; 10]; HIGH],
    live: Bits,
    saved: char,
}
fn pack(boards: &[Cap], saved: char) -> Many {
    assert!(boards.len() <= 64);
    let mut v = Many {
        cells: [[0; 10]; HIGH],
        live: 0,
        saved,
    };
    for (i, b) in boards.iter().enumerate() {
        assert!(highest(b) <= HIGH);
        v.live |= 1 << i;
        for (r, &x) in small(b).iter().enumerate() {
            for j in 0..10 {
                v.cells[r][j] |= (((x >> j) & 1) as Bits) << i
            }
        }
    }
    v
}
fn unpack(v: &Many, i: usize) -> Cap {
    let mut b = [0; 15];
    for (r, row) in v.cells.iter().enumerate() {
        for (j, x) in row.iter().enumerate() {
            b[r] |= (((x >> i) & 1) as u16) << j
        }
    }
    b
}
#[derive(Default, Serialize)]
struct Work {
    parents: u64,
    lanes: u64,
    cold_parents: u64,
    cold_lanes: u64,
    bfs: u64,
    partial: u64,
}
fn step(v: &Many, s: &Shape, g: usize, h: u8, next: char, out: &mut Vec<Many>, w: &mut Work) {
    // Keep one representative for each distinct translated footprint.
    let mut done = Vec::new();
    'pose: for r in 0..4 {
        let u = hole_pose(s, r, h);
        let mut cells = [(0usize, 0usize); 4];
        let mut live = v.live;
        let mut maybe = 0;
        let mut high = 0;
        for (i, &(dy, dx)) in s.cells[r].iter().enumerate() {
            let y = (u.0 + dy) as usize;
            let x = (u.1 + dx) as usize;
            if x >= 10 || (y == 0 && x != h as usize) {
                continue 'pose;
            }
            cells[i] = (y, x);
            if y > 0 {
                live &= !v.cells[y - 1][x];
                high = high.max(y);
            }
            if live == 0 {
                continue 'pose;
            }
            for a in &v.cells[y.saturating_sub(1)..] {
                maybe |= a[x]
            }
        }
        cells.sort();
        if done.contains(&cells) {
            continue;
        }
        done.push(cells);
        // If the spawn origin is not above the pile use full movement as well.
        for row in v.cells.iter().skip(s.start(g).0 as usize - 1) {
            for x in row {
                maybe |= x
            }
        }
        maybe &= live;
        while maybe != 0 {
            let i = maybe.trailing_zeros() as usize;
            maybe &= maybe - 1;
            let b = unpack(v, i);
            w.bfs += 1;
            let dst = s.result(&b, u);
            if s.reach(&b, g, false).locks.get(&dst).copied().unwrap_or(0) >> h & 1 == 0 {
                live &= !(1 << i)
            }
        }
        if live == 0 {
            continue;
        }
        let mut z = v.clone();
        z.live = live;
        z.saved = next;
        for (y, x) in cells {
            if y != 0 {
                z.cells[y - 1][x] |= live
            }
        }
        // Only rows touching new cells can clear. Move upper rows down in
        // selected lanes, topmost clearance first. Dead bits are don't-cares.
        for r in (0..high).rev() {
            let m = z.cells[r].iter().fold(live, |a, &x| a & x);
            if m == 0 {
                continue;
            }
            if m != live {
                w.partial += 1
            }
            for y in r..HIGH - 1 {
                for j in 0..10 {
                    z.cells[y][j] = (z.cells[y][j] & !m) | (z.cells[y + 1][j] & m)
                }
            }
            for x in &mut z.cells[HIGH - 1] {
                *x &= !m
            }
        }
        out.push(z)
    }
}

type Scalar = Vec<(usize, Cap, char)>;
struct Tree<'a> {
    lib: &'a Lib,
    cards: &'a [char],
    old: &'a [u8],
    mode: &'a str,
    work: Work,
    answers: Vec<(String, String)>,
}
impl Tree<'_> {
    fn run(&mut self, prefix: &mut String, t: &[Many], q: &Scalar) {
        let d = prefix.len();
        if d == 5 {
            return;
        }
        let cold = 9u64.pow((5 - (d + 1).max(self.old.len()).min(5)) as u32);
        for h in 0..10 {
            if d < self.old.len() {
                if self.old[d] != h {
                    continue;
                }
            } else if prefix.as_bytes()[d - 1] == 48 + h {
                continue;
            }
            let g = 9 - d;
            let mut nt = Vec::new();
            let mut nq = Vec::new();
            let mut a = 0;
            let mut b = 0;
            for v in t {
                self.work.parents += 1;
                self.work.lanes += u64::from(v.live.count_ones());
                self.work.cold_parents += cold;
                self.work.cold_lanes += cold * u64::from(v.live.count_ones());
                for (p, next) in choices(v.saved, self.cards[d]) {
                    step(v, &self.lib[&p], g, h, next, &mut nt, &mut self.work);
                }
            }
            for v in &nt {
                a |= v.live
            }
            if self.mode != "audit" {
                self.work.lanes += q.len() as u64;
            }
            for &(i, board, hold) in q {
                for (p, next) in choices(hold, self.cards[d]) {
                    let s = &self.lib[&p];
                    let options = if self.mode == "audit" {
                        s.scalar(&board, g, h, false)
                            .1
                            .into_keys()
                            .filter_map(|(dig, x)| dig.then_some(x))
                            .collect()
                    } else {
                        enumerate(s, &board, g, h, true, Legal)
                    };
                    for x in options {
                        b |= 1u64 << i;
                        nq.push((i, x, next));
                    }
                }
            }
            prefix.push((48 + h) as char);
            if self.mode == "audit" {
                assert_eq!(a, b, "{prefix}");
                let mut got = BTreeSet::new();
                for v in &nt {
                    let mut m = v.live;
                    while m != 0 {
                        let j = m.trailing_zeros() as usize;
                        m &= m - 1;
                        got.insert((j, unpack(v, j), v.saved));
                    }
                }
                assert_eq!(got, nq.iter().copied().collect(), "frontier {prefix}");
            }
            self.answers.push((prefix.clone(), format!("{:x}", a | b)));
            self.run(prefix, &nt, &nq);
            prefix.pop();
        }
    }
}

pub(super) fn trial(lib: &Lib, row: Row, mode: &str) {
    let (game, k, _, (b, w, holes), (after, actual, new)) = row;
    let cards = seq(&w);
    if cards[0] == '-' {
        return;
    }
    assert!(matches!(mode, "packed" | "scalar" | "audit" | "cold"));
    let g = holes.len();
    let before = cap(&b);
    let mut worlds = vec![holes.clone()];
    if mode == "cold" {
        for _ in g..5 {
            let mut next = vec![];
            for word in worlds {
                for h in 0..10 {
                    if word.last() != Some(&h) {
                        let mut v = word.clone();
                        v.push(h);
                        next.push(v);
                    }
                }
            }
            worlds = next;
        }
    }
    let mut groups = vec![];
    let mut hits = 0;
    assert_eq!(&w[2..], &actual[1..6]);
    for (p, saved) in choices(cards[0], cards[1]) {
        let s = &lib[&p];
        let roots: Vec<_> = enumerate(s, &before, g, holes[0], false, Legal)
            .into_iter()
            .filter(|u| mass(u) == mass(&before) + 4)
            .collect();
        if mode == "audit" {
            let mut checks = vec![];
            for ((dug, v), _) in s.scalar(&before, g, holes[0], false).1 {
                if !dug && mass(&v) == mass(&before) + 4 {
                    checks.push(v)
                }
            }
            assert_eq!(roots, checks);
        }
        for chunk in roots.chunks(64) {
            let id = chunk
                .iter()
                .position(|v| *v == cap(&after) && saved == actual.chars().next().unwrap());
            hits += id.is_some() as usize;
            let t = if mode != "scalar" && mode != "cold" {
                vec![pack(chunk, saved)]
            } else {
                vec![]
            };
            let q = if mode != "packed" {
                chunk
                    .iter()
                    .enumerate()
                    .map(|(i, v)| (i, *v, saved))
                    .collect()
            } else {
                vec![]
            };
            let mut tree = Tree {
                lib,
                cards: &cards[2..],
                old: &holes,
                mode,
                work: Work::default(),
                answers: vec![],
            };
            for world in &worlds {
                tree.old = world;
                tree.run(&mut String::new(), &t, &q);
            }
            if worlds.len() > 1 {
                tree.answers.sort();
                tree.answers.dedup();
            }
            groups.push((
                p,
                saved,
                chunk.iter().map(|v| small(v).to_vec()).collect::<Vec<_>>(),
                id,
                tree.answers,
                tree.work,
            ));
        }
    }
    assert_eq!(hits, 1);
    println!(
        "{}",
        serde_json::to_string(&(game, k, g, &new[..5], groups)).unwrap()
    )
}
