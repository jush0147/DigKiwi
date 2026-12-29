//! Fixed prefix, two locks to finish Q, next lock to dig X.
//! Scalar movement for the two locks, simultaneous upper check for X.
#![allow(dead_code, unused_imports)]
include!(concat!(env!("OUT_DIR"), "/audit.rs"));

type Turn = (Cap, usize, char, char, u8);
type Work = (Turn, Turn, Turn);
type Tail = (Vec<String>, Cap, char);
struct Rejoin {
    lib: Lib,
    audit: bool,
    masks: HashMap<(Cap, usize, char), Mask>,
}
impl Rejoin {
    fn mask(&mut self, b: Cap, g: usize, h: char, c: char) -> Mask {
        let mut m = 0;
        for (p, _) in choices(h, c) {
            m |= *self
                .masks
                .entry((b, g, p))
                .or_insert_with(|| dig(&self.lib[&p].reach(&b, g, false).locks));
        }
        if self.audit {
            let mut actual = 0;
            for x in 0..10 {
                for (p, _) in choices(h, c) {
                    let edges = self.lib[&p].scalar(&b, g, x, false).1;
                    if edges
                        .iter()
                        .any(|((d, _), key)| *d && key.len() + usize::from(p != c) <= 40)
                    {
                        actual |= 1 << x;
                        break;
                    }
                }
            }
            assert_eq!(m, actual);
        }
        m
    }
    fn add(&mut self, b: Cap, old: Turn, trace: Vec<String>, ans: &mut Vec<Option<Tail>>) -> Mask {
        let (_, g, h, c, q) = old;
        let m = self.mask(b, g, h, c) & !(1 << q);
        for x in 0..10 {
            if m >> x & 1 != 0 && ans[x].is_none() {
                ans[x] = Some((trace.clone(), b, h));
            }
        }
        m
    }
    fn step(&self, z: Turn, d: bool, g2: usize) -> Vec<(Cap, char, String)> {
        let (b, g, h, c, x) = z;
        let mut a = vec![];
        for (p, t) in choices(h, c) {
            for ((dug, v), key) in self.lib[&p].scalar(&b, g, x, false).1 {
                if dug != d {
                    continue;
                }
                let ng = if d {
                    (g - 1).max(3)
                } else {
                    advance(&b, &v, g, 54)
                };
                if ng != g2 {
                    continue;
                }
                let k = if p == c { key } else { format!("H{key}") };
                if k.len() <= 40 {
                    a.push((v, t, k));
                }
            }
        }
        a
    }
    fn work(&mut self, a: Turn, b: Turn, z: Turn) {
        let (_, g, h, c, q) = z;
        let mut ans = vec![None; 10];
        let old = self.add(z.0, z, vec![], &mut ans);
        assert_eq!(b.4, q);
        let mut one = 0;
        let mut all = BTreeMap::<Cap, Vec<String>>::new();
        for (last, hold, key) in self.step(b, true, g) {
            if hold != h {
                continue;
            }
            one |= self.add(last, z, vec![key], &mut ans);
        }
        assert_eq!(old & !one, 0);
        let d = a.4 != q; // T and Q cannot coincide.
        for (v, t, k) in self.step(a, d, b.1) {
            for (u, hold, l) in self.step((v, b.1, t, b.3, q), true, g) {
                if hold != h {
                    continue;
                }
                all.entry(u).or_insert_with(|| vec![k.clone(), l]);
            }
        }
        assert!(all.contains_key(&z.0));
        let mut two = 0;
        let mut single = 0;
        let mut catalog = vec![];
        for (&v, ks) in &all {
            let m = self.add(v, z, ks.clone(), &mut ans);
            two |= m;
            single = single.max(m.count_ones());
            catalog.push((m, ks));
        }
        assert_eq!(one & !two, 0);
        let mut witnesses = Vec::new();
        for (x, w) in ans.into_iter().enumerate() {
            if let Some((mut ks, v, t)) = w {
                let mut last = None;
                for (p, _) in choices(t, c) {
                    let (_, es) = self.lib[&p].scalar(&v, g, x as u8, false);
                    for ((d, _), key) in es {
                        if d {
                            let k = if p == c { key } else { format!("H{key}") };
                            if k.len() <= 40 {
                                last = Some(k);
                                break;
                            }
                        }
                    }
                    if last.is_some() {
                        break;
                    }
                }
                ks.push(last.unwrap());
                witnesses.push((x, ks));
            }
        }
        assert_eq!(witnesses.len(), two.count_ones() as usize);
        println!(
            "{}",
            serde_json::json!([old, one, two, single, all.len(), witnesses, catalog])
        );
    }
}
fn main() {
    let mut r = Rejoin {
        lib: library(),
        audit: std::env::args().any(|s| s == "audit"),
        masks: HashMap::new(),
    };
    for s in io::stdin().lock().lines() {
        let (a, b, z): Work = serde_json::from_str(&s.unwrap()).unwrap();
        r.work(a, b, z)
    }
}
