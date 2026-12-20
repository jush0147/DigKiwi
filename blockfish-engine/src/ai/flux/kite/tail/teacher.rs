use super::*;
use crate::decision::Observation;
use serde_json::json;
struct Noise(u64);
impl Noise {
    fn sample(&mut self, n: u32) -> u32 {
        self.0 = self.0.wrapping_add(0x9e3779b97f4a7c15);
        let mut z = self.0;
        z = (z ^ (z >> 30)).wrapping_mul(0xbf58476d1ce4e5b9);
        z = (z ^ (z >> 27)).wrapping_mul(0x94d049bb133111eb);
        ((z ^ (z >> 31)) % n as u64) as u32
    }
    fn draw(&mut self, bag: &mut u8) -> u8 {
        if *bag == 0 {
            *bag = 127
        }
        let mut m = *bag;
        for _ in 0..self.sample(m.count_ones()) {
            m &= m - 1;
        }
        let p = m.trailing_zeros() as u8;
        *bag ^= 1 << p;
        p
    }
    fn fill(&mut self, h: &mut [u64], from: usize) {
        for j in from..h.len() {
            loop {
                h[j] = 1 << ((self.sample(18) + 1) / 2);
                if j == 0 || h[j] != h[j - 1] {
                    break;
                }
            }
        }
    }
}

pub struct Teacher {
    search: Search,
}
fn piece(c: char) -> u8 {
    "IOTSZJL".find(c).unwrap() as u8
}
impl Teacher {
    pub fn new() -> Self {
        Self {
            search: Search::new(&FastShapeTable::jstris_180()),
        }
    }

    // Commit one block of six choices before drawing the next. This is
    // a rollout surrogate: it may know synthetic holes past the visible cap.
    fn rollout(&mut self, mut a: Node, h: &[u64; 32], draws: &[u8; 12]) -> [i32; 3] {
        let mut digs = 0usize;
        let cursor = a.digs as usize;
        let mut first = 0;
        for (block, draw) in draws.chunks(6).enumerate() {
            let start = digs + cursor;
            let holes: [u64; 16] = std::array::from_fn(|j| h[start + j]);
            let mut pieces = [a.hand; 7];
            pieces[1..].copy_from_slice(draw);
            let next = self
                .search
                .run(a.cap, &holes, &pieces, 100, 13, true, 18, false);
            if next.is_empty() || self.search.teacher_depth != 6 {
                return [first, digs as i32, -4000];
            }
            let old = digs;
            a = next[0];
            digs += a.digs as usize;
            if block == 0 {
                first = digs as i32
            }
            if block == 1 {
                return [
                    first,
                    digs as i32,
                    (1000 * old as i32 - a.cost).clamp(-4000, 13000),
                ];
            }
        }
        unreachable!()
    }
    pub fn encode(&self, cap: u64, hand: u8, mask: u8, holes: &[u64]) -> Vec<i32> {
        describe(&self.search, cap, hand, mask, holes).to_vec()
    }
    pub fn run(&mut self, id: u64, n: usize, o: Observation) {
        let mut rng = Noise(id ^ 0x36ec2abe7b76b54a);
        let mut mask = o.bag_mask().unwrap();
        let mut h = [0; 32];
        let g = o.garbage_rows as usize;
        let mut cap = 0;
        if o.rows[g + 6..].iter().any(|r| *r != 0) {
            return;
        }
        for &r in o.rows[g..g + 6].iter().rev() {
            cap = (cap << 10) | r as u64;
        }
        for j in 0..g {
            h[j] = ROW ^ o.rows[g - 1 - j] as u64
        }
        rng.fill(&mut h, g);
        let mut q: Vec<_> = o
            .hold
            .into_iter()
            .chain([o.current])
            .chain(o.next)
            .map(piece)
            .collect();
        let depth = if id % 3 == 0 { 10 } else { 6 };
        while q.len() <= depth {
            q.push(rng.draw(&mut mask));
        }
        if mask == 0 {
            mask = 127
        }
        let hs = std::array::from_fn(|i| h[i]);
        let nodes = self.search.run(cap, &hs, &q, 100, 13, true, 72, false);
        if self.search.teacher_depth != depth || nodes.len() < 4 {
            return;
        }
        let mut selected = vec![];
        for &k in &[0, 1, 5, 19] {
            if k < nodes.len()
                && nodes[k].cap.count_ones() % 10
                    == (cap.count_ones() + 4 * depth as u32 - nodes[k].digs as u32) % 10
            {
                selected.push(nodes[k]);
            }
        }
        if selected.len() < 2 {
            return;
        }
        // For every compared leaf give six holes as features. Rollouts
        // share the same global piece and hole streams, with no logged future.
        let start = selected.iter().map(|a| a.digs as usize).max().unwrap() + 6;
        let mut outcomes = vec![vec![]; selected.len()];
        for _ in 0..n {
            let mut b = mask;
            let pieces = std::array::from_fn(|_| rng.draw(&mut b));
            rng.fill(&mut h, start);
            for (v, &a) in outcomes.iter_mut().zip(&selected) {
                v.push(self.rollout(a, &h, &pieces));
            }
        }
        for (v, a) in outcomes.iter().zip(&selected) {
            let j = a.digs as usize;
            println!(
                "{}",
                json!([
                    id,
                    depth,
                    a.digs,
                    a.cap,
                    a.hand,
                    mask,
                    &h[j..j + 6],
                    a.cost,
                    v
                ])
            );
        }
    }
}
