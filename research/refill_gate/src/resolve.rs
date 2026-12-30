// Check support first. Consult the expensive movement graph only along
// static two/three-lock paths that can still settle a disputed pair.
use super::*;

#[derive(Default)]
pub struct Audit {
    pub reverse: bool,
    pub audit: bool,
    pub inv: inverse::Stats,
    pub calls: [usize; 3],
    pub hits: usize,
    pub demand: u64,
    pub found: u64,
}
pub struct Probe<'a> {
    pub lib: &'a Lib,
    pub m: &'a Models,
    pub audit: &'a mut Audit,
    locks: HashMap<(Cap, usize, usize), Rc<Locks>>,
}
impl<'a> Probe<'a> {
    pub fn new(lib: &'a Lib, m: &'a Models, audit: &'a mut Audit) -> Self {
        Self {
            lib,
            m,
            audit,
            locks: HashMap::new(),
        }
    }
    fn get(&mut self, b: Cap, g: usize, i: usize, stage: usize) -> Rc<Locks> {
        if let Some(a) = self.locks.get(&(b, g, i)) {
            self.audit.hits += 1;
            return a.clone();
        }
        self.audit.calls[stage] += 1;
        let s = &self.lib[&(TYPES.as_bytes()[i] as char)];
        let a = Rc::new(s.reach(&b, g, false).locks);
        self.locks.insert((b, g, i), a.clone());
        a
    }
    fn inverse(
        &mut self,
        b: Cap,
        g: usize,
        i: usize,
        need: Mask,
        lo: Mask,
        target: Option<&Cap>,
    ) -> Mask {
        let s = &self.lib[&(TYPES.as_bytes()[i] as char)];
        let mut ans = need & lo;
        let mut missing = need & !lo;
        while missing != 0 {
            let x = missing.trailing_zeros() as u8;
            missing &= missing - 1;
            let ok = inverse::check(s, &b, g, x, target, &mut self.audit.inv);
            if self.audit.audit {
                let locks = s.scalar(&b, g, x, false).1;
                let exists = locks
                    .keys()
                    .any(|(d, v)| *d && target.is_none_or(|b| b == v));
                assert_eq!(exists, ok);
            }
            if ok {
                ans |= 1 << x;
            }
        }
        ans
    }
    fn step(
        &mut self,
        b: Cap,
        g: usize,
        i: usize,
        d: bool,
        a: Move,
        need: Mask,
        stage: usize,
    ) -> Mask {
        if need & !a.direct == 0 {
            return need;
        }
        if d && self.audit.reverse {
            if sky(&b, g, i) {
                return self.inverse(b, g, i, need, a.direct, Some(&a.b));
            }
            self.audit.inv.fallback += 1;
        }
        need & self
            .get(b, g, i, stage)
            .get(&(d, a.b))
            .copied()
            .unwrap_or(0)
    }
    fn last(&mut self, b: Cap, g: usize, i: usize, need: Mask, lo: Mask) -> Mask {
        if need & !lo == 0 {
            return need;
        }
        if self.audit.reverse {
            if sky(&b, g, i) {
                return self.inverse(b, g, i, need, lo, None);
            }
            self.audit.inv.fallback += 1;
        }
        need & dig(&self.get(b, g, i, 2))
    }
    // Scheduled (a,b) direct, (a,b,c) prep first or prep in the middle.
    fn two(
        &mut self,
        b: Cap,
        g: usize,
        [p, q, r]: [usize; 3],
        mut target: Pair,
        mode: usize,
    ) -> Pair {
        let m = self.m;
        let start = target;
        let first = mode != 1;
        m[p].locks(&b, first, sky(&b, g, p), false, |a| {
            if target & lift(a.legal) == 0 {
                return;
            }
            let ng = if first {
                (g - 1).max(3)
            } else {
                advance(&b, &a.b, g, 55)
            };
            if mode == 0 {
                let [lo, hi] = m[q].last(&a.b, sky(&a.b, ng, q));
                if target & lift(a.legal) & by_y(hi) == 0 {
                    return;
                }
                let t = self.step(b, g, p, true, a, a.legal, 0);
                if target & lift(t) & by_y(hi) == 0 {
                    return;
                }
                let x = self.last(
                    a.b,
                    ng,
                    q,
                    hi & ((target >> (t.trailing_zeros() * 10)) as Mask),
                    lo,
                );
                target &= !(lift(t) & by_y(x));
                return;
            }
            m[q].locks(&a.b, !first, sky(&a.b, ng, q), false, |v| {
                let mut t = a.legal;
                if first {
                    if target & lift(t) & by_y(v.legal) == 0 {
                        return;
                    }
                } else {
                    t &= v.legal;
                    if target & lift(t) == 0 {
                        return;
                    }
                }
                let gg = if first {
                    advance(&a.b, &v.b, ng, 54)
                } else {
                    (ng - 1).max(3)
                };
                let [lo, hi] = m[r].last(&v.b, sky(&v.b, gg, r));
                let mut qmask = if first { hi & v.legal } else { hi };
                if target & lift(t) & by_y(qmask) == 0 {
                    return;
                }
                t = self.step(b, g, p, first, a, t, 0);
                if target & lift(t) & by_y(qmask) == 0 {
                    return;
                }
                if first {
                    qmask = self.step(a.b, ng, q, false, v, qmask, 1)
                } else {
                    t = self.step(a.b, ng, q, true, v, t, 1)
                }
                if target & lift(t) & by_y(qmask) == 0 {
                    return;
                }
                qmask &= (target >> (t.trailing_zeros() * 10)) as Mask;
                qmask = self.last(v.b, gg, r, qmask, lo);
                target &= !(lift(t) & by_y(qmask));
            });
        });
        start ^ target
    }
    pub fn exact(
        &mut self,
        b: Cap,
        g: usize,
        ws: &[Letters],
        mask: Pair,
        v: &[Scores],
        unfiltered: bool,
    ) -> Vec<Pair> {
        assert_eq!(v.len(), ws.len());
        let mut need = vec![];
        let mut got = vec![];
        for z in v {
            let (lo, hi) = if unfiltered {
                (0, mask)
            } else {
                (
                    z.bare[0] | z.before[0] | z.middle[0],
                    z.bare[1] | z.before[1] | z.middle[1],
                )
            };
            let (lo, hi) = (lo & mask, hi & mask);
            assert_eq!(lo & !hi, 0);
            need.push(hi ^ lo);
            got.push(lo);
            self.audit.demand += (hi ^ lo).count_ones() as u64;
        }
        // Merge demands for a fixed physical piece order across all 24 words.
        for mode in [0, 2, 1] {
            let mut required = [0u32; 343];
            for (i, &w) in ws.iter().enumerate() {
                if need[i] == 0 {
                    continue;
                }
                for [p, q, r] in schedules(w) {
                    let k = (p * 7 + q) * 7 + if mode == 0 { 0 } else { r };
                    required[k] |= 1 << i;
                }
            }
            for (k, &ix) in required.iter().enumerate() {
                if ix == 0 {
                    continue;
                }
                let mut unseen = ix;
                let mut target = 0;
                while unseen != 0 {
                    target |= need[unseen.trailing_zeros() as usize];
                    unseen &= unseen - 1;
                }
                if target == 0 {
                    continue;
                }
                let answer = self.two(b, g, [k / 49, k / 7 % 7, k % 7], target, mode);
                let mut unseen = ix;
                while unseen != 0 {
                    let i = unseen.trailing_zeros() as usize;
                    unseen &= unseen - 1;
                    self.audit.found += (need[i] & answer).count_ones() as u64;
                    got[i] |= need[i] & answer;
                    need[i] &= !answer;
                }
            }
        }
        got
    }
}
