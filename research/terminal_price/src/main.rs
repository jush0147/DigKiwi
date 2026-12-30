//! Enumerate every ordinary handoff for the old S histories. The earlier
//! unpriced table is an optional filter, not a list of allowed final boards.
#![allow(dead_code, unused_imports)]
include!(concat!(env!("OUT_DIR"), "/audit.rs"));
type Row = (usize, Mask, Hist, Vec<[Mask; 3]>);
type Old = (usize, usize, Mask, Vec<[String; 3]>);
type State = (Cap, usize, char);
type Finals = BTreeMap<(usize, usize, usize, char, Cap), Pair>;

struct Search {
    lib: Lib,
    cache: HashMap<State, Rc<Locks>>,
    checks: usize,
    exact: usize,
    cold: bool,
    audit: bool,
}

impl Search {
    fn moves(&mut self, (b, g, p): State, dig_only: bool, allowed: Mask) -> Rc<Locks> {
        let key = (b, g, p);
        if let Some(m) = self.cache.get(&key) {
            return m.clone();
        }
        let s = &self.lib[&p];
        assert!(highest(&b) <= 10 && g + highest(&b) <= 19);
        if dig_only && !self.cold {
            let mut found = false;
            for (r, cells) in s.cells.iter().enumerate() {
                let &(y, x) = cells.iter().min().unwrap();
                for i in 0..10 {
                    if allowed >> i & 1 != 0 && s.guard(&b, Pos(-y, i - x, r as i32)) >> i & 1 != 0
                    {
                        found = true;
                        break;
                    }
                }
                if found {
                    break;
                }
            }
            if !found {
                return Rc::new(Locks::new());
            }
        }
        self.checks += 1;
        let m = s.reach(&b, g, false).locks;
        if self.audit {
            assert_eq!(m, scalar_locks(s, &b, g));
        }
        let v = Rc::new(m);
        if self.cache.len() >= 60000 {
            self.cache.clear()
        }
        self.cache.insert(key, v.clone());
        v
    }

    fn walk(
        &mut self,
        start: State,
        tape: &[char],
        turn: usize,
        choices_t: [Pair; 3],
        out: &mut Finals,
    ) {
        let (b, g, h) = start;
        let now = 10 - tape.len();
        let d = if turn == 0 {
            choices_t[now - 6]
        } else {
            choices_t[turn - 6]
        };
        let mut later = [0; 3];
        if turn == 0 {
            for i in now - 5..3 {
                later[i] = choices_t[i]
            }
        } else if now < 9 {
            later = choices_t
        }
        let nd = later.iter().fold(0, |x, y| x | y);
        let active = nd | d;
        if active == 0 {
            return;
        }
        let mut allowed = 0;
        for i in 0..10 {
            if (active >> (10 * i)) & 1023 != 0 {
                allowed |= if turn == 0 {
                    1 << i
                } else {
                    ((active >> (10 * i)) & 1023) as Mask
                };
            }
        }
        for (p, u) in choices(h, tape[0]) {
            let moves = self.moves((b, g, p), nd == 0, allowed);
            for (&(dig, v), &mask) in moves.iter() {
                let ok = if turn == 0 { lift(mask) } else { by_y(mask) };
                if dig {
                    if ok & d == 0 {
                        continue;
                    }
                    let g1 = (g - 1).max(3);
                    if turn == 0 {
                        let mut a = [0; 3];
                        a[now - 6] = d & ok;
                        self.walk((v, g1, u), &tape[1..], now, a, out);
                    } else {
                        self.exact += 1;
                        *out.entry((turn, now, g1, u, v)).or_default() |= ok & d;
                    }
                } else if nd & ok != 0 {
                    self.walk(
                        (v, advance(&b, &v, g, 54), u),
                        &tape[1..],
                        turn,
                        later.map(|z| z & ok),
                        out,
                    );
                }
            }
        }
    }

    fn row(&mut self, j: usize, (e, s, path, t): Row, (j0, e0, s0, old): Old) {
        assert_eq!((j, e, s), (j0, e0, s0));
        let (_, _, b, g, h) = path.last().unwrap();
        let mut w = 0;
        let mut rows = vec![];
        for i in "JOSZ".chars() {
            for k in "JOSZ".chars().filter(|&k| k != i) {
                for l in "JOSZ".chars().filter(|&l| l != i && l != k) {
                    let target = old[w]
                        .clone()
                        .map(|x| Pair::from_str_radix(&x, 16).unwrap());
                    let mut a = target;
                    if self.cold {
                        a = [lift(t[w / 2][0] & !s); 3];
                        if path.len() == 6 {
                            a[0] = 0;
                        }
                    }
                    let mut m = Finals::new();
                    self.walk(
                        (cap(b), *g, *h),
                        &['I', i, k, l][path.len() - 5..],
                        0,
                        a,
                        &mut m,
                    );
                    let mut actual = [0; 3];
                    for ((turn, n, g, h, b), mask) in &m {
                        actual[*turn - 6] |= mask;
                        rows.push(serde_json::json!([
                            w,
                            format!("{mask:x}"),
                            turn,
                            n,
                            g,
                            h,
                            small(b)
                        ]));
                    }
                    assert_eq!(actual, target);
                    w += 1;
                }
            }
        }
        println!("{}", serde_json::json!([j, rows]));
    }
}
fn main() {
    let mut s = Search {
        lib: library(),
        cache: HashMap::new(),
        checks: 0,
        exact: 0,
        cold: std::env::args().any(|s| s == "cold"),
        audit: std::env::args().any(|s| s == "audit"),
    };
    let w = std::io::BufReader::new(std::fs::File::open("target/warm").unwrap());
    for (x, y) in io::stdin().lock().lines().zip(w.lines()) {
        let r: Old = serde_json::from_str(&y.unwrap()).unwrap();
        s.row(r.0, serde_json::from_str(&x.unwrap()).unwrap(), r);
    }
    eprintln!("closures {} edges {}", s.checks, s.exact);
}
