//! Handoff board -> all two-lock dig and recovery targets.
#![allow(dead_code, unused_imports)]
include!(concat!(env!("OUT_DIR"), "/audit.rs"));

type State = (Cap, usize, char, char);
type Step = (Cap, usize, char);
const PS: [char; 7] = ['I', 'J', 'L', 'O', 'S', 'T', 'Z'];

// Only compute the expensive movement closure for statically possible digs.
fn fit(s: &Shape, b: &Cap, x: u8) -> bool {
    if b[0] >> x & 1 != 0 {
        return false;
    }
    s.cells.iter().any(|r| {
        let &(lo, j) = r.iter().min().unwrap();
        r.iter().all(|&(y, i)| {
            let k = x as i16 + i - j;
            (0..10).contains(&k)
                && (if y == lo {
                    i == j
                } else {
                    b[(y - lo - 1) as usize] >> k & 1 == 0
                })
        })
    })
}

// Reachability of a hard drop into x. A shortest path has no repeated pose.
fn can(s: &Shape, b: &Cap, g: usize, x: u8) -> bool {
    let mut u = s.start(g);
    if !s.ok(b, x, u) {
        u.0 += 1;
    }
    assert!(s.ok(b, x, u));
    let mut q = vec![(u, 0u16)];
    let mut seen = [false; 45 * 64];
    seen[index(u)] = true;
    let mut j = 0;
    while j < q.len() {
        let (u, l) = q[j];
        j += 1;
        if s.at_floor(s.drop(b, x, u)) {
            return true;
        }
        if l == 38 && highest(b) + g < 20 {
            continue;
        }
        for k in 0..6 {
            if let Some(v) = s.apply(b, x, u, k) {
                if !seen[index(v)] {
                    seen[index(v)] = true;
                    q.push((v, l + 1))
                }
            }
        }
    }
    false
}

// Use the pre-existing multi-column closure as an upper bound. For this
// dataset, check that 38 movement keys plus Hold and HD suffice for all locks.
fn first(s: &Shape, b: &Cap, g: usize, audit: bool) -> Locks {
    let locks = s.reach(b, g, false).locks;
    if audit {
        let mut compare = Locks::new();
        for x in 0..10 {
            for (v, k) in s.scalar(b, g, x, false).1 {
                assert!(k.len() <= 39);
                *compare.entry(v).or_default() |= 1 << x;
            }
        }
        assert_eq!(locks, compare);
    }
    locks
}
#[derive(Default, Serialize)]
struct Row {
    d: Mask,
    // dd[p][x] gives a mask of y columns. z and c use masks of x.
    dd: [[Mask; 10]; 7],
    z: [Mask; 7],
    c: [Mask; 7],
}
struct Search {
    lib: Lib,
    audit: bool,
    first: HashMap<Step, Rc<Locks>>,
    last: HashMap<(Step, u8), bool>,
    tests: usize,
    high: usize,
    gap: usize,
}
impl Search {
    fn solve(&mut self, (b, g, h, c): State) -> Row {
        assert!(highest(&b) <= 8 && g <= 8);
        let mut row = Row::default();
        let mut upper_z = [0; 7];
        for (p, t) in choices(h, c) {
            let moves = self
                .first
                .entry((b, g, p))
                .or_insert_with(|| Rc::new(first(&self.lib[&p], &b, g, self.audit)))
                .clone();
            // Check low fills first. Non-digs can raise garbage to 9.
            let mut order: Vec<_> = moves.iter().collect();
            order.sort_by_key(|((_, v), _)| highest(v));
            for (&(d, v), &m) in order {
                let ng = if d {
                    (g - 1).max(3)
                } else {
                    advance(&b, &v, g, 53)
                };
                let z = !d && mass(&v) == mass(&b) + 4;
                let high = ng + highest(&v) >= 20;
                if high {
                    assert!(z);
                    self.high += 1;
                }
                if d {
                    row.d |= m;
                }
                // Either take the new piece, or take t from Hold. The latter works
                // for every new piece. Deduplicate that test across all seven.
                for r in std::iter::once(t).chain(PS.into_iter().filter(|&r| r != t)) {
                    let mut need = 0;
                    for (i, &a) in PS.iter().enumerate() {
                        if r != t && a != r {
                            continue;
                        }
                        if d {
                            for x in 0..10 {
                                if m >> x & 1 != 0 {
                                    need |= FULL & !(1 << x) & !row.dd[i][x];
                                }
                            }
                        } else {
                            need |= m & !(if z { row.z[i] } else { row.c[i] });
                        }
                    }
                    let s = &self.lib[&r];
                    let mut good = 0;
                    while need != 0 {
                        let x = need.trailing_zeros() as u8;
                        need &= need - 1;
                        if !fit(s, &v, x) {
                            continue;
                        }
                        if high {
                            // Upper bound only. Ignore block-out from the deadline
                            // but apply the row-19 spawn shift and solve unlimited movement.
                            let mut trimmed = v;
                            trimmed[20 - ng..].fill(0);
                            assert_eq!(highest(&trimmed) + ng, 20);
                            if can(s, &trimmed, ng, x) {
                                good |= 1 << x;
                            }
                            continue;
                        }
                        if self.last.len() > 1_000_000 {
                            self.last.clear()
                        }
                        let ok = *self.last.entry(((v, ng, r), x)).or_insert_with(|| {
                            self.tests += 1;
                            let b = can(s, &v, ng, x);
                            if self.audit {
                                let a = s.scalar(&v, ng, x, false).1;
                                assert_eq!(b, a.keys().any(|&(dug, _)| dug));
                            }
                            b
                        });
                        if ok {
                            good |= 1 << x;
                        }
                    }
                    if good == 0 {
                        continue;
                    }
                    for (i, &a) in PS.iter().enumerate() {
                        if r != t && a != r {
                            continue;
                        }
                        if d {
                            for x in 0..10 {
                                if m >> x & 1 != 0 {
                                    row.dd[i][x] |= good & !(1 << x);
                                }
                            }
                        } else if high {
                            upper_z[i] |= good
                        } else if z {
                            row.z[i] |= good
                        } else {
                            row.c[i] |= good
                        }
                    }
                }
            }
        }
        for i in 0..7 {
            self.gap += (upper_z[i] & !row.z[i]).count_ones() as usize;
        }
        row
    }
}

fn main() {
    let mut s = Search {
        lib: library(),
        audit: std::env::args().any(|a| a == "audit"),
        first: HashMap::new(),
        last: HashMap::new(),
        tests: 0,
        high: 0,
        gap: 0,
    };
    for line in io::stdin().lock().lines() {
        let a: State = serde_json::from_str(&line.unwrap()).unwrap();
        println!("{}", serde_json::to_string(&s.solve(a)).unwrap());
    }
    eprintln!(
        "first {} final {} tall {} missing {}",
        s.first.len(),
        s.tests,
        s.high,
        s.gap
    );
    assert_eq!(s.gap, 0);
}
