#![allow(dead_code, unused_imports)]
include!(concat!(env!("OUT_DIR"), "/audit.rs"));

type Start = (usize, usize, usize, Vec<u16>, String, Vec<u8>, String);
type Action = (char, Vec<u16>);
type Path = (Vec<Action>, usize, Vec<(u8, u8)>);
type Root = (char, char, Vec<u16>, Vec<Path>);
#[derive(Default, Serialize)]
struct Cost {
    nodes: [u64; 6],
    closures: u64,
    prep: u64,
    tall: u64,
    upper: u64,
    term: u64,
    cells: u64,
}
struct Tree<'a> {
    lib: &'a Lib,
    hs: &'a [u8],
    queue: Vec<char>,
    us: Vec<char>,
    left: usize,
    cost: Cost,
    routes: Vec<Path>,
    moves: Vec<Action>,
    slow: bool,
}
fn direct(s: &Shape, b: &Cap, pos: Pos) -> bool {
    s.cells[pos.2 as usize].iter().all(|&(y, x)| {
        let i = (pos.0 + y - 1).max(0) as usize;
        b[i..].iter().all(|v| (v >> (pos.1 + x)) & 1 == 0)
    })
}
fn bits(mut m: Mask) -> impl Iterator<Item = u8> {
    std::iter::from_fn(move || {
        if m == 0 {
            None
        } else {
            let x = m.trailing_zeros() as u8;
            m &= m - 1;
            Some(x)
        }
    })
}
// Return exactly the projected successors for digs, without computing the
// general movement graph when every geometrically possible dig drops straight.
fn edges(
    s: &Shape,
    b: &Cap,
    g: usize,
    mask: Mask,
    allow_p: bool,
    upper: bool,
    slow: bool,
    cost: &mut Cost,
) -> Locks {
    if !allow_p && !slow || upper {
        let mut ans = Locks::new();
        let mut full = false;
        'outer: for r in 0..4 {
            let cells = &s.cells[r];
            let &(y, x) = cells.iter().min().unwrap();
            if cells.iter().filter(|v| v.0 == y).count() != 1 {
                continue;
            }
            for h in bits(mask & !b[0]) {
                let pos = Pos(-y, h as i16 - x, r as i32);
                if !s.ok(b, h, pos) {
                    continue;
                }
                if !upper && (highest(b) >= s.start(g).0 as usize || !direct(s, b, pos)) {
                    full = true;
                    break 'outer;
                }
                *ans.entry(s.result(b, pos)).or_default() |= 1 << h;
            }
        }
        if !full {
            return ans;
        }
    }
    cost.closures += 1;
    assert!(highest(b) + g <= 19);
    if slow {
        let mut ans = Locks::new();
        for h in bits(mask) {
            if !allow_p && (b[0] >> h) & 1 != 0 {
                continue;
            }
            for key in s.scalar(b, g, h, false).1.into_keys() {
                if allow_p || key.0 {
                    *ans.entry(key).or_default() |= 1 << h;
                }
            }
        }
        return ans;
    }
    s.reach(b, g, false).locks
}
impl Tree<'_> {
    fn save(&mut self, at: usize, high: bool, support: Vec<(u8, u8)>) {
        if support.is_empty() {
            return;
        }
        if high {
            self.cost.upper += 1;
            return;
        }
        self.cost.cells += support.len() as u64;
        self.routes.push((self.moves.clone(), at, support));
    }
    fn visit(
        &mut self,
        b: Cap,
        g: usize,
        held: char,
        d: usize,
        at: usize,
        x: u8,
        mask: Mask,
        high: bool,
    ) {
        let t = self.moves.len();
        self.cost.nodes[t] += 1;
        if t == 5 {
            assert_eq!(d, 4);
            let mut answers = [0u8; 10];
            let goal = mask;
            for p in std::iter::once(held).chain(self.us.iter().copied()) {
                if p != held
                    && answers
                        .iter()
                        .enumerate()
                        .all(|(j, &a)| goal >> j & 1 == 0 || a == self.full())
                {
                    break;
                }
                let opts = edges(
                    &self.lib[&p],
                    &b,
                    g,
                    goal,
                    false,
                    high,
                    self.slow,
                    &mut self.cost,
                );
                self.cost.term += 1;
                let m = if p == held {
                    self.full()
                } else {
                    1 << self.us.iter().position(|&a| a == p).unwrap()
                };
                for y in bits(goal & dig(&opts)) {
                    answers[y as usize] |= m
                }
            }
            let support = bits(mask)
                .filter_map(|y| {
                    let a = answers[y as usize];
                    (a > 0).then_some((10 * x + y, a))
                })
                .collect();
            self.save(at, high, support);
            return;
        }
        let spare = at == 5;
        assert_eq!(t, d + (!spare as usize));
        for (p, next) in choices(held, self.queue[t + 2]) {
            let e = edges(
                &self.lib[&p],
                &b,
                g,
                mask,
                spare,
                high,
                self.slow,
                &mut self.cost,
            );
            for ((dug, v), holes) in e {
                let ok = holes & mask;
                if ok == 0 || !dug && !spare {
                    continue;
                }
                self.moves.push((p, small(&v).to_vec()));
                if !dug {
                    self.cost.prep += 1;
                    let ng = advance(&b, &v, g, self.left - d);
                    let tall = ng + highest(&v) > 19;
                    self.cost.tall += tall as u64;
                    let start = self.cost.upper;
                    self.visit(v, ng, next, d, d, x, ok, tall);
                    if tall && self.cost.upper > start {
                        self.tall(&b, g, d, p, next, v, ng);
                    }
                } else if d == 4 {
                    assert!(spare);
                    let support = bits(ok).map(|y| (10 * x + y, self.full())).collect();
                    self.save(at, high, support);
                } else {
                    for h in bits(ok) {
                        let newx = if d == 3 { h } else { x };
                        let newmask = if d + 1 < self.hs.len() {
                            1 << self.hs[d + 1]
                        } else {
                            FULL ^ (1 << h)
                        };
                        self.visit(v, g - 1, next, d + 1, at, newx, newmask, high);
                    }
                }
                self.moves.pop();
            }
        }
    }
    fn full(&self) -> u8 {
        (1 << self.us.len()) - 1
    }
}
fn solve(data: Start, lib: &Lib, slow: bool) {
    let (id, k, left, b, w, hs, u) = data;
    let mut tree = Tree {
        lib,
        hs: &hs,
        queue: w.chars().collect(),
        us: u.chars().collect(),
        left,
        cost: Cost::default(),
        routes: vec![],
        moves: vec![],
        slow,
    };
    let b = cap(&b);
    let mut roots: Vec<Root> = vec![];
    let m = 1 << hs[0];
    for (p, next) in choices(tree.queue[0], tree.queue[1]) {
        let all = edges(&lib[&p], &b, hs.len(), m, true, false, slow, &mut tree.cost);
        for ((dug, v), holes) in all {
            if dug || m & holes == 0 || mass(&v) != mass(&b) + 4 {
                continue;
            }
            tree.visit(v, 9, next, 0, 5, 0, m, false);
            roots.push((
                p,
                next,
                small(&v).to_vec(),
                std::mem::take(&mut tree.routes),
            ));
        }
    }
    if hs.len() < 5 {
        assert_eq!(tree.cost.upper, 0)
    }
    println!(
        "{}",
        serde_json::to_string(&(id, k, u, roots, tree.cost)).unwrap()
    )
}
fn main() {
    let lib = library();
    let slow = std::env::args().nth(1).as_deref() == Some("slow");
    for line in io::stdin().lock().lines() {
        solve(serde_json::from_str(&line.unwrap()).unwrap(), &lib, slow)
    }
}

mod high;
