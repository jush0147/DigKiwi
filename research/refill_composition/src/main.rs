//! Read the old histories, enumerate every short finish and project extensions onto T.
//! Masks [all, no extra return after S, immediate]. A Z at G=9 isn't a return.
#![allow(dead_code, unused_imports)]
include!(concat!(env!("OUT_DIR"), "/audit.rs"));
type Answer3 = [u16; 3];

struct Search {
    lib: Lib,
    moves: HashMap<(Cap, usize, char), Rc<Locks>>,
    last: HashMap<(Cap, usize, char), u16>,
    tails: HashMap<(Cap, usize, char, Vec<char>), Answer3>,
    audit: bool,
    calls: usize,
    tested: usize,
}
impl Search {
    fn expand(&mut self, b: Cap, g: usize, p: char) -> Locks {
        assert!(highest(&b) <= 10 && (3..=9).contains(&g));
        self.calls += 1;
        let s = &self.lib[&p];
        let z = s.reach(&b, g, false).locks;
        if self.audit {
            assert_eq!(z, scalar_locks(s, &b, g))
        }
        z
    }
    fn get(&mut self, b: Cap, g: usize, p: char) -> Rc<Locks> {
        if let Some(z) = self.moves.get(&(b, g, p)) {
            return z.clone();
        }
        let z = Rc::new(self.expand(b, g, p));
        self.moves.insert((b, g, p), z.clone());
        z
    }
    fn finish(&mut self, b: Cap, g: usize, p: char) -> u16 {
        if let Some(&m) = self.last.get(&(b, g, p)) {
            return m;
        }
        self.tested += 1;
        let mut possible = 0;
        for c in &self.lib[&p].cells {
            let &(y, x) = c.iter().min().unwrap();
            if c.iter().filter(|(r, _)| *r == y).count() != 1 {
                continue;
            }
            for j in 0..10 {
                if c.iter().all(|&(r, k)| {
                    let l = k - x + j;
                    (0..10).contains(&l) && (r == y || b[(r - y - 1) as usize] >> l & 1 == 0)
                }) {
                    possible |= 1 << j
                }
            }
        }
        let m = if possible == 0 && !self.audit {
            0
        } else {
            dig(&self.expand(b, g, p))
        };
        assert_eq!(m & !possible, 0);
        self.last.insert((b, g, p), m);
        m
    }
    fn tail(&mut self, b: Cap, g: usize, h: char, q: &[char]) -> Answer3 {
        if q.len() == 1 {
            let mut m = 0;
            for (p, _) in choices(h, q[0]) {
                m |= self.finish(b, g, p)
            }
            return [m; 3];
        }
        let key = (b, g, h, q.to_vec());
        if let Some(&m) = self.tails.get(&key) {
            return m;
        }
        let mut out = [0; 3];
        for (p, t) in choices(h, q[0]) {
            for (&(d, v), &m) in self.get(b, g, p).iter() {
                if d {
                    for a in &mut out {
                        *a |= m
                    }
                } else {
                    let ng = advance(&b, &v, g, 55);
                    if m & !out[0] == 0 && (ng > g || m & !out[1] == 0) {
                        continue;
                    }
                    let z = self.tail(v, ng, t, &q[1..]);
                    out[0] |= m & z[0];
                    if ng == g {
                        out[1] |= m & z[1]
                    }
                }
            }
        }
        self.tails.insert(key, out);
        out
    }
    fn visit(&mut self, e: usize, path: &mut Hist, d: usize, mask: u16) {
        let (_, _, rows, g, h) = path.last().unwrap();
        let (b, g, h) = (cap(rows), *g, *h);
        let n = path.len();
        if d == 5 {
            assert!(n == 5 || n == 6);
            let mut words = vec![];
            for u in "JOSZ".chars() {
                for v in "JOSZ".chars() {
                    if u == v {
                        continue;
                    }
                    let z = self.tail(b, g, h, &['I', u, v][n - 5..]);
                    words.push(z);
                }
            }
            println!("{}", serde_json::json!([e, mask, path, words]));
            return;
        }
        let c = "LSJILTI".as_bytes()[n + 1] as char;
        for (p, t) in choices(h, c) {
            for (&(dug, v), &m) in self.get(b, g, p).iter() {
                if !dug && n > d {
                    continue;
                }
                let next = if d == 3 {
                    if m & 4 == 0 {
                        continue;
                    }
                    mask
                } else {
                    m & mask
                };
                if next == 0 {
                    continue;
                }
                let ng = if dug {
                    (g - 1).max(3)
                } else {
                    advance(&b, &v, g, 60 - d)
                };
                path.push((p, dug, small(&v).to_vec(), ng, t));
                self.visit(e, path, d + usize::from(dug), next);
                path.pop();
            }
        }
    }
}
fn main() {
    let mut z = Search {
        lib: library(),
        moves: HashMap::new(),
        last: HashMap::new(),
        tails: HashMap::new(),
        audit: std::env::args().any(|s| s == "audit"),
        calls: 0,
        tested: 0,
    };
    let (_, _, n, rows): (serde_json::Value, usize, usize, Vec<Leaf>) =
        serde_json::from_reader(io::stdin()).unwrap();
    assert_eq!((n, rows.len()), (482, 482));
    for (e, (mut path, _)) in rows.into_iter().enumerate() {
        z.visit(e, &mut path, 3, FULL ^ 4);
    }
    eprintln!(
        "closure {} cached {} final queries {} tails {}",
        z.calls,
        z.moves.len(),
        z.tested,
        z.tails.len()
    );
}
