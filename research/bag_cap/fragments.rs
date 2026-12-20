//! Delayed row covers. A preparation may contribute one horizontal slice per
//! discarded row, at arbitrary heights and in any order. Keep orientation and
//! column consistent from its first contribution. Ignore unused slices.
use super::*;
use std::collections::BTreeMap;

const SLOTS: usize = 8;
#[derive(Clone, Copy, Default)]
pub(super) struct Stock {
    ids: [u16; SLOTS], // 0 = spent or empty, 1..=7 = uncommitted
    cells: u8,
}

impl Stock {
    pub fn push(mut self, p: u8) -> Option<Self> {
        *self.ids.iter_mut().find(|v| **v == 0)? = u16::from(p) + 1;
        self.cells += 4;
        Some(self)
    }
}

#[derive(Default)]
pub(super) struct Cuts(Vec<[Vec<(u16, u16)>; 10]>);

impl Cuts {
    #[cfg(test)]
    pub(super) fn audit_all_orders(&self, preps: &[Vec<[u16; 4]>; 7]) {
        fn verify(t: &Cuts, id: usize, remaining: &[u16]) -> bool {
            if remaining.is_empty() {
                return id == 0;
            }
            (0..remaining.len()).all(|i| {
                let mut tail = remaining.to_vec();
                let r = tail.remove(i);
                t.0[id][r.trailing_zeros() as usize]
                    .iter()
                    .any(|&(m, key)| m == r && verify(t, key as usize, &tail))
            })
        }
        for (p, shapes) in preps.iter().enumerate() {
            for m in shapes {
                let slices: Vec<_> = m.iter().copied().filter(|&r| r != 0).collect();
                assert!(verify(self, p + 1, &slices));
            }
        }
    }
    pub fn new(preps: &[Vec<[u16; 4]>; 7]) -> Self {
        let mut ids = BTreeMap::new();
        ids.insert(vec![], 0);
        let mut t = Cuts((0..8).map(|_| Default::default()).collect());
        for (p, shapes) in preps.iter().enumerate() {
            for m in shapes {
                t.register(
                    p + 1,
                    m.iter().copied().filter(|&r| r != 0).collect(),
                    &mut ids,
                );
            }
        }
        t
    }
    fn register(&mut self, id: usize, rows: Vec<u16>, ids: &mut BTreeMap<Vec<u16>, u16>) {
        for (i, &r) in rows.iter().enumerate() {
            let mut rest = rows.clone();
            rest.remove(i);
            rest.sort_unstable();
            let next = if let Some(&key) = ids.get(&rest) {
                key
            } else {
                let key = self.0.len();
                assert!(key < u16::MAX as usize);
                self.0.push(Default::default());
                ids.insert(rest.clone(), key as u16);
                self.register(key, rest, ids);
                key as u16
            };
            let options = &mut self.0[id][r.trailing_zeros() as usize];
            if !options.contains(&(r, next)) {
                options.push((r, next));
            }
        }
    }
}

impl Query<'_> {
    // Rows below i have already been matched, not sifted. A real simultaneous
    // clear cannot move the template while it is being placed.
    pub(super) fn fit(&mut self, s: State, m: &[u16; 3], i: usize) -> Result<bool, ()> {
        if i == 3 || m[i] == 0 {
            let cap = s.cap.put(m, 0).unwrap();
            return self.possible(State { cap, ..s });
        }
        if i >= s.cap.len {
            return Ok(true);
        }
        let r = s.cap.rows[i];
        if r & m[i] == 0 && self.fit(s, m, i + 1)? {
            return Ok(true);
        }
        let gap = ROW ^ r;
        if gap.count_ones() > u32::from(s.stock.cells) {
            return Ok(false);
        }
        self.cover(s, m, i, gap, 0)
    }

    fn cover(&mut self, s: State, m: &[u16; 3], i: usize, gap: u16, used: u8) -> Result<bool, ()> {
        if gap == 0 {
            let mut cap = s.cap;
            cap.rows.copy_within(i + 1..cap.len, i);
            cap.len -= 1;
            cap.rows[cap.len] = 0;
            return self.fit(State { cap, ..s }, m, i);
        }
        if self.nodes >= self.cfg.nodes {
            return Err(());
        }
        self.nodes += 1;
        let col = gap.trailing_zeros() as usize;
        for (j, &id) in s.stock.ids.iter().enumerate() {
            if id == 0 || used & (1 << j) != 0 {
                continue;
            }
            if (0..j).any(|k| used & (1 << k) == 0 && s.stock.ids[k] == id) {
                continue;
            }
            for &(slice, next) in &self.tables.cuts.0[id as usize][col] {
                if slice & gap != slice {
                    continue;
                }
                let mut stock = s.stock;
                stock.ids[j] = next;
                stock.cells -= slice.count_ones() as u8;
                if self.cover(State { stock, ..s }, m, i, gap ^ slice, used | (1 << j))? {
                    return Ok(true);
                }
            }
        }
        Ok(false)
    }
}
