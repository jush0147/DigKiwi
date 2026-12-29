//! Prove one or many linear objectives from the T catalog alone.
use super::*;

type Point = (u64, u64);
type Id = usize;
type Atom = (Id, u8);
type Subset = (Id, Pair);
type Step = (char, bool, Vec<u16>, usize, char);
#[derive(Default)]
struct Cell {
    rows: Vec<usize>,
    actions: Vec<(usize, usize)>, // physical step id, number of variable holes revealed
    lo: Pair,
    hi: Pair,
    tests: Option<Collect>,
    word: usize,
    s: usize,
}
struct Inputs {
    rows: Vec<Row>,
    words: Vec<[char; 4]>,
    cells: Vec<Cell>,
}

fn f(i: usize) -> u64 {
    if i == 0 || i == 9 {
        16
    } else {
        34
    }
}
fn mass(s: usize, m: Pair) -> u64 {
    let t_edge = 1023 | (1023u128 << 90);
    let q_edge = by_y(513);
    let block = |a: Pair| 2 * a.count_ones() as u64 - (a & q_edge).count_ones() as u64;
    f(s) * (16 * block(m & t_edge) + 34 * block(m & !t_edge))
}

fn inputs() -> Inputs {
    let rows: Vec<Row> = io::stdin()
        .lock()
        .lines()
        .map(|s| serde_json::from_str(&s.unwrap()).unwrap())
        .collect();
    let mut words = vec![];
    for u in "JOSZ".chars() {
        for v in "JOSZ".chars().filter(|&v| v != u) {
            for w in "JOSZ".chars().filter(|&w| w != u && w != v) {
                words.push(['I', u, v, w]);
            }
        }
    }
    let mut ids: BTreeMap<Step, usize> = BTreeMap::new();
    let mut map: BTreeMap<(Vec<(usize, usize)>, usize, usize), usize> = BTreeMap::new();
    let mut cells = Vec::new();
    for (j, (_, s, p, table)) in rows.iter().enumerate() {
        let mut acts = vec![];
        let mut d = 0;
        for a in p {
            d += a.1 as usize;
            let hi = (d + a.3 - 4).min(3);
            let n = ids.len();
            let id = *ids.entry(a.clone()).or_insert(n);
            acts.push((id, hi));
            if acts.len() >= 3 && hi == 3 {
                break;
            }
        }
        assert!(acts.len() >= 3 && acts.last().unwrap().1 == 3);
        for w in 0..24 {
            let allow = table[w / 2][0] & !*s;
            if allow == 0 {
                continue;
            }
            let ss = s.trailing_zeros() as usize;
            let k = *map.entry((acts.clone(), w, ss)).or_insert_with(|| {
                cells.push(Cell {
                    word: w,
                    s: ss,
                    actions: acts.clone(),
                    ..Default::default()
                });
                cells.len() - 1
            });
            cells[k].hi |= lift(allow);
            cells[k].rows.push(j);
        }
    }
    Inputs { rows, words, cells }
}

enum Node {
    Terminal(Vec<Subset>),
    Choice {
        best: usize,
        options: Vec<Vec<Node>>,
    },
}
fn plus(p: Point, q: Point) -> Point {
    (p.0 + q.0, p.1 + q.1)
}
fn price(p: Point, (a, b): Point) -> (u64, u64, u64) {
    (a * p.0 + b * p.1, p.1, p.0)
}
impl Node {
    fn build(cells: &[Cell], items: Vec<Atom>, d: usize) -> Self {
        if d == cells[items[0].0].actions.len() {
            let mut z = BTreeMap::new();
            for (i, tq) in items {
                assert_eq!(cells[i].actions.len(), d);
                *z.entry(i).or_insert(0) |= 1u128 << tq;
            }
            return Node::Terminal(z.into_iter().collect());
        }
        // Split on action before splitting by newly observed signals.
        let mut map = BTreeMap::<_, BTreeMap<_, Vec<_>>>::new();
        for (i, tq) in items {
            let c = &cells[i];
            let (k, h) = c.actions[d];
            let w = c.word / [6, 2, 1][d.min(2)];
            // All information visible: the union of successful histories
            // per world can be counted in one terminal.
            let obs = if c.actions.len() == d + 1 {
                (0, 0, 0, 0)
            } else {
                (
                    w,
                    if h >= 1 { c.s } else { 0 },
                    if h >= 2 { tq / 10 } else { 0 },
                    // A refill may show Q before the third new source W (#344).
                    if h >= 3 { tq % 10 } else { 0 },
                )
            };
            map.entry(k)
                .or_default()
                .entry(obs)
                .or_default()
                .push((i, tq));
        }
        let options = map
            .into_values()
            .map(|a| {
                a.into_values()
                    .map(|v| Self::build(cells, v, d + 1))
                    .collect()
            })
            .collect();
        Node::Choice { best: 0, options }
    }
    fn optimize(
        &mut self,
        cells: &[Cell],
        ab: Point,
        upper: bool,
        charges: Option<(&[Pair], u64)>,
        ban: Option<usize>,
    ) -> Point {
        match self {
            Node::Terminal(parts) => {
                let mut pts = (0, 0);
                for &(k, b) in parts.iter() {
                    let c = &cells[k];
                    let a = b & if upper { c.hi } else { c.lo };
                    if let Some((s, k)) = charges {
                        let b = a & !s[c.word * 10 + c.s];
                        pts = plus(
                            pts,
                            ((k - 1) * b.count_ones() as u64, (k - 1) * mass(c.s, b)),
                        );
                    }
                    pts = plus(pts, (a.count_ones() as u64, mass(c.s, a)));
                }
                pts
            }
            Node::Choice { best, options } => {
                let mut pts = (0, 0);
                *best = 0;
                for (i, a) in options.iter_mut().enumerate() {
                    if Some(i) == ban {
                        continue;
                    }
                    let v = a
                        .iter_mut()
                        .map(|t| t.optimize(cells, ab, upper, charges, None))
                        .fold((0, 0), plus);
                    if price(v, ab) > price(pts, ab) {
                        *best = i;
                        pts = v;
                    }
                }
                pts
            }
        }
    }
    fn request(&self, cells: &[Cell], ask: &mut Vec<Subset>) {
        match self {
            Node::Terminal(z) => {
                for &(k, b) in z {
                    let c = &cells[k];
                    let want = b & c.hi & !c.lo;
                    if want != 0 {
                        ask.push((k, want));
                    }
                }
            }
            Node::Choice { options, best } => {
                for a in &options[*best] {
                    a.request(cells, ask)
                }
            }
        }
    }
}

struct Game {
    x: Inputs,
    root: Node,
    engine: Solver,
    wait: bool,
    stage: bool,
    rounds: usize,
}
impl Game {
    fn refine(&mut self, ask: Vec<Subset>) {
        let fresh_only = self.stage && ask.iter().any(|&(id, _)| self.x.cells[id].tests.is_none());
        for (id, m) in ask {
            if !fresh_only || self.x.cells[id].tests.is_none() {
                self.demand(id, m);
            }
        }
    }
    fn demand(&mut self, id: usize, mask: Pair) {
        let c = &mut self.x.cells[id];
        let engine = &mut self.engine;
        let prev = (c.lo, c.hi);
        let fresh = c.tests.is_none();
        if fresh {
            let mut ar = Collect::default();
            for &j in &c.rows {
                let (_, s, p, m) = &self.x.rows[j];
                let (_, _, b, g, h) = p.last().unwrap();
                let a = m[c.word / 2][0] & !*s;
                engine.c.words += 1;
                engine.both(
                    &mut ar,
                    cap(b),
                    *g,
                    *h,
                    &self.x.words[c.word][p.len() - 5..],
                    a,
                );
            }
            c.lo = ar.lower.iter().fold(0, |x, y| x | y);
            c.hi = ar.higher.iter().fold(0, |x, y| x | y);
            ar.tests.retain(|t| t.mask & !c.lo != 0);
            for t in ar.tests.iter_mut() {
                t.k = 0;
            }
            ar.tests.shrink_to_fit();
            c.tests = Some(ar);
        }
        let want = mask & c.hi & !c.lo;
        let exact = if fresh && self.wait { 0 } else { want };
        if exact != 0 {
            let ar = c.tests.as_mut().unwrap();
            ar.lower = [c.lo, 0, 0];
            c.lo = engine.resolve(ar, exact)[0];
            c.hi = (c.hi & !exact) | c.lo;
            ar.tests.retain(|t| t.mask & c.hi & !c.lo != 0);
        }
        assert!(prev.0 & !c.lo == 0 && c.lo & !c.hi == 0 && c.hi & !prev.1 == 0);
        println!(
            "{}",
            serde_json::json!([
                "ask",
                self.rounds,
                id,
                c.rows[0],
                c.word,
                format!("{mask:x}"),
                format!("{exact:x}"),
                format!("{:x}", c.lo),
                format!("{:x}", c.hi)
            ])
        );
    }
    fn vertex(&mut self, ab: Point) -> Point {
        loop {
            let down = self.root.optimize(&self.x.cells, ab, false, None, None);
            let up = self.root.optimize(&self.x.cells, ab, true, None, None);
            assert!(price(down, ab) <= price(up, ab));
            let mut ask = vec![];
            if down != up {
                self.root.request(&self.x.cells, &mut ask);
                assert!(!ask.is_empty());
            }
            self.rounds += 1;
            let c = &self.engine.c;
            println!(
                "{}",
                serde_json::json!([
                    "bound",
                    self.rounds,
                    ab,
                    down,
                    up,
                    ask.len(),
                    c.early,
                    c.late_t,
                    c.late_q
                ])
            );
            if down == up {
                return up;
            }
            self.refine(ask);
        }
    }
    fn hull(&mut self, p: Point, r: Point, out: &mut Vec<Point>) {
        if p == r {
            return;
        }
        assert!(p.0 > r.0 && p.1 < r.1);
        let ab = (r.1 - p.1, p.0 - r.0);
        let z = self.vertex(ab);
        if price(z, ab).0 > price(p, ab).0 {
            self.hull(p, z, out);
            self.hull(z, r, out);
        } else {
            assert_eq!(price(z, ab).0, price(r, ab).0);
            out.push(r);
        }
    }
}
pub(super) fn run(engine: Solver, args: &[String]) {
    let x = inputs();
    let mut active = vec![];
    for (id, c) in x.cells.iter().enumerate() {
        let mut m = c.hi;
        while m != 0 {
            active.push((id, m.trailing_zeros() as u8));
            m &= m - 1;
        }
    }
    let root = Node::build(&x.cells, active, 0);
    let mut game = Game {
        x,
        root,
        engine,
        wait: args.iter().any(|a| a == "wait" || a == "stage"),
        stage: args.iter().any(|a| a == "stage"),
        rounds: 0,
    };
    let mut out = vec![];
    match args[0].as_str() {
        "first" => game.first(args[1].parse().unwrap(), args[2].parse().unwrap()),
        "uniform" => out.push(game.vertex((1, 0))),
        "rounded" => out.push(game.vertex((0, 1))),
        "both" | "curve" => {
            let p = game.vertex((1, 0));
            let q = game.vertex((0, 1));
            out.push(p);
            if args[0] == "curve" {
                game.hull(p, q, &mut out);
            } else {
                out.push(q);
            }
        }
        _ => panic!("expected uniform, rounded, both or curve"),
    }
    let c = &game.engine.c;
    println!(
        "{}",
        serde_json::json!(["result", out, c.early, c.late_t, c.late_q, c.words])
    );
}
impl Node {
    fn supported(&self, cells: &[Cell], out: &mut [Pair]) {
        match self {
            Node::Choice { best, options } => {
                for a in &options[*best] {
                    a.supported(cells, out);
                }
            }
            Node::Terminal(z) => {
                for &(id, b) in z {
                    let c = &cells[id];
                    let m = c.lo & b;
                    let x = &mut out[c.word * 10 + c.s];
                    assert_eq!(*x & m, 0);
                    *x |= m;
                }
            }
        }
    }
}
impl Game {
    // Explore the current upper policy for a few steps. Commit to a
    // single executable lower strategy. Then query ONLY rival branches.
    fn first(&mut self, spread: u64, rounds: usize) {
        for _ in 0..rounds {
            let p = self.root.optimize(&self.x.cells, (1, 0), true, None, None);
            let mut ask = vec![];
            self.root.request(&self.x.cells, &mut ask);
            self.rounds += 1;
            println!("{}", serde_json::json!(["seed", self.rounds, p, ask.len()]));
            self.refine(ask);
        }
        let p = self.root.optimize(&self.x.cells, (0, 1), false, None, None);
        let mut supp = [0; 240];
        self.root.supported(&self.x.cells, &mut supp);
        let first = match self.root {
            Node::Choice { best, .. } => best,
            _ => unreachable!(),
        };
        let mut check = (0, 0);
        for (i, &bits) in supp.iter().enumerate() {
            if bits != 0 {
                check = plus(check, (bits.count_ones() as u64, mass(i % 10, bits)));
                println!("{}", serde_json::json!(["support", i, format!("{bits:x}")]));
            }
        }
        assert_eq!(check, p);
        println!("{}", serde_json::json!(["commit", first, p, spread]));
        for ab in [(1, 0), (0, 1)] {
            loop {
                let q =
                    self.root
                        .optimize(&self.x.cells, ab, true, Some((&supp, spread)), Some(first));
                let mut ask = vec![];
                let win = price(p, ab).0 > price(q, ab).0;
                if !win {
                    self.root.request(&self.x.cells, &mut ask);
                }
                self.rounds += 1;
                let c = &self.engine.c;
                println!(
                    "{}",
                    serde_json::json!([
                        "rival",
                        self.rounds,
                        ab,
                        p,
                        q,
                        ask.len(),
                        c.early,
                        c.late_t,
                        c.late_q
                    ])
                );
                if win {
                    break;
                }
                if ask.is_empty() {
                    println!("[\"insufficient\"]");
                    return;
                }
                self.refine(ask);
            }
        }
        println!("[\"strict\"]");
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    // Two different third locks. They are compatible iff lock two has
    // already distinguished the inputs. On the same U,V branch, W is hidden.
    fn toy(h: usize, w: usize, q: u8) -> Point {
        let cell = |word, col, act| {
            let mask = 1u128 << col;
            Cell {
                word,
                s: 3,
                lo: mask,
                hi: mask,
                actions: vec![(0, 1), (1, h), (act, 3)],
                ..Cell::default()
            }
        };
        let cells = [cell(0, 1u8, 2), cell(w, q, 3)];
        let mut root = Node::build(&cells, vec![(0, 1), (1, q)], 0);
        root.optimize(&cells, (1, 0), true, None, None)
    }
    #[test]
    fn q_is_visible_even_while_w_is_not() {
        assert_eq!(toy(3, 0, 4).0, 2);
        assert_eq!(toy(2, 0, 4).0, 1);
        assert_eq!(toy(3, 1, 1).0, 1);
        assert_eq!(toy(3, 2, 1).0, 2);
    }
}
